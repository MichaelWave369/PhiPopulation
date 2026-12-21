"""Atomic SQLite tick receipts and deterministic replay for a single local controller."""
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

from .population import canonical, digest
from .scenario import validate
from .world import World, MAX_TICKS

SCHEMA = "phipopulation.journal.v1"
MAX_BURST = 100

@contextmanager
def connect(path: Path):
    conn = sqlite3.connect(Path(path).resolve().as_uri() + '?mode=rw',uri=True,timeout=2,isolation_level=None)
    try:
        conn.execute("PRAGMA trusted_schema=OFF")
        conn.execute("PRAGMA synchronous=FULL")
        yield conn
    finally:
        conn.close()

@contextmanager
def transaction(conn):
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise

def create(path: Path, scenario, cap=96, parent=None):
    if parent is not None and (type(parent) is not dict or set(parent) != {"snapshot_sha256","tick"}
            or type(parent["tick"]) is not int or not 0 <= parent["tick"] <= MAX_TICKS):
        raise ValueError("invalid branch origin")
    scenario = validate(scenario)
    World(scenario).choices(cap)
    header = {"schema":SCHEMA,"classification":"RULE_SIMULATION","authority":"none",
              "scenario":scenario,"cap":cap,"parent":parent,"run_id":str(uuid4())}
    with path.open("xb"):
        pass
    try:
        with connect(path) as db:
            db.execute("PRAGMA journal_mode=WAL")
            with transaction(db):
                db.execute("CREATE TABLE header(doc BLOB NOT NULL, sha TEXT NOT NULL)")
                db.execute("INSERT INTO header VALUES (?,?)",(canonical(header),digest(header)))
                db.execute("CREATE TABLE events(seq INTEGER PRIMARY KEY, doc BLOB NOT NULL, sha TEXT NOT NULL)")
                db.execute("CREATE TABLE control(id INTEGER PRIMARY KEY CHECK(id=1), mode TEXT NOT NULL)")
                db.execute("INSERT INTO control VALUES (1,'paused')")
                if parent is not None:
                    model = World(scenario)
                    tail = digest(header)
                    for _ in range(parent["tick"]):
                        event = _event(model,model.plan(cap),tail,header)
                        tail = digest(event)
                        db.execute("INSERT INTO events VALUES (?,?,?)",(model.tick,canonical(event),tail))
    except BaseException:
        # Newly owned empty/incomplete file is deliberately retained as failure evidence.
        raise
    return header

def _load(db):
    rows = db.execute("SELECT doc,sha FROM header LIMIT 2").fetchall()
    if len(rows) != 1:
        raise ValueError("invalid journal header")
    raw, pin = rows[0]
    h = json.loads(raw)
    if (h.get("schema"),h.get("classification"),h.get("authority")) != (SCHEMA,"RULE_SIMULATION","none"):
        raise ValueError("unsupported or unauthorized journal")
    if digest(h) != pin or canonical(h) != raw:
        raise ValueError("journal header integrity failed")
    w = World(h["scenario"])
    w.choices(h["cap"])
    return h,w,pin

def _event(w, rows, prior, header):
    before = w.summary()["state_sha256"]
    w.apply(rows)
    return {"schema":"phipopulation.tick.v1","run_id":header["run_id"],"sequence":w.tick,"tick":w.tick,
            "kind":"world_tick","actor_id":None,"event_id":digest([header["run_id"],w.tick]),"pre":before,
            "post":w.summary()["state_sha256"],"actions":rows,"previous":prior,"authority":"none","backend":"rules.v1"}

def _replay(db):
    h,w,prior = _load(db)
    for seq, raw, pin in db.execute("SELECT seq,doc,sha FROM events ORDER BY seq LIMIT ?",(MAX_TICKS+1,)):
        if seq != w.tick+1 or seq > MAX_TICKS:
            raise ValueError("journal sequence invalid")
        expected = _event(w,w.plan(h["cap"]),prior,h)
        if canonical(expected) != raw or digest(expected) != pin:
            raise ValueError(f"replay integrity failed at tick {seq}")
        prior = pin
    return h,w,prior

def inspect(path):
    with connect(path) as db:
        db.execute("BEGIN")
        _,w,pin = _replay(db)
        mode, = db.execute("SELECT mode FROM control WHERE id=1").fetchone()
        return {**w.summary(),"chain_sha256":pin,"mode":mode}

def mode(path, desired):
    if desired not in ("paused","running","cancelled"):
        raise ValueError("unknown mode")
    with connect(path) as db, transaction(db):
        existing, = db.execute("SELECT mode FROM control WHERE id=1").fetchone()
        if existing == "cancelled" and desired != "cancelled":
            raise ValueError("cancelled run cannot resume; fork it")
        db.execute("UPDATE control SET mode=? WHERE id=1",(desired,))

def step(path, expected, count=1, fault=None):
    if type(count) is not int or not 1 <= count <= MAX_BURST or type(expected) is not int or expected < 0:
        raise ValueError("invalid count or expected cursor")
    with connect(path) as db:
        db.execute("BEGIN")
        h,w,pin = _replay(db)
        db.execute("COMMIT")
        if expected != w.tick or count > MAX_TICKS-w.tick:
            raise ValueError("stale cursor or total tick cap")
        for j in range(count):
            with transaction(db):
                status, = db.execute("SELECT mode FROM control WHERE id=1").fetchone()
                if status == "cancelled" or (status == "paused" and count != 1):
                    break
                last = db.execute("SELECT seq,sha FROM events ORDER BY seq DESC LIMIT 1").fetchone()
                if (last or (0,digest(h))) != (w.tick,pin):
                    raise ValueError("concurrent or duplicate tick")
                event = _event(w,w.plan(h["cap"]),pin,h)
                pin = digest(event)
                db.execute("INSERT INTO events VALUES (?,?,?)",(w.tick,canonical(event),pin))
                if fault is not None:
                    fault()
        return {**w.summary(),"chain_sha256":pin}

def branch(source, target):
    with connect(source) as src:
        src.execute("BEGIN")
        h,w,pin = _replay(src)
        create(target,h["scenario"],h["cap"],{"snapshot_sha256":pin,"tick":w.tick})
    return inspect(target)
