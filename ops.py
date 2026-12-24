"""Private server backups. Use only with the trusted operator's own repository."""

import argparse
import logging
import os
import re
import sqlite3
import tempfile
import threading
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from storage import Store, atomic, decode, digest, encode, require, sync_dir, unpack

BLOCK = 1024 * 1024
HASH = r"[a-f0-9]{64}"
ITEM = rf"project/(?:documents/notebook|blobs|releases|refs)/{HASH}\.json"
HEAD = "project/project.json"
DB = "api.sqlite"


def integrity(path):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)])
        require(not db.execute("PRAGMA foreign_key_check").fetchall())
        tables = {}
        for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type='table'"):
            require(re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", name))
            tables[name] = db.execute(f'SELECT count(*) FROM "{name}"').fetchone()[0]
        return tables


def backup(data, repo, lock):
    root, repo = Path(data).resolve(), Path(repo).resolve()
    require(not repo.is_relative_to(root) and not root.is_relative_to(repo))
    require((root / "project").is_dir() or (root / DB).is_file())
    repo.mkdir(parents=True, exist_ok=True, mode=0o700)
    files = {}
    with tempfile.TemporaryDirectory(dir=repo) as tmp:
        with lock:
            now = datetime.now(timezone.utc)
            day = repo / now.strftime("%Y-%m-%d")
            persisted = {}
            for path in (root / "project").rglob("*.json"):
                name = path.relative_to(root).as_posix()
                if re.fullmatch(ITEM, name):
                    require(path.resolve() == path)
                    persisted[name] = path
            if (root / HEAD).exists():
                head = Path(tmp) / "head"
                head.write_bytes((root / HEAD).read_bytes())
                persisted[HEAD] = head
                Store(root / "project").load()
            if (root / DB).exists():
                dbcopy = Path(tmp) / DB
                with (
                    closing(sqlite3.connect(root / DB)) as src,
                    closing(sqlite3.connect(dbcopy)) as dst,
                ):
                    src.backup(dst)
                persisted[DB] = dbcopy
        require(persisted)
        day.mkdir(mode=0o700, exist_ok=True)
        sync_dir(repo)
        schema = integrity(dbcopy) if DB in persisted else {}
        for name, path in persisted.items():
            chunks = []
            with path.open("rb") as source:
                while block := source.read(BLOCK):
                    sha = digest(block)
                    atomic(day / sha, block)
                    chunks.append(sha)
            if name not in (HEAD, DB):
                require(digest(path.read_bytes()) == path.stem)
            files[name] = chunks
        manifest = encode(
            dict(schema=1, utc=now.isoformat(), files=files, tables=schema)
        )
        point = day / (now.strftime("%H%M%S%f") + "-" + digest(manifest) + ".json")
        atomic(point, manifest)
        return point


def restore(point, destination):
    """Validate and publish under a fresh directory name. Never replace live data."""
    from app import validate_import

    point = Path(point).resolve()
    destination = Path(destination).absolute()
    require(not destination.exists() and not destination.is_symlink())
    raw = point.read_bytes()
    require(point.stem.endswith("-" + digest(raw)))
    manifest = decode(raw)
    require(manifest["schema"] == 1 and manifest["files"])
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        stage = Path(tmp) / "candidate"
        store = Store(stage / "project")
        releases = []
        for name, chunks in manifest["files"].items():
            require(name in (HEAD, DB) or re.fullmatch(ITEM, name))
            path = stage / name
            with path.open("xb") as out:
                for sha in chunks:
                    require(re.fullmatch(HASH, sha))
                    chunk = point.parent / sha
                    require(chunk.stat().st_size <= BLOCK)
                    block = chunk.read_bytes()
                    require(digest(block) == sha)
                    out.write(block)
                out.flush()
                os.fsync(out.fileno())
            if name not in (HEAD, DB):
                require(digest(path.read_bytes()) == path.stem)
                if name.startswith("project/releases/"):
                    releases.append(path)
        for path in releases:
            head = path.read_bytes()
            files = {"project.json": head}
            for entry in decode(head)["attachments"]:
                key = entry["path"]
                require(re.fullmatch(ITEM, "project/" + key))
                files[key] = (store.root / key).read_bytes()
            unpack(files)
        state = store.load()
        if state is not None:
            validate_import(state)
        if (stage / DB).exists():
            require(integrity(stage / DB) == manifest["tables"])
        for path in [*reversed(sorted(stage.rglob("*"))), stage]:
            if path.is_dir():
                sync_dir(path)
        stage.chmod(0o700)
        stage.rename(destination)
        sync_dir(destination.parent)
        return dict(
            utc=manifest["utc"],
            revisions=len(releases),
            runs=len(state["runs"]) if state else 0,
            tables=manifest["tables"],
        )


def schedule(data, repo, lock):
    def worker():
        while True:
            start = time.monotonic()
            try:
                point = backup(data, repo, lock)
                print("OPS-12", point, flush=True)
            except Exception:
                logging.exception("OPS-12 backup failed")
                time.sleep(60)
            else:
                elapsed = time.monotonic() - start
                if elapsed > 300:
                    logging.warning("OPS-12 backup took %.1fs", elapsed)
                time.sleep(max(1, 600 - elapsed))

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    return thread


def schedule_team(root, repo, guard):
    def worker():
        while True:
            started = time.monotonic()
            failed = False
            for database in root.glob("*/*/api.sqlite"):
                org, project = database.relative_to(root).parts[:2]
                try:
                    require(database.resolve() == database.absolute())
                    point = backup(
                        database.parent, repo / org / project, guard(org, project)
                    )
                    print("OPS-12", point, flush=True)
                except Exception:
                    failed = True
                    logging.exception("OPS-12 team backup failed")
            time.sleep(max(1, (60 if failed else 600) - (time.monotonic() - started)))

    threading.Thread(target=worker, daemon=True, name="team-backup").start()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["offline-backup", "restore"])
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    if args.command == "offline-backup":
        print(backup(args.source, args.target, threading.Lock()))
    else:
        print(restore(args.source, args.target))
