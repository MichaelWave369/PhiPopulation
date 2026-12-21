"""Explicit mock-only bridge; nothing here can dispatch, write back, or open a URL."""
import argparse
import json
from pathlib import Path
import re

from .population import canonical,digest
from .scenario import unique

MAPPINGS={
    "PhiGenesis":"fictional-formation",
    "Altermath":"relationship-descriptor",
    "PhiField":"measurement-vector",
    "PhiLemma":"proof-obligation",
    "PhiInfinitum":"experiment-receipt",
    "phibot":"policy-metadata",
    "PhiMadaPrime":"anonymous-workforce-fixture",
    "PhiMarket":"isolated-contract-summary",
    "SuperPhiVessel":"local-observatory-pointer",
}
FIXTURE_KEYS={"schema","source","kind","revision","authority","classification","payload"}
KEY=re.compile(r"[a-z][a-z0-9_]{0,39}\Z")
LABEL=re.compile(r"[a-zA-Z0-9 _.-]{1,80}\Z")
CAP=16384

def check_fixture(payload):
    if type(payload) is not dict or set(payload)!=FIXTURE_KEYS:
        raise ValueError("invalid fixture envelope")
    source=payload["source"]
    if type(source) is not str or MAPPINGS.get(source)!=payload["kind"] or source not in MAPPINGS:
        raise ValueError("unsupported bridge source or mapping")
    if (payload["schema"],payload["revision"],type(payload["revision"]),payload["authority"],payload["classification"])!=(
            "phipopulation.bridge.v1",1,int,"none","MOCK_FIXTURE"):
        raise ValueError("not a supported mock fixture")
    values=payload["payload"]
    if type(values) is not dict or set(values)!={"synthetic_count","fixture_label"}:
        raise ValueError("only sanitized finite count and label fields allowed")
    if type(values["synthetic_count"]) is not int or not 0<=values["synthetic_count"]<=10000 or type(values["fixture_label"]) is not str or not LABEL.fullmatch(values["fixture_label"]):
        raise ValueError("invalid fixture values")
    return {"fixture":payload,"sha256":digest(payload),"mapping_status":"MOCK_FIXTURE","live_status":"UNAVAILABLE","authority":"none"}

def fixture(source):
    if source not in MAPPINGS:
        raise ValueError("unknown source")
    return {"schema":"phipopulation.bridge.v1","source":source,"kind":MAPPINGS[source],"revision":1,"authority":"none",
            "classification":"MOCK_FIXTURE","payload":{"synthetic_count":27,"fixture_label":"Open Commons fixture"}}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--example",choices=sorted(MAPPINGS))
    group.add_argument("--inspect",type=Path)
    args=parser.parse_args()
    try:
        if args.example:
            result=check_fixture(fixture(args.example))
        else:
            with args.inspect.open("rb") as file:
                data=file.read(CAP+1)
            if len(data)>CAP:
                raise ValueError("fixture exceeds limit")
            doc=json.loads(data.decode("utf-8"),object_pairs_hook=unique)
            if type(doc) is not dict or set(doc)!={"fixture","sha256","mapping_status","live_status","authority"}:
                raise ValueError("unknown bridge bundle")
            result=check_fixture(doc["fixture"])
            if canonical(doc)!=canonical(result):
                raise ValueError("bridge bundle integrity or authority mismatch")
    except (ValueError,OSError,RecursionError,UnicodeError) as exc:
        parser.error(str(exc))
    print(canonical(result).decode("ascii"))

if __name__=="__main__":
    main()
