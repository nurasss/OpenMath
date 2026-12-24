"""Durable asynchronous delivery and operator recovery."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

import service
import test_release
import workflow


class Pending(unittest.TestCase):
    def setUp(self):
        fixture = test_release.Release()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.conflict()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "outbox.sqlite"
        self.db = sqlite3.connect(self.file)
        fixture.db.backup(self.db)
        self.addCleanup(lambda: self.db.close())
        self.op = self.merge("3", 1)
        self.calls = []
        self.assertEqual(self.step(202, 0), "waiting")

    def restart(self):
        self.db.close()
        self.db = sqlite3.connect(self.file)

    def merge(self, key, base):
        status, data = workflow.resolve(
            self.db,
            key,
            dict(
                action="merge",
                serverRev=base,
                cells=[dict(name="a", expr="14", unit="")],
            ),
        )
        self.assertEqual(status, 200, data)
        return data["replacement"]

    def step(self, code, now):
        def transport(actor, path, headers, body):
            self.calls.append((path, body is None))
            if code == 503:
                raise TimeoutError
            return code, dict(
                operationId=self.op,
                artifactId="q",
                rev=2,
                code={404: "NOT_FOUND", 422: "INVALID_PROFILE"}.get(code, "OTHER"),
                traceId="test-trace",
                conflict=dict(serverRev=2),
            )

        return workflow.deliver(self.db, transport, now)

    def read(self, op, role="editor"):
        return service.dispatch(
            self.db, "GET", "/v1/operations/" + op, {}, {}, roles=[role]
        )

    def test_hold(self):
        self.assertEqual(self.step(422, 10), "invalid")
        self.assertEqual(
            workflow.resolve(self.db, self.op, dict(action="hold"))[0], 200
        )
        self.restart()
        self.assertEqual(self.read(self.op, "reader")[0], 403)
        status, data = self.read(self.op)
        self.assertEqual(
            (status, data["status"], data["detail"]["code"]),
            (200, "held", "INVALID_PROFILE"),
        )
        self.assertEqual(self.read("3")[1]["replacement"], self.op)
        self.assertIsNone(self.step(200, 500))
        self.assertEqual(len(self.calls), 2)

    def test_hold_rollback(self):
        self.step(422, 10)
        self.db.execute(
            "CREATE TRIGGER simulate BEFORE DELETE ON cmd_outbox BEGIN SELECT RAISE(ABORT,'disk'); END"
        )
        with self.assertRaises(sqlite3.IntegrityError):
            workflow.resolve(self.db, self.op, dict(action="hold"))
        self.restart()
        self.assertEqual(
            self.db.execute("SELECT count(*) FROM cmd_outbox").fetchone()[0], 1
        )
        self.assertIsNone(
            workflow.stopped(self.db.execute, service.encode(["owner", self.op]))
        )

    def test_replace_again(self):
        self.assertEqual(self.step(412, 10), "conflict")
        new = self.merge(self.op, 2)
        self.restart()
        self.assertEqual(self.read(self.op)[1]["replacement"], new)
        self.assertEqual(self.read(self.op)[1]["detail"]["httpStatus"], 412)
        self.assertEqual(self.read(new)[0], 202)

    def test_reconcile(self):
        for doc, base in [("q", 1), ("independent", 0)]:
            status, _ = service.dispatch(
                self.db,
                "POST",
                f"/v1/artifacts/{doc}/revisions",
                {"If-Match": str(base), "Idempotency-Key": doc},
                dict(cells=[dict(name="C", expr="14", unit="")]),
            )
            self.assertEqual(status, 201)
        self.assertEqual(self.step(404, 10), "waiting")
        self.restart()
        self.assertEqual(self.step(404, 909), "waiting")
        self.assertEqual(self.step(404, 920), "reconcile")
        self.restart()
        data = self.read(self.op)[1]
        self.assertEqual(data["detail"]["missingSince"], 10)
        self.assertEqual(data["detail"]["requestedAt"], 920)
        self.assertEqual(data["detail"]["traceId"], "test-trace")
        self.assertEqual(data["status"], "reconcile")

        def other(actor, path, headers, body):
            self.assertEqual(path, "/v1/artifacts/independent/revisions")
            return 201, dict(operationId="independent", rev=1)

        self.assertEqual(workflow.deliver(self.db, other, 930), "sent")
        self.assertIsNone(workflow.deliver(self.db, other, 4000))
        for action in ("retry", "hold", "merge", "copy"):
            self.assertEqual(
                workflow.resolve(self.db, self.op, dict(action=action))[0], 409
            )
        self.assertEqual(
            workflow.resolve(self.db, self.op, dict(action="recheck"))[0], 200
        )
        self.assertEqual(self.step(200, 5000), "sent")
        self.assertEqual(self.calls[1:], [("/v1/operations/" + self.op, True)] * 4)

    def test_outage(self):
        self.assertEqual(
            [self.step(n, t) for n, t in [(503, 5), (202, 20), (200, 40)]],
            ["waiting", "waiting", "sent"],
        )
        self.assertEqual(self.read(self.op)[0], 200)
        self.assertEqual(self.calls[1:], [("/v1/operations/" + self.op, True)] * 3)

    def test_retry_after_denial(self):
        self.assertEqual(self.step(403, 5), "denied")
        self.assertEqual(
            workflow.resolve(self.db, self.op, dict(action="retry"))[0], 200
        )
        self.restart()
        self.assertEqual(self.step(200, 100), "sent")
        self.assertTrue(self.calls[-1][1])
