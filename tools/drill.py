"""Offline synthetic backup drill. Split creation and restore for a second host."""

import argparse
import hashlib
import json
import shutil
import sqlite3
import sys
import threading
import time
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app  # noqa: E402
import ops
import service
import storage
import workflow


def create(folder, count):
    if count < 1 or shutil.disk_usage(folder.parent).free < 3 * count * 1024**2:
        raise ValueError("Insufficient space for source, staging and backup")
    folder.mkdir()
    data = folder / "source"
    store = storage.Store(data / "project")
    store.restore(Path("qa/S02.zip").read_bytes(), app.validate_import)
    with closing(sqlite3.connect(data / "api.sqlite")) as db:
        db.executescript(
            service.SCHEMA
            + workflow.SCHEMA
            + "CREATE TABLE synthetic(id INTEGER PRIMARY KEY, stamp TEXT, payload BLOB, sha TEXT)"
        )
        for i in range(count):
            blob = hashlib.shake_256(f"openmath-{i}".encode()).digest(1024**2)
            with db:
                db.execute(
                    "INSERT INTO synthetic VALUES(?,?,?,?)",
                    (i, datetime.now(UTC).isoformat(), blob, storage.digest(blob)),
                )
    point = ops.backup(data, folder / "backup", threading.Lock())
    print(
        json.dumps(
            dict(
                point=str(point),
                records=count,
                logical=count * 1024**2,
                physical=sum(
                    p.stat().st_blocks * 512 for p in data.rglob("*") if p.is_file()
                ),
            )
        )
    )


def check(point, folder, count):
    start = time.monotonic()
    report = ops.restore(point, folder)
    with closing(sqlite3.connect(folder / "api.sqlite")) as db:
        for i, blob, sha in db.execute(
            "SELECT id,payload,sha FROM synthetic ORDER BY id"
        ):
            if (
                storage.digest(blob) != sha
                or hashlib.shake_256(f"openmath-{i}".encode()).digest(1024**2) != blob
            ):
                raise ValueError(i)
        if db.execute("SELECT count(*) FROM synthetic").fetchone()[0] != count:
            raise ValueError("record loss")
        with db:
            db.execute("CREATE TABLE probe(ready INTEGER)")
            db.execute("INSERT INTO probe VALUES(1)")
    with closing(sqlite3.connect(folder / "api.sqlite")) as db:
        if db.execute("SELECT ready FROM probe").fetchone() != (1,):
            raise ValueError("probe")
    print(
        json.dumps(
            dict(report, verified=count, elapsed=time.monotonic() - start),
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("folder", type=Path)
    cli.add_argument("--restore", type=Path)
    cli.add_argument("--mib", type=int, default=16)
    args = cli.parse_args()
    if args.restore:
        check(args.restore, args.folder, args.mib)
    else:
        create(args.folder, args.mib)
