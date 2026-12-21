"""Local command-line entry point."""
import argparse
import json
from pathlib import Path

from .scenario import load, validate
from .population import import_snapshot, measure, save


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m phipopulation")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("validate").add_argument("scenario", type=Path)
    generate = commands.add_parser("generate")
    generate.add_argument("scenario", type=Path)
    generate.add_argument("output", type=Path)
    bench = commands.add_parser("benchmark-population")
    bench.add_argument("scenario", type=Path)
    bench.add_argument("--size", type=int, default=1000)
    commands.add_parser("verify-genesis").add_argument("snapshot", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "verify-genesis":
            from .population import MAX_SNAPSHOT_BYTES
            with args.snapshot.open("rb") as stream:
                snap = import_snapshot(stream.read(MAX_SNAPSHOT_BYTES + 1))
            print(json.dumps({"classification":"RULE_SIMULATION","authority":"none","sha256":snap["sha256"]}))
            return 0
        scenario = load(args.scenario)
        if args.command == "generate":
            save(args.output, scenario)
            print(args.output)
            return 0
        if args.command == "benchmark-population":
            print(json.dumps(measure(validate({**scenario,"size":args.size}))))
            return 0
    except (OSError, UnicodeError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps({"classification":"DESIGN", "authority":"none", "scenario":scenario}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
