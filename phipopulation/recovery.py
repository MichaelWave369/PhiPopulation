"""Bounded, validated SQLite journal backups, never overwrite or auto-restore."""
import argparse
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import os
import sqlite3
from tempfile import TemporaryDirectory
from time import monotonic

from .journal import inspect
from .population import canonical

MAX_BYTES=64*1024*1024
DEADLINE=20

def _read_pin(path):
    fingerprint=sha256()
    read=0
    with path.open("rb") as f:
        while data:=f.read(65536):
            read+=len(data)
            if read>MAX_BYTES:
                raise ValueError("journal exceeds backup limit")
            fingerprint.update(data)
    return fingerprint.hexdigest()

def copy_verified(source,target):
    source,target=Path(source),Path(target)
    if target.exists() or target.is_symlink() or not source.is_file() or source.is_symlink():
        raise ValueError("require an existing source and a fresh destination")
    if source.stat().st_size>MAX_BYTES:
        raise ValueError("journal exceeds backup limit")
    end=monotonic()+DEADLINE
    with TemporaryDirectory(prefix=".phipop-recovery-",dir=target.absolute().parent) as work:
        stage=Path(work)/"verified.sqlite"
        with closing(sqlite3.connect(source.resolve().as_uri()+"?mode=ro",uri=True,timeout=2)) as a, closing(sqlite3.connect(stage)) as b:
            page_size,=a.execute("PRAGMA page_size").fetchone()
            pages,=a.execute("PRAGMA page_count").fetchone()
            if page_size*pages>MAX_BYTES:
                raise ValueError("journal backup size exceeds cap")
            def bounded(status,remaining,total):
                if total*page_size>MAX_BYTES or monotonic()>end:
                    raise ValueError("backup budget exceeded")
            a.backup(b,pages=64,progress=bounded,sleep=.025)
            b.execute("PRAGMA journal_mode=DELETE")
        state=inspect(stage)
        sha=_read_pin(stage)
        with stage.open("r+b") as stream:
            os.fsync(stream.fileno())
        # Exclusive same-filesystem link. Do not fall back to replacement or in-place writes.
        os.link(stage,target)
    return {"schema":"phipopulation.backup.v1","authority":"none","classification":"RULE_SIMULATION",
            "sha256":sha,"tick":state["tick"],"state_sha256":state["state_sha256"],"chain_sha256":state["chain_sha256"]}

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source",type=Path)
    cli.add_argument("fresh_destination",type=Path)
    args=cli.parse_args()
    try:
        result=copy_verified(args.source,args.fresh_destination)
    except (OSError,ValueError,sqlite3.Error) as exc:
        cli.error(str(exc))
    print(canonical(result).decode("ascii"))

if __name__=="__main__":
    main()
