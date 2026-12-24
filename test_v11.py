import random
import sqlite3
import unittest
from pathlib import Path

import app
import engine
import exchange
import service
import storage
import workflow
from test_service import packet


class Candidate(unittest.TestCase):
    def test_rank(self):
        for target, code in [(24, "NON_UNIQUE"), (25, "INCONSISTENT")]:
            for reverse in (False, True):
                rows = [[1, 2, 3], [4, 5, 6], [7, 8, 9]]
                b = [6, 15, target]
                if reverse:
                    rows.reverse()
                    b.reverse()
                info: dict = {}
                with self.assertRaises(ValueError):
                    engine.solve(rows, b, info)
                self.assertEqual((info["rank"], info["code"]), (2, code))
        with self.assertRaises(ValueError):
            engine.solve([[1, 1], [1, 1.000000000000001]], [2, 2], {})
        with self.assertRaises(ValueError):
            engine.solve([[3]], [1], {}, 0)

    def test_series(self):
        rng = random.Random(110)
        for n in [1, 2, 3, 8, 16, 32, 33]:
            a = [
                [rng.randrange(-4, 5) if i != j else 5 * n for j in range(n)]
                for i in range(n)
            ]
            x = [rng.randrange(-12, 13) for i in range(n)]
            b = [sum(u * v for u, v in zip(row, x)) for row in a]
            if n == 33:
                with self.assertRaises(ValueError):
                    engine.solve(a, b, {})
                continue
            info: dict = {}
            self.assertEqual(engine.solve(a, b, info), x)
            self.assertEqual((info["eta"], info["residual"], info["rank"]), (0, 0, n))

    def test_migration(self):
        for filename, ok in [("S02", True), ("legacy-bad", False)]:
            state = storage.checked_archive(Path("qa", filename + ".zip").read_bytes())
            original = [r["results"] for r in state["runs"]]
            app.validate_import(state)
            for r in state["runs"]:
                self.assertEqual(app.replay(r), ok)
                self.assertEqual(r["verification"], "verified" if ok else "quarantined")
            self.assertEqual(original, [r["results"] for r in state["runs"]])
            if not ok:
                with self.assertRaises(ValueError):
                    exchange.prepare(
                        state,
                        dict(
                            kind="CalcSheet",
                            source=dict(rev=1, artifactId="sheet"),
                            payload=dict(runId=r["runId"], index=0),
                        ),
                        app.replay,
                    )

    def test_legacy_queue(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        p = packet("ParameterSet", "op", 1)
        self.assertEqual(service.dispatch(db, "POST", "/v1/transfers", {}, p)[0], 201)
        self.assertEqual(
            workflow.deliver(db, lambda *args: self.fail("delivered")), "invalid"
        )

    def test_scale(self):
        for unit in ("см", "м", "мм"):
            cells = [dict(name="L", expr="12 см", unit=unit)]
            r = dict(runId="r", cells=cells, results=engine.calculate(cells))
            p = dict(
                kind="ParameterSet",
                schemaVersion=1,
                source=dict(rev=1, artifactId="sheet"),
                payload=dict(runId="r", index=0, tolerance=0.02),
            )
            exchange.prepare(dict(cells=cells, runs=[r]), p, lambda r: True)
            result = service.profile("ParameterSet", p["payload"])
            self.assertEqual(result["newValue"], 120)
            self.assertEqual(
                result["tolerance"], {"см": 0.2, "м": 20, "мм": 0.02}[unit]
            )

    def test_recovery(self):
        import tempfile
        from unittest.mock import patch

        import links

        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.executescript(service.SCHEMA)
        with tempfile.TemporaryDirectory() as tmp:
            store = storage.Store(tmp)
            state = dict(app.initial(), version="after")
            log = dict(
                action="pin", ids=["L"], traceId="unique", previous=None, source=None
            )
            with (
                patch.object(store, "save", side_effect=OSError),
                self.assertRaises(OSError),
            ):
                links.commit(db, store, state, log)
            self.assertEqual(
                db.execute("SELECT count(*) FROM cmd_audit").fetchone()[0], 0
            )
            with (
                patch.object(links, "recover", side_effect=[None, OSError]),
                self.assertRaises(OSError),
            ):
                links.commit(db, store, state, log)
            for _ in range(2):
                links.recover(db, store)
            self.assertEqual(
                db.execute("SELECT count(*) FROM cmd_audit").fetchone()[0], 1
            )
            (store.root / "blobs/extra.json").write_text("{}")
            self.assertEqual(store.unreachable(), ["blobs/extra.json"])

    def test_isolation(self):
        import subprocess
        import sys

        script = """from isolated import restrict_linux
import socket,os
restrict_linux()
for call in [lambda:open('README.md'),socket.socket,lambda:os.execv('/bin/false',['false'])]:
    try:call()
    except PermissionError:continue
    raise RuntimeError('unrestricted')
"""
        subprocess.run([sys.executable, "-c", script], check=True, timeout=4)

    def test_team_proof(self):
        import hashlib
        import tempfile

        import team

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "confirmed").mkdir()
            p = packet("ParameterSet", "stamp", 1)
            db = sqlite3.connect(":memory:")
            self.addCleanup(db.close)

            def post(data, path="/v1/transfers"):
                return service.dispatch(
                    db,
                    "POST",
                    path,
                    {},
                    data,
                    prepare=lambda item: team.verify_source(folder, item),
                )

            self.assertEqual(post(p)[0], 422)
            raw = service.encode(p).encode()
            proof = folder / "confirmed" / (hashlib.sha256(raw).hexdigest() + ".json")
            proof.write_bytes(raw)
            self.assertEqual(post(p)[0], 201)
            proof.write_bytes(b"revoked")
            self.assertEqual(
                post(dict(operationId="accept"), "/v1/transfers/stamp/accept")[0], 422
            )

    def test_rechecked_queue(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        p = packet("ParameterSet", "fresh", 1)
        self.assertEqual(
            service.dispatch(
                db, "POST", "/v1/transfers", {}, p, prepare=lambda item: None
            )[0],
            201,
        )
        self.assertEqual(
            workflow.deliver(
                db,
                lambda *args: (201, dict(operationId="fresh")),
                verify=lambda item: item == p,
            ),
            "sent",
        )

    def test_diagnostics(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        p = packet("ParameterSet", "unknown", 1)
        p.update(schemaVersion=999, token="test_private_marker")
        for i in range(102):
            self.assertEqual(
                service.dispatch(db, "POST", "/v1/transfers", {}, p)[0], 422
            )
        rows = db.execute("SELECT request FROM cmd_unknown").fetchall()
        self.assertEqual(len(rows), 100)
        self.assertNotIn("test_private_marker", str(rows))

    def test_ids(self):
        cells = [dict(name=n, unit="", expr="1", objectId="same") for n in ["N", "M"]]
        with self.assertRaises(ValueError):
            app.calculate(cells)
        runs = []
        for i, x in enumerate([0, 120, None, 0, 150]):
            cells = [
                dict(
                    name="L" if i else "oldName",
                    unit="мм",
                    expr=f"{x or 9} мм",
                    objectId="replacement" if x is None else "stable",
                )
            ]
            if x == 0:
                cells[0]["expr"] = "0 мм"
            runs.append(
                dict(
                    cells=cells,
                    results=engine.calculate(cells),
                    runId=str(i),
                    tolerance=1e-6,
                )
            )
        p: dict = dict(
            source=dict(artifactId="sheet", rev=5),
            kind="ResultSeries",
            payload=dict(index=0, runId="4"),
        )
        exchange.prepare(dict(cells=cells, runs=runs), p, lambda r: True)
        self.assertEqual(p["payload"]["series"], [0, 120, None, 0, 150])
        self.assertIsNone(p["payload"]["error"])

    def test_impact(self):
        from tools.impact import review

        state = storage.checked_archive(Path("qa/legacy-bad.zip").read_bytes())
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        rid = state["runs"][0]["runId"]
        p = packet("ParameterSet", "affected", 1)
        p["payload"]["runId"] = rid
        self.assertEqual(service.dispatch(db, "POST", "/v1/transfers", {}, p)[0], 201)
        report = review(state, db)
        self.assertEqual(report["invalidRuns"], [rid])
        self.assertEqual(report["reviewRecipients"][0]["eventId"], "affected")

    def test_poll(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        code, _ = service.dispatch(
            db,
            "POST",
            "/v1/artifacts/d/revisions",
            {"If-Match": "0", "Idempotency-Key": "id"},
            dict(cells=[]),
        )
        self.assertEqual(code, 201)
        paths = []

        def send(actor, path, headers, body):
            paths.append(path)
            if len(paths) == 1:
                return 202, dict(operationId="id")
            self.assertIsNone(body)
            return 200, dict(operationId="id", rev=1)

        self.assertEqual(workflow.deliver(db, send, 0), "waiting")
        self.assertEqual(workflow.deliver(db, send, 3), "sent")
        self.assertEqual(paths, ["/v1/artifacts/d/revisions", "/v1/operations/id"])

    def test_errors(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        p = packet("ParameterSet", "limit", 1)
        cases: list[tuple[int, dict, dict]] = [
            (403, dict(roles=[]), p),
            (409, dict(available=False), p),
            (422, {}, dict(p, schemaVersion=45)),
            (429, {}, dict(p, extra="a" * 8000000)),
        ]
        for code, kwargs, body in cases:
            status, problem = service.dispatch(
                db, "POST", "/v1/transfers", {}, body, **kwargs
            )
            self.assertEqual(status, code)
            self.assertTrue(all(problem[k] for k in ("code", "traceId", "action")))
        status, problem = service.dispatch(
            db,
            "POST",
            "/v1/artifacts/d/revisions",
            {"If-Match": "2", "Idempotency-Key": "id"},
            dict(cells=[]),
        )
        self.assertEqual(status, 412)
        self.assertTrue(all(problem[k] for k in ("code", "traceId", "action")))
