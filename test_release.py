import json
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path

import admin
import ops
import service
import workflow


class Release(unittest.TestCase):
    def setUp(self):
        self.db = self.connection()
        self.peer = self.connection()

    def connection(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.executescript(service.SCHEMA + admin.SCHEMA)
        return db

    def test_members(self):
        members = {"chief": ["admin"], "author": ["editor"]}

        def change(actor, op, content):
            return admin.manage(
                self.db,
                "POST",
                actor,
                members[actor],
                members,
                content,
                {"Idempotency-Key": op, "If-Match": "0"},
            )

        grant = dict(actor="author", roles=["reader"])
        self.assertEqual(change("author", "one", grant)[0], 403)
        self.assertEqual(
            change("chief", "one", dict(actor="outsider", roles=["reader"]))[0], 403
        )
        self.assertEqual(
            change("chief", "one", dict(actor="author", roles=["admin"]))[0], 403
        )
        first = change("chief", "one", grant)
        self.assertEqual(first[0], 200)
        self.assertEqual(change("chief", "one", grant), first)
        self.assertEqual(change("chief", "two", grant)[0], 412)
        self.assertEqual(admin.policy(self.db, "author", ["editor"])[2], {"reader"})
        self.assertEqual(admin.policy(self.peer, "author", ["editor"])[2], {"editor"})

    def test_server_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "org" / "lab"
            folder.mkdir(parents=True)
            db = sqlite3.connect(folder / "api.sqlite")
            db.executescript(service.SCHEMA + admin.SCHEMA)
            db.close()
            point = ops.backup(folder, root / "copies", threading.Lock())
            saved = ops.restore(point, root / "other")
            self.assertIn("grants", saved["tables"])

    def send(self, actor, path, headers, data):
        return service.dispatch(self.peer, "POST", path, headers, data, actor=actor)

    def conflict(self):
        for db, value in [(self.db, "3"), (self.peer, "4")]:
            result = service.dispatch(
                db,
                "POST",
                "/v1/artifacts/q/revisions",
                {"If-Match": "0", "Idempotency-Key": value},
                dict(cells=[dict(name="a", expr=value, unit="")]),
            )
            self.assertEqual(result[0], 201)
        self.assertEqual(workflow.deliver(self.db, self.send), "conflict")

    def test_merge(self):
        self.conflict()
        service.dispatch(
            self.db, "POST", "/v1/artifacts/q/1/submit", {}, dict(operationId="submit")
        )
        body = dict(
            action="merge", serverRev=1, cells=[dict(name="a", expr="3+4", unit="")]
        )
        self.assertEqual(
            workflow.resolve(self.db, "3", dict(body, serverRev=2))[0], 412
        )
        status, reply = workflow.resolve(self.db, "3", body)
        self.assertEqual(status, 200)
        location = "/v1/operations/" + reply["replacement"]
        code, pending = service.dispatch(self.db, "GET", location, {}, {})
        self.assertEqual((code, pending["action"]), (202, "poll_operation"))
        self.assertEqual(
            service.dispatch(self.db, "GET", location, {}, {}, roles=["reader"])[0], 403
        )
        self.assertEqual(workflow.resolve(self.db, "3", body)[0], 409)
        self.assertEqual(workflow.deliver(self.db, self.send), "sent")
        code, finished = service.dispatch(self.db, "GET", location, {}, {})
        self.assertEqual((code, finished["rev"]), (200, 2))
        self.assertEqual(
            workflow.snapshot(self.peer.execute, "q", 2), dict(cells=body["cells"])
        )
        self.assertEqual(workflow.deliver(self.db, self.send), "review_required")
        self.assertEqual(
            workflow.resolve(self.db, "submit", dict(action="hold"))[0], 200
        )
        self.assertFalse(workflow.history(self.peer.execute, "q", 1))

    def test_copy(self):
        self.conflict()
        result = workflow.resolve(self.db, "3", dict(action="copy", serverRev=1))[1]
        self.assertEqual(workflow.deliver(self.db, self.send), "sent")
        copy = workflow.snapshot(self.peer.execute, result["artifactId"], 1)
        self.assertEqual(copy["derivedFrom"], dict(artifactId="q", rev=1))
        self.assertEqual(
            workflow.snapshot(self.peer.execute, "q", 1)["cells"][0]["expr"], "4"
        )

    def test_solid(self):
        packet = json.loads(Path("qa/BodyMetrics.json").read_text())
        for version in ("1.0", "1.1"):
            b = dict(
                packet, schemaVersion=version, eventId=version, operationId=version
            )
            result = service.dispatch(self.db, "POST", "/v1/transfers", {}, b)
            self.assertEqual(result[1]["snapshot"]["area"]["value"], 6000)
        packet["payload"]["autoFeedbackLoop"] = True
        self.assertEqual(
            service.dispatch(self.db, "POST", "/v1/transfers", {}, packet)[0], 422
        )

    def test_links(self):
        import app
        import links

        b = json.loads(Path("qa/BodyMetrics.json").read_text())
        service.dispatch(self.db, "POST", "/v1/transfers", {}, b)
        state = app.initial()
        links.apply(state, self.db, dict(action="adopt", eventId=b["eventId"]))
        area = state["cells"][-2]
        target = area["objectId"]
        links.apply(
            state, self.db, dict(action="broken", localId=target, reason="offline")
        )
        self.assertEqual(area["expr"], "6000 mm²")
        b.update(operationId="next", eventId="next")
        b["source"]["rev"] = 3
        self.assertEqual(
            service.dispatch(self.db, "POST", "/v1/transfers", {}, b)[0], 422
        )
        b["payload"].update(objectId="other", surfaceAreaMm2=10, bodyVersion=3)
        service.dispatch(self.db, "POST", "/v1/transfers", {}, b)
        with self.assertRaises(ValueError):
            links.apply(
                state, self.db, dict(action="restore", localId=target, eventId="next")
            )
        links.apply(
            state,
            self.db,
            dict(action="map", localId=target, eventId="next", reason="confirm"),
        )
        self.assertEqual(area["expr"], "10 mm²")
        links.apply(
            state, self.db, dict(action="detach", localId=target, reason="independent")
        )
        self.assertNotIn("source", area)
        self.assertEqual(area["derivedFrom"]["objectId"], target)
        self.assertNotEqual(area["objectId"], target)

    def test_archive_worker(self):
        from storage import checked_archive

        packet = Path("qa/S02.zip").read_bytes()
        self.assertEqual(len(checked_archive(packet)["runs"]), 2)
        with self.assertRaises(ValueError):
            checked_archive(packet[:-10])

    def test_upgrade_existing_queue(self):
        db = self.db
        db.execute(
            "INSERT INTO cmd_revs VALUES('sheet',1,?)", (json.dumps(dict(cells=[])),)
        )
        db.execute(
            "INSERT INTO cmd_ops VALUES(?,?,?,?)",
            (service.encode(["owner", "legacy"]), None, 201, "{}"),
        )
        db.commit()
        status, problem = service.dispatch(
            db,
            "POST",
            "/v1/artifacts/sheet/revisions",
            {"Idempotency-Key": "legacy", "If-Match": "0"},
            dict(cells=[]),
        )
        self.assertEqual((status, problem["code"]), (409, "OP_UNVERIFIED"))
        self.assertEqual(workflow.snapshot(db.execute, "sheet", 1), dict(cells=[]))

    def test_revoke_access_to_result(self):
        body: dict = dict(cells=[])
        path = "/v1/artifacts/a/revisions"
        h = {"If-Match": "0", "Idempotency-Key": "once"}
        self.assertEqual(service.dispatch(self.db, "POST", path, h, body)[0], 201)
        self.assertEqual(
            service.dispatch(
                self.db, "GET", "/v1/operations/once", {}, {}, roles=["export"]
            )[0],
            403,
        )
        self.assertEqual(
            service.dispatch(
                self.db,
                "POST",
                "/v1/artifacts/a/1/comment",
                {},
                dict(operationId="comment", reason="test"),
                roles=["commenter"],
            )[0],
            403,
        )
