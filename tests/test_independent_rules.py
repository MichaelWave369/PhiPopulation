"""A separate scalar verifier, no calls to World.plan/apply or journal.inspect."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from phipopulation import journal
from phipopulation.scenario import load

def stable(x):
    return sha256(json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode("ascii")).hexdigest()

def verify_fixture(path,scenario):
    """Check event sequencing/links and independent scalar state reduction from recorded inputs."""
    facts=[[i%min(9,scenario["size"]),False] for i in range(scenario["size"])]
    with closing(sqlite3.connect(path)) as db:
        header,tail=db.execute("SELECT doc,sha FROM header").fetchone()
        if stable(json.loads(header))!=tail:
            raise ValueError("bad genesis pin")
        rows=db.execute("SELECT seq,doc,sha FROM events ORDER BY seq").fetchall()
    for idx,(sequence,raw,h) in enumerate(rows):
        doc=json.loads(raw)
        if sequence!=idx+1 or doc["previous"]!=tail or stable(doc)!=h or doc["pre"]!=stable([scenario,idx,facts]):
            raise ValueError("bad event pin")
        if len(set(a for a,_ in doc["actions"])) != len(doc["actions"]):
            raise ValueError("duplicate action")
        for a,k in doc["actions"]:
            if k=="explore":
                previous,node=facts[a]
                facts[a]=[0 if previous==min(9,scenario["size"])-1 else previous+1,node]
            elif k=="join":
                facts[a][1]=True
            elif k=="leave":
                facts[a][1]=False
            elif k not in ("observe","abstain"):
                raise ValueError("unknown action")
        if stable([scenario,idx+1,facts])!=doc["post"]:
            raise ValueError("state differs")
        tail=h
    return stable([scenario,len(rows),facts]),tail

class IndependentReference(unittest.TestCase):
    def test_sqlite_events_reduce_independently(self):
        scene=load(Path("examples/commons.json"))
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp,"rule.sqlite")
            journal.create(path,scene,cap=13)
            journal.mode(path,"running")
            result=journal.step(path,0,27)
            self.assertEqual(verify_fixture(path,scene),(result["state_sha256"],result["chain_sha256"]))
            with journal.connect(path) as db:
                db.execute("UPDATE events SET sha='different' WHERE seq=9")
            with self.assertRaises(ValueError):
                verify_fixture(path,scene)
