"""E05 control receiver v1. Only the demo fixture, no machine commands."""

import json
import unittest
from copy import deepcopy
from pathlib import Path


def inspect_contour(packet, current, confirmation):
    """Current X33 and confirmation are independent evidence from OpenSolid."""
    if not current or not confirmation:
        return False
    source = current["source"]
    view = current["payload"]["views"][0]
    loops = confirmation["loops"]
    expected = dict(
        app="OpenSolid", artifactId=confirmation["artifactId"], rev=confirmation["rev"]
    )
    return (
        source == expected == packet["source"]
        and packet["projectId"] == current["projectId"] == "local"
        and packet["kind"] == "FaceLoops"
        and packet["routeId"] == "X32"
        and packet["schemaVersion"] == "1.0"
        and packet["testStub"] is True
        and packet["target"] == "OpenLaser"
        and packet["status"] == "proposed"
        and packet["isStale"] is False
        and loops["faceRef"]["canonical"] == confirmation["confirmedFaceRef"]
        and loops["isPlanar"] is True
        and loops["units"] == view["unit"] == "mm"
        and loops["thicknessMm"] == 10
        and loops["outerLoop"] == view["outerLoop"]
        and loops["innerLoops"] == view["innerLoops"]
        and loops["loopCount"] == 1 + len(loops["innerLoops"]) == 3
        and packet["payload"]["contourHash"]
        == confirmation["geometryHash"]
        == view["geometryHash"]
        and all(packet["payload"].get(k) == v for k, v in loops.items())
    )


class TestE05(unittest.TestCase):
    def setUp(self):
        data = json.loads(Path("qa/E05.json").read_bytes())
        self.packet = data["issued"]
        self.current, self.changed = data["views"]
        self.confirmation = data["confirmed"]
        self.assertEqual(data["blocked"], "CONTOUR_UNCONFIRMED")
        self.assertEqual(data["parameter"]["payload"]["proposedValueMm"], 120)
        self.assertEqual(data["metrics"]["payload"]["volumeMm3"], 58000)

    def test_revalidate_after_revision(self):
        self.assertTrue(inspect_contour(self.packet, self.current, self.confirmation))
        for view, proof in [
            (self.changed, self.confirmation),
            (self.changed, None),
            (None, self.confirmation),
        ]:
            self.assertFalse(inspect_contour(self.packet, view, proof))
        # Relabelling a cached packet cannot restore confirmation.
        self.packet["source"] = self.changed["source"]
        self.assertFalse(inspect_contour(self.packet, self.changed, self.confirmation))

    def test_modified_proposal(self):
        for key, value in dict(
            units="cm",
            outerLoop=[],
            innerLoops=[],
            thicknessMm=0,
            contourHash="",
            isPlanar=False,
            faceRef={},
        ).items():
            packet = deepcopy(self.packet)
            packet["payload"][key] = value
            self.assertFalse(
                inspect_contour(packet, self.current, self.confirmation), key
            )
        for key, value in dict(
            projectId="other", isStale=True, status="rejected", testStub=False
        ).items():
            self.assertFalse(
                inspect_contour(
                    dict(self.packet, **{key: value}), self.current, self.confirmation
                ),
                key,
            )

    def test_drawings(self):
        for i, view in enumerate([self.current, self.changed]):
            base = Path("qa") / f"E05-r{i + 2}"
            doc = json.loads(base.with_suffix(".ocad").read_bytes())
            self.assertEqual(doc["props"]["transfer"], view["transferId"])
            self.assertEqual(doc["props"]["status"], ["CURRENT", "DELETED"][i])
            self.assertEqual(
                "УСТАРЕЛ" in base.with_suffix(".dxf").read_text(encoding="utf8"),
                bool(i),
            )
