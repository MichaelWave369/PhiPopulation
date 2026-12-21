"""Strictly typed, bounded scenario ingestion. No external execution paths."""
import json
from pathlib import Path

SCHEMA = "phipopulation.scenario.v1"
FIELDS = frozenset(("schema","name","seed","size","classification","authority"))
MAX_BYTES = 4096


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate field")
        result[key] = value
    return result


def validate(value):
    if type(value) is not dict or value.keys() != FIELDS:
        raise ValueError("unknown or missing scenario fields")
    if (value["schema"], value["classification"], value["authority"]) != (SCHEMA, "SIMULATION", "none"):
        raise ValueError("invalid schema, classification or authority")
    name = value["name"]
    if type(name) is not str or not 1 <= len(name) <= 80 or not name.isprintable():
        raise ValueError("invalid name")
    for key, lo, hi in (("seed", 0, 2**64-1), ("size",1,10_000)):
        if type(value[key]) is not int or not lo <= value[key] <= hi:
            raise ValueError(f"invalid {key}")
    return dict(value)


def load(path: Path):
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("scenario too large")
    try:
        return validate(json.loads(raw.decode("utf-8"), object_pairs_hook=unique))
    except RecursionError as exc:
        raise ValueError("scenario too deeply nested") from exc
