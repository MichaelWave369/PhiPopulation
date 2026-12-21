"""Local command-line entry point."""
import argparse
import json
from pathlib import Path

from .scenario import load


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m phipopulation")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("validate").add_argument("scenario", type=Path)
    args = parser.parse_args()
    try:
        scenario = load(args.scenario)
    except (OSError, UnicodeError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps({"classification":"DESIGN", "authority":"none", "scenario":scenario}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
