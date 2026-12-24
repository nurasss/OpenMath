"""PKG-02 control files and E05 with substitute recipients."""

import sqlite3
import unittest

from service import ROUTES, dispatch

DATA = {
    "ParameterSet": dict(
        objectId="length", value=0.12, unit="m", tolerance=1e-6, runId="r1"
    ),
    "DesignValues": dict(objectId="power", value=120, unit="W"),
    "BodyMetrics": dict(
        objectId="body",
        material="steel",
        area=dict(value=6000, unit="mm²"),
        volume=dict(value=60000, unit="mm³"),
    ),
    "ResultSeries": dict(method="product", error=0, series=[0, None, 6000], unit="mm²"),
    "CalcSheet": dict(
        formula="L*W", assumptions="rectangle", result=6000, unit="mm²", runId="r1"
    ),
}


def packet(kind, event, rev=2):
    app, target = ROUTES[kind]
    return dict(
        schemaVersion=1,
        operationId=event,
        eventId=event,
        projectId="local",
        source=dict(app=app, artifactId="source", rev=rev),
        target=target,
        kind=kind,
        occurredAt="2026-12-24T00:00:00Z",
        payload=DATA[kind],
    )


class Contracts(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)

    def post(self, body, path="/v1/transfers", headers=None, **options):
        return dispatch(self.db, "POST", path, headers or {}, body, **options)

    def test_routes(self):
        for kind in ROUTES:
            with self.subTest(kind):
                b = packet(kind, kind)
                first = self.post(b)
                self.assertEqual(first[0], 201)
                self.assertEqual(first, self.post(b))
                self.assertEqual(self.post(b, roles=[])[0], 403)
                other = packet(kind, kind + "2")
                self.assertEqual(self.post(dict(other, schemaVersion=3))[0], 422)
                self.assertEqual(self.post(other, available=False)[0], 409)
                self.assertEqual(self.post(packet(kind, kind + "3", 1))[0], 412)
                self.assertEqual(first, self.post(b))
        self.assertEqual(
            self.db.execute("SELECT count(*) FROM cmd_events").fetchone()[0], 5
        )

    def test_sync(self):
        path = "/v1/artifacts/a/revisions"
        h = {"If-Match": "0", "Idempotency-Key": "a"}
        first = self.post({}, path, h)
        self.assertEqual(first[1]["rev"], 1)
        self.assertEqual(first, self.post({}, path, h))
        self.assertEqual(self.post({"x": 1}, path, h)[1]["code"], "OP_MISMATCH")
        self.assertEqual(
            dispatch(self.db, "GET", "/v1/operations/a", {}, {})[1], first[1]
        )
        h["Idempotency-Key"] = "b"
        self.assertEqual(self.post({}, path, h)[0], 412)

    def test_e05_substitutes(self):
        for key in ["a", "b", "c"]:
            p = self.post(packet("ParameterSet", key))[1]
            self.assertEqual(p["newValue"], 120)
        refused = self.post(dict(operationId="reject"), "/v1/transfers/a/reject")[1]
        self.assertEqual(refused["value"], p["oldValue"])
        applied = self.post(dict(operationId="accept"), "/v1/transfers/b/accept")[1]
        self.assertEqual(
            self.post(dict(operationId="late"), "/v1/transfers/c/accept")[0], 412
        )
        solid = {"face1": (applied["value"], 50, 10)}
        projection = solid["face1"][:2]
        w, h = projection
        outline = [(0, 0), (w, 0), (w, h), (0, h), (0, 0)]
        self.assertEqual(outline[2], (120, 50))
        del solid["face1"]
        stale = "face1" not in solid
        toolpath = None if stale else outline
        self.assertTrue(stale)
        self.assertIsNone(toolpath)
