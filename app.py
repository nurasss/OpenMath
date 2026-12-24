"""OpenMath local, single-user loopback server."""

import argparse
import json
import sqlite3
import sys
import uuid
import webbrowser
from contextlib import closing
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Lock
from typing import Any

import exchange
import isolated as engine
import service
from storage import Store, checked_archive

write_lock = Lock()
jobs_lock = Lock()

jobs: dict[str, dict[str, Any]] = {}
WEB = Path(__file__).parent / "web"


def initial():
    return dict(
        cells=[
            dict(name=n, expr=e, unit=u)
            for n, e, u in [
                ("L", "12 см", "мм"),
                ("W", "50 мм", "мм"),
                ("S", "L * W", "мм²"),
                ("C", "2 + 3 × 4", ""),
            ]
        ],
        runs=[],
        precision=6,
    )


def calculate(cells):
    if (
        not isinstance(cells, list)
        or len(cells) > 1000
        or any(
            not isinstance(c, dict)
            or any(
                not isinstance(c.get(k), str) or len(c[k]) > limit
                for k, limit in [("name", 64), ("expr", 8192), ("unit", 32)]
            )
            for c in cells
        )
    ):
        raise ValueError("Cell limits")
    from storage import check_cells

    check_cells(cells)
    return engine.calculate(cells) if cells else []


def replay(run):
    from formats import validate_run

    validate_run(run)
    results = calculate(run["cells"])
    if not engine.releasable(results):
        return False
    if run["engineVersion"] == engine.ENGINE_VERSION:
        return results == run["results"] and run.get("numericPolicy", "1.1") == "1.1"
    import math

    def close(a, b):
        if isinstance(a, list):
            return isinstance(b, list) and len(a) == len(b) and all(map(close, a, b))
        return math.isclose(a, b, rel_tol=0, abs_tol=0)

    return (
        bool(results)
        and len(results) == len(run["results"])
        and all(
            a["status"] == b["status"] == "ok"
            and a.get("unit") == b.get("unit")
            and a["deps"] == b["deps"]
            and a["inputs"] == b["inputs"]
            and a.get("iterations") == b.get("iterations")
            and a.get("residual") == b.get("residual")
            and close(a["value"], b["value"])
            for a, b in zip(results, run["results"])
        )
    )


class Conflict(Exception):
    pass


def validate_import(state, progress=None):
    def precision_ok(obj):
        return type(obj["precision"]) is int and 0 <= obj["precision"] <= 12

    if not precision_ok(state) or state.get("projectId", "local") != "local":
        raise ValueError()
    calculate(state["cells"])
    for i, run in enumerate(state["runs"], 1):
        if progress:
            progress(i - 1, len(state["runs"]))
        datetime.fromisoformat(run["date"])
        if (
            not precision_ok(run)
            or run["expressionRev"] != i
            or run["tolerance"] != 1e-6
        ):
            raise ValueError()
        matches = replay(run)
        if run["engineVersion"] == "1.0":
            run["verification"] = "verified" if matches else "quarantined"
        elif not matches:
            raise ValueError("Invalid run")
    if progress:
        progress(len(state["runs"]), len(state["runs"]))
    state["version"] = str(uuid.uuid4())


remote_client = None


