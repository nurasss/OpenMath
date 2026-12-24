"""Single writer project store. Only project.json mutates after commit."""

import hashlib
import io
import json
import os
import struct
import tempfile
import threading
import zipfile
import zlib
from pathlib import Path

LIMIT = 30_000_000
HEAD = "project.json"


def require(condition):
    if not condition:
        raise ValueError(
            "Неверная структура, версия, размер или контрольная сумма проекта"
        )


def encode(obj):
    return json.dumps(
        obj, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":")
    ).encode("utf8")


def unique(fields):
    obj = dict(fields)
    require(len(fields) == len(obj))
    return obj


def decode(data):
    return json.loads(data.decode("utf8"), object_pairs_hook=unique)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check_cells(cells):
    require(isinstance(cells, list) and len(cells) <= 1000)
    ids = [c["objectId"] for c in cells if isinstance(c, dict) and "objectId" in c]
    require(
        all(isinstance(i, str) and 0 < len(i) <= 160 for i in ids)
        and len(ids) == len(set(ids))
    )
    for cell in cells:
        require(
            isinstance(cell, dict)
            and all(
                isinstance(cell.get(k), str) and len(cell[k]) <= limit
                for k, limit in (("name", 64), ("expr", 8192), ("unit", 32))
            )
        )


def package(state, rev):
    require(isinstance(state, dict) and type(rev) is int and 1 <= rev <= 2**53)
    project = state.get("projectId", "local")
    require(isinstance(project, str) and 0 < len(project) <= 256)
    check_cells(state.get("cells"))
    runs = state.get("runs")
    require(isinstance(runs, list) and len(runs) <= 2000)
    files = {}
    attachments = []

    def attach(folder, obj):
        data = encode(obj)
        sha = digest(data)
        path = f"{folder}/{sha}.json"
        files[path] = data
        attachments.append(
            dict(path=path, sha256=sha, length=len(data), type="application/json")
        )
        return path

    refs = {}
    for run in runs:
        require(isinstance(run, dict))
        rid = run.get("runId")
        require(isinstance(rid, str) and rid and rid not in refs)
        check_cells(run.get("cells"))
        require(
            isinstance(run.get("results"), list)
            and len(run["results"]) == len(run["cells"])
            and all(isinstance(r, dict) for r in run["results"])
        )
        refs[rid] = attach("blobs", run)
    index = attach("refs", refs)
    doc = attach("documents/notebook", dict(state, runs=list(refs)))
    artifact = dict(
        artifactId="notebook", rev=rev, path=doc, owners=["local"], dependencies=[index]
    )
    files[HEAD] = encode(
        dict(
            schemaVersion=1,
            projectId=project,
            artifacts=[artifact],
            attachments=attachments,
        )
    )
    require(sum(map(len, files.values())) <= LIMIT)
    return files


def unpack(files):
    manifest = decode(files[HEAD])
    (artifact,) = manifest["artifacts"]
    rev = artifact["rev"]
    state = decode(files[artifact["path"]])
    (index,) = artifact["dependencies"]
    refs = decode(files[index])
    require(isinstance(state["runs"], list) and len(state["runs"]) <= 2000)
    require(len(set(state["runs"])) == len(state["runs"]))
    paths = [refs[key] for key in state["runs"]]
    require(len(set(paths)) == len(paths))
    state["runs"] = [decode(files[path]) for path in paths]
    # Recreate the complete canonical file set. This checks every byte, link
    # and allowed pathname without ever extracting an untrusted archive.
    require(files == package(state, rev))
    return state


def sync_dir(path):
    if hasattr(os, "O_DIRECTORY"):
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def atomic(path, data):
    if path.name != HEAD and path.exists() and path.read_bytes() == data:
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
            require(tmp.read_bytes() == data)
            os.replace(tmp, path)
            sync_dir(path.parent)
        finally:
            stream.close()
            tmp.unlink(missing_ok=True)


