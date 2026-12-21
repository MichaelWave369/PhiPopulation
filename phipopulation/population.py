"""Versioned fictional identities and reproducible independent seed streams."""
import hashlib
import json
from pathlib import Path
from time import perf_counter
import tracemalloc

from .scenario import validate, unique

PREFIX = "phipopulation.population.v1"
MAX_SNAPSHOT_BYTES = 12_000_000
POLICIES = ("solitude", "explore", "commons")
CURRICULA = ("craft", "study", "care", "observe")
ALLOCATION = {"quiet-ness": "independent uniform integer 0..999",
              "exploration": "independent uniform integer 0..999",
              "cooperation": "uniform base jitter 0..499 plus half the exploration attribute"}

def canonical(obj):
    return json.dumps(obj, separators=(",", ":"), sort_keys=True, ensure_ascii=True, allow_nan=False).encode("ascii")

def digest(obj):
    return hashlib.sha256(canonical(obj)).hexdigest()

def draw(seed, identity, stream, limit):
    if not 1 <= limit <= 2**64:
        raise ValueError("draw limit outside algorithm bounds")
    # Rejection sampling avoids modulo bias. Streams do not depend on draw ordering.
    cutoff = 2**64 - (2**64 % limit)
    n = 0
    while True:
        value = int(digest([PREFIX, seed, identity, stream, n])[:16], 16)
        if value < cutoff:
            return value % limit
        n += 1

def generate(scenario):
    cfg = validate(scenario)
    seed, size = cfg["seed"], cfg["size"]
    entities = []
    for i in range(size):
        exploration = draw(seed, i, "exploration", 1000)
        entities.append({
            "id": f"seed-{seed:016x}-entity-{i:05d}",
            "label": f"Fictional participant {i + 1:05d}",
            "policy": POLICIES[draw(seed, i, "policy", len(POLICIES))],
            "policy_version": 1,
            "state_version": 1,
            "preferences": {"solitude":draw(seed, i, "solitude", 1000), "exploration":exploration,
                            "cooperation":draw(seed, i, "cooperation-jitter", 500) + exploration // 2},
            "capability": CURRICULA[draw(seed, i, "capability", len(CURRICULA))],
            "home": i % min(9, size),
            "resources": 3 + draw(seed, i, "resources", 8),
            "opt_in": False,
            "memory": []})
    return {"schema":PREFIX,"classification":"RULE_SIMULATION","authority":"none","scenario":cfg,
            "topology":{"kind":"ring","nodes":min(size,9)}, "entities":entities}

def snapshot(scenario):
    state = generate(scenario)
    return {"schema":"phipopulation.snapshot.v1","state":state,"sha256":digest(state)}

def encode_snapshot(scenario):
    return canonical(snapshot(scenario)) + b"\n"

def import_snapshot(raw):
    if len(raw) > MAX_SNAPSHOT_BYTES:
        raise ValueError("snapshot exceeds size cap")
    try:
        doc = json.loads(raw.decode("utf-8"),object_pairs_hook=unique)
        if type(doc) is not dict or set(doc) != {"schema","state","sha256"}:
            raise ValueError("invalid envelope")
        if type(doc["state"]) is not dict or type(doc["state"].get("scenario")) is not dict:
            raise ValueError("invalid state")
        # This is a genesis snapshot; verify identities and original state by recomputation.
        expected = snapshot(doc["state"]["scenario"])
        if canonical(doc) != canonical(expected):
            raise ValueError("snapshot fingerprint or genesis content mismatch")
        return expected
    except (RecursionError, TypeError, KeyError, OverflowError) as exc:
        raise ValueError("invalid snapshot") from exc

def save(path: Path, scenario):
    expected = encode_snapshot(scenario)
    with path.open("xb") as stream:
        stream.write(expected)

def measure(scenario):
    # Report allocator peak (not RSS) and uninstrumented elapsed time separately.
    begin = perf_counter()
    first = encode_snapshot(scenario)
    elapsed = perf_counter() - begin
    tracemalloc.start()
    try:
        second = encode_snapshot(scenario)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    if first != second:
        raise RuntimeError("repeated generation differs")
    return {"classification":"RULE_SIMULATION","authority":"none","size":scenario["size"],
            "seconds":elapsed,"python_peak_allocated_bytes":peak,"canonical_bytes":len(first),
            "sha256":import_snapshot(first)["sha256"]}
