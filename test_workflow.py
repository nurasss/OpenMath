import sqlite3
import unittest

from service import dispatch
from workflow import deliver


class Workflow(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)

    def call(self, suffix, data=None, h=None, **kw):
        return dispatch(
            self.db,
            "GET" if data is None else "POST",
            "/v1/artifacts/sheet/" + suffix,
            h or {},
            data,
            **kw,
        )

    def save(self, value, base=0):
        return self.call(
            "revisions",
            dict(
                cells=[
                    dict(name="S", expr="L*2", unit=""),
                    dict(name="L", expr=value, unit=""),
                ]
            ),
            {"If-Match": str(base), "Idempotency-Key": value},
        )

    def test_states(self):
        self.assertEqual(self.call("latest")[1]["rev"], 0)
        self.assertEqual(self.save("3")[0], 201)
        self.assertEqual(self.call("1", roles=["reader"])[0], 403)
        for action in ["submit", "approve", "publish"]:
            self.assertEqual(self.call("1/" + action, dict(operationId=action))[0], 200)
        self.assertEqual(self.call("latest", roles=["reader"])[1]["rev"], 1)
        impact = self.save("4", 1)[1]["impact"]
        self.assertEqual([i["after"] for i in impact], [4, 8])
        self.assertTrue(self.call("1")[1]["stale"])
        self.assertEqual(
            self.call("1/withdraw", dict(operationId="w", reason="fix"))[0], 200
        )
        self.assertEqual(self.call("1", roles=["reader"])[0], 403)
        conflict = self.save("5", 1)[1]["conflict"]
        self.assertEqual(
            [conflict[x]["cells"][1]["expr"] for x in ("base", "local", "server")],
            ["3", "5", "4"],
        )

    def test_delivery(self):
        self.save("3")
        self.save("4", 1)
        peer = sqlite3.connect(":memory:")
        self.addCleanup(peer.close)

        def send(actor, path, headers, b):
            return dispatch(peer, "POST", path, headers, b, actor=actor)

        def lost(*args):
            send(*args)
            raise TimeoutError

        self.assertEqual(deliver(self.db, lost, 1), "retry")
        self.assertIsNone(deliver(self.db, send, 2))
        self.assertEqual(deliver(self.db, send, 3), "sent")
        self.assertEqual(deliver(self.db, lambda *a: (403, {}), 4), "denied")
        self.assertIsNone(deliver(self.db, send, 600))
        self.assertEqual(peer.execute("SELECT count(*) FROM cmd_revs").fetchone()[0], 1)