class Handler(BaseHTTPRequestHandler):
    server: ThreadingHTTPServer
    timeout = 15

    def send(self, data, code=200, mime="application/json"):
        if code >= 400:
            mime = "application/problem+json"
        if not isinstance(data, bytes):
            data = json.dumps(data, allow_nan=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; object-src 'none'",
        )
        self.end_headers()
        self.wfile.write(data)

    def problem(self, code, status=422):
        self.send(
            dict(code=code, traceId=str(uuid.uuid4()), action="Check input and retry"),
            status,
        )

    def do_GET(self):
        host = "127.0.0.1:" + str(self.server.server_port)
        if self.headers.get("Sec-Fetch-Site") == "cross-site":
            return self.problem("ORIGIN", 403)
        if (
            self.headers.get("Host") != host
            or self.headers.get("Origin", "http://" + host) != "http://" + host
        ):
            return self.problem("ORIGIN", 403)
        if self.command == "POST" and self.headers.get("Content-Type") not in (
            "application/json",
            "application/zip",
        ):
            return self.problem("CONTENT_TYPE")
        try:
            self.connection.settimeout(15)
            if self.command == "GET" and self.path in ("/remote/head", "/remote/sheet"):
                if remote_client is None:
                    return self.send(dict(enabled=False))
                try:
                    status, data = remote_client(
                        "owner", "/v1/artifacts/sheet/latest", {}, None
                    )
                except OSError:
                    return self.problem("OFFLINE", 503)
                if status != 200:
                    return self.send(data, status)
                if self.path == "/remote/head":
                    return self.send(
                        dict(enabled=True, rev=data["rev"], status=data.get("status"))
                    )
                if data["rev"]:
                    calculate(data["body"]["cells"])
                return self.send(dict(enabled=True, **data))
            if self.path.startswith("/jobs/"):
                key = self.path.split("/")[-1]
                with jobs_lock:
                    task = jobs.get(key)
                    if not task:
                        return self.problem("NOT_FOUND", 404)
                    if self.command == "POST":
                        task["stop"].set()
                    progress = task["progress"]
                return self.send(dict(progress=progress))
            with write_lock:
                self.route()
        except engine.CalculationLimit:
            self.problem("CALCULATION_LIMIT", 429)
        except Conflict:
            self.problem("BASE_CHANGED", 412)
        except (OSError, sqlite3.Error):
            self.problem("STORAGE", 507)
        except Exception as ex:
            self.problem(type(ex).__name__)

    do_POST = do_GET

    def route(self):
        p = self.path
        if self.command == "GET":
            if p in ("/", "/app.js", "/style.css"):
                name = "index.html" if p == "/" else p[1:]
                return self.send(
                    (WEB / name).read_bytes(),
                    mime={
                        "/": "text/html",
                        "/app.js": "text/javascript",
                        "/style.css": "text/css",
                    }[p]
                    + "; charset=utf-8",
                )
            if p == "/state":
                current = store.load() or initial()
                for item in current["runs"]:
                    if item["engineVersion"] == "1.0" and "verification" not in item:
                        item["verification"] = (
                            "verified" if replay(item) else "quarantined"
                        )
                return self.send(current)
            if p == "/backup":
                return self.send(store.export(), mime="application/zip")
            if not p.startswith("/v1/"):
                return self.problem("NOT_FOUND", 404)
            body = {}
        else:
            size = int(self.headers["Content-Length"])
            if not 0 < size <= 32000000:
                return self.problem("LIMIT", 429)
            raw = self.rfile.read(size)
            if p == "/inspect":
                sample = checked_archive(raw)
                return self.send(
                    dict(
                        bytes=len(raw),
                        cells=len(sample["cells"]),
                        runs=len(sample["runs"]),
                    )
                )
            if p == "/restore":
                self.check_base()
                key = self.headers.get("X-Job", str(uuid.uuid4()))
                task: dict[str, Any] = dict(stop=Event(), progress=0)
                with jobs_lock:
                    jobs[key] = task

                def progress(done, total):
                    if task["stop"].is_set():
                        raise InterruptedError()
                    task["progress"] = done / max(total, 1)

                try:
                    candidate = checked_archive(raw)
                    validate_import(candidate, progress)
                    store.save(candidate)
                    return self.send(dict(restored=True))
                except InterruptedError:
                    return self.problem("CANCELLED", 409)
                finally:
                    with jobs_lock:
                        jobs.pop(key, None)
            from storage import decode

            body = decode(raw)
            if p == "/links":
                import links

                state = self.check_base()
                with closing(sqlite3.connect(root / "api.sqlite")) as db:
                    db.executescript(service.SCHEMA)
                    log = links.apply(state, db, body)
                    links.commit(db, store, state, log)
                return self.send(dict(cells=state["cells"], version=state["version"]))
            if p == "/calculate":
                return self.send(calculate(body["cells"]))
            if p in ("/save", "/run"):
                state = self.check_base()
                state.update(
                    cells=body["cells"],
                    precision=max(0, min(12, int(body["precision"]))),
                    version=str(uuid.uuid4()),
                )
                results = calculate(state["cells"])
                run = None
                if p == "/run":
                    if not engine.releasable(results):
                        trace = uuid.uuid4().hex
                        with (
                            closing(sqlite3.connect(root / "api.sqlite")) as audit,
                            audit,
                        ):
                            audit.execute(
                                "INSERT INTO cmd_audit(actor,action,trace,outcome) VALUES(?,?,?,?)",
                                ("owner", "/run", trace, "INVALID_RUN"),
                            )
                        return self.send(
                            dict(
                                code="INVALID_RUN", traceId=trace, action="check_cells"
                            ),
                            422,
                        )
                    run = dict(
                        runId=str(uuid.uuid4()),
                        expressionRev=len(state["runs"]) + 1,
                        cells=state["cells"],
                        results=results,
                        precision=state["precision"],
                        date=datetime.now(timezone.utc).isoformat(),
                        seed=0,
                        tolerance=1e-6,
                        engineVersion=engine.ENGINE_VERSION,
                        numericPolicy="1.1",
                        schemaVersion=1,
                        verification="verified",
                        status="ok",
                    )
                    if body.get("derivedFrom"):
                        if not any(
                            x["runId"] == body["derivedFrom"] for x in state["runs"]
                        ):
                            return self.problem("UNKNOWN_RUN")
                        run["derivedFrom"] = body["derivedFrom"]
                    state["runs"].append(run)
                store.save(state)
                return self.send(
                    dict(version=state["version"], run=run, results=results)
                )
            if p == "/replay":
                return self.send(dict(match=replay(body)))
            if p == "/csv":
                from formats import parse_csv

                return self.send(
                    parse_csv(body["text"].encode(), body["delimiter"], body["gap"])
                )
        if p.startswith("/v1/"):
            db = sqlite3.connect(root / "api.sqlite")
            try:
                if self.command == "POST" and p.startswith("/v1/queue/"):
                    import workflow

                    status, data = workflow.resolve(db, p[len("/v1/queue/") :], body)
                    return self.send(data, status)
                headers = {
                    k: self.headers[k]
                    for k in ("If-Match", "Idempotency-Key")
                    if k in self.headers
                }

                def prepare(packet):
                    if packet.get("kind") in (
                        "ParameterSet",
                        "DesignValues",
                        "CalcSheet",
                        "ResultSeries",
                    ):
                        try:
                            exchange.prepare(store.load(), packet, replay)
                        except (IndexError, ValueError, KeyError, TypeError):
                            raise service.Problem(422, "SOURCE")

                code, data = service.dispatch(
                    db, self.command, p, headers, body, prepare=prepare
                )
                return self.send(data, code)
            finally:
                db.close()
        self.problem("NOT_FOUND", 404)

    def check_base(self):
        state = store.load() or initial()
        if self.headers.get("If-Match", "") != state.get("version", ""):
            raise Conflict()
        return state


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path.home() / ".openmath")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--backup-dir", type=Path)
    parser.add_argument("--sync", type=Path)
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()
    root = args.data
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    lockfile = (root / "writer.lock").open("a+b")
    if sys.platform == "win32":
        import msvcrt

        lockfile.seek(0)
        msvcrt.locking(lockfile.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(lockfile, fcntl.LOCK_EX | fcntl.LOCK_NB)
    store = Store(root / "project")

    import links

    with closing(sqlite3.connect(root / "api.sqlite")) as journal:
        journal.executescript(service.SCHEMA)
        links.recover(journal, store)
    httpd = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    url = f"http://127.0.0.1:{httpd.server_port}"
    if args.backup_dir:
        import ops

        ops.schedule(root, args.backup_dir, write_lock)
    if args.sync:
        import sync

        remote_client = sync.transport(args.sync)
        sync.schedule(root, args.sync)
    print(url, flush=True)
    if args.open:
        webbrowser.open(url)
    httpd.serve_forever()