class Store:
    def __init__(self, directory: Path | str):
        self.root = Path(directory)
        self.lock = threading.RLock()
        self.head = self.root / HEAD
        for folder in ("documents/notebook", "refs", "blobs", "releases"):
            (self.root / folder).mkdir(parents=True, exist_ok=True)
        sync_dir(self.root / "documents")
        sync_dir(self.root)

    def _read(self):
        require(self.head.stat().st_size <= LIMIT)
        files = {HEAD: self.head.read_bytes()}
        entries = decode(files[HEAD])["attachments"]
        require(len(entries) <= 2002)
        remaining = LIMIT - len(files[HEAD])
        for entry in entries:
            name = entry["path"]
            path = self.root / name
            require(
                path.resolve().is_relative_to(self.root.resolve())
                and path.is_file()
                and name not in files
            )
            remaining -= path.stat().st_size
            require(remaining >= 0)
            files[name] = path.read_bytes()
        return files

    def load(self):
        with self.lock:
            return unpack(self._read()) if self.head.exists() else None

    def unreachable(self):
        """Dry run only. Retain all historic releases, fail on broken manifests."""
        with self.lock:
            live: set[str] = set()
            manifests = list((self.root / "releases").glob("*.json"))
            if self.head.exists():
                manifests.append(self.head)
            for path in manifests:
                raw = path.read_bytes()
                require(path == self.head or path.stem == digest(raw))
                live.update(a["path"] for a in decode(raw)["attachments"])
            return sorted(
                str(p.relative_to(self.root))
                for p in (self.root / "blobs").glob("*.json")
                if str(p.relative_to(self.root)) not in live
            )

    def _commit(self, files):
        for name, data in files.items():
            if name != HEAD:
                atomic(self.root / name, data)
        manifest = files[HEAD]
        atomic(self.root / "releases" / (digest(manifest) + ".json"), manifest)
        atomic(self.head, manifest)

    def save(self, state):
        with self.lock:
            rev = 1
            if self.head.exists():
                rev += decode(self.head.read_bytes())["artifacts"][0]["rev"]
            self._commit(package(state, rev))

    def export(self):
        with self.lock:
            files = self._read()
            unpack(files)
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", allowZip64=False) as archive:
                for name, data in files.items():
                    archive.writestr(name, data)
            return buf.getvalue()

    def restore(self, data, validate=None):
        with self.lock:
            state, files = parse_archive(data)
            if validate:
                validate(state)
                self.save(state)
            else:
                self._commit(files)
            return state


def parse_archive(data):
    try:
        require(22 <= len(data) <= LIMIT + 1024**2)
        magic, disk, start, count, total, size, offset, comment = struct.unpack(
            "<4s4H2IH", data[-22:]
        )
        require(
            magic == b"PK\x05\x06"
            and disk == start == comment == 0
            and count == total <= 2003
            and size <= 512 * 1024
            and offset + size + 22 == len(data)
        )
        files = {}
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            require(len(archive.infolist()) == count)
            remaining = LIMIT
            for info in archive.infolist():
                remaining -= info.file_size
                require(
                    remaining >= 0
                    and info.filename not in files
                    and info.orig_filename == info.filename
                    and info.flag_bits == 0
                    and info.compress_type == 0
                    and info.file_size == info.compress_size
                )
                files[info.filename] = archive.read(info)
        state = unpack(files)
    except (
        KeyError,
        TypeError,
        AttributeError,
        RuntimeError,
        ValueError,
        zipfile.BadZipFile,
        EOFError,
        zlib.error,
        struct.error,
        OverflowError,
    ) as err:
        raise ValueError("Повреждённый или неподдерживаемый проект") from err
    return state, files


def checked_archive(data):
    import subprocess

    require(len(data) <= LIMIT + 1024**2)
    try:
        from isolated import worker

        result = worker(__file__, data, 6, LIMIT)
        return decode(result)
    except subprocess.SubprocessError as err:
        raise ValueError("Недопустимый ZIP или превышен лимит") from err


if __name__ == "__main__":
    import sys

    if sys.platform == "linux":
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from isolated import restrict_linux

        restrict_linux(768, LIMIT)
    snapshot, _ = parse_archive(sys.stdin.buffer.read(LIMIT + 1024**2 + 1))
    sys.stdout.buffer.write(encode(snapshot))
