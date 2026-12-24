import unittest
from copy import deepcopy

import app
import engine
import exchange
from test_service import packet


class Outbound(unittest.TestCase):
    def setUp(self):
        self.state = app.initial()
        cells = self.state["cells"]
        cells.append(dict(name="P", expr="120 Вт", unit="W"))
        self.snapshot = dict(
            runId="r1",
            expressionRev=1,
            cells=deepcopy(cells),
            results=engine.calculate(cells),
            engineVersion=engine.ENGINE_VERSION,
            tolerance=1e-6,
            precision=6,
            seed=0,
            status="ok",
            date="2026-12-24T00:00:00Z",
        )
        self.state["runs"].append(self.snapshot)

    def outgoing(self, kind, index):
        b = packet(kind, "operation", 1)
        b["source"]["artifactId"] = "sheet"
        b["payload"] = dict(runId="r1", index=index)
        if kind == "CalcSheet":
            b["payload"]["assumptions"] = "rectangle"
        return b

    def test_exports(self):
        for kind, i in [
            ("ParameterSet", 0),
            ("DesignValues", 4),
            ("CalcSheet", 2),
            ("ResultSeries", 2),
        ]:
            b = self.outgoing(kind, i)
            exchange.prepare(self.state, b, app.replay)
            p = b["payload"]
            if kind == "DesignValues":
                self.assertEqual(p["values"][0]["dimension"], "power")
            elif kind == "CalcSheet":
                self.assertEqual(p["result"], 6000)
            elif kind == "ResultSeries":
                self.assertEqual(p["series"], [6000])
            else:
                self.assertEqual(p["value"], 120)

    def test_reject_changes(self):
        b = self.outgoing("ParameterSet", 0)
        b["payload"]["value"] = 900
        with self.assertRaises(ValueError):
            exchange.prepare(self.state, b, app.replay)
        self.state["cells"][0]["expr"] = "12 с"
        with self.assertRaises(ValueError):
            exchange.prepare(self.state, self.outgoing("ParameterSet", 0), app.replay)
        self.snapshot["results"][2]["inputs"]["L"]["value"] = 999
        self.assertFalse(app.replay(self.snapshot))
