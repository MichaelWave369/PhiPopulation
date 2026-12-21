import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from phipopulation import journal
from phipopulation.scenario import load
from phipopulation.world import World, rule

SCENE = load(Path("examples/commons.json"))

class Journal(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name, "a.sqlite")
        journal.create(self.path,SCENE,6)

    def test_policy_completion_order_and_staleness(self):
        w = World(SCENE)
        choices = w.choices(6)
        outputs = [rule(w.seed,w.observe(i)) for i in choices]
        self.assertEqual(w.plan(6,list(reversed(outputs))),w.plan(6,outputs))
        self.assertEqual(len(set(i for tick in range(5) for i in [(6*tick+j)%27 for j in range(6)])),27)
        w.apply(w.plan(6))
        with self.assertRaises(ValueError):
            w.plan(6,outputs)

    def test_crash_and_duplicate(self):
        code = ("import os,sys; from pathlib import Path; from phipopulation.journal import step; "
                "step(Path(sys.argv[1]),0,fault=lambda:os._exit(9))")
        proc = subprocess.run([sys.executable,"-c",code,str(self.path)],timeout=10)
        self.assertEqual(proc.returncode,9)
        self.assertEqual(journal.inspect(self.path)["tick"],0)
        journal.step(self.path,0)
        with self.assertRaises(ValueError):
            journal.step(self.path,0)
        self.assertEqual(journal.inspect(self.path)["tick"],1)

    def test_pause_branch_cancel(self):
        journal.mode(self.path,"running")
        a = journal.step(self.path,0,10)
        journal.mode(self.path,"paused")
        self.assertEqual(journal.step(self.path,10,2)["tick"],10)
        copy = Path(self.tmp.name,"copy.sqlite")
        b = journal.branch(self.path,copy)
        self.assertEqual(a["state_sha256"],b["state_sha256"])
        self.assertNotEqual(a["chain_sha256"],b["chain_sha256"])
        journal.mode(self.path,"running")
        a = journal.step(self.path,10,2)
        journal.step(copy,10)
        b = journal.step(copy,11)
        self.assertEqual(a["state_sha256"],b["state_sha256"])
        journal.mode(self.path,"cancelled")
        self.assertEqual(journal.step(self.path,12)["tick"],12)
        with self.assertRaises(ValueError):
            journal.mode(self.path,"running")

    def test_tamper_and_bounds(self):
        with self.assertRaises(ValueError):
            journal.step(self.path,0,101)
        journal.step(self.path,0)
        with journal.connect(self.path) as db:
            db.execute("UPDATE events SET sha='tampered'")
        with self.assertRaisesRegex(ValueError,"integrity failed"):
            journal.inspect(self.path)
