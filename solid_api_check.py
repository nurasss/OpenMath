"""Optional integration test. Run inside an isolated disposable OpenSolid backend environment."""

import json
import os
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path

import exchange
import links
import service


def test(client):
    def post(path, packet, expected=200, **kwargs):
        response = client.post("/v1/" + path, json=packet, **kwargs)
        assert response.status_code == expected, (
            path,
            response.status_code,
            response.text[:400],
        )
        return response.json()

    part = "part_plate_01"

    def read():
        response = client.get("/v1/artifacts/" + part)
        assert response.status_code == 200, response.text[:400]
        return response.json()

    post("projects/seed-demo", {"projectId": "local"}, 201)
    original = read()
    metrics = original["metrics"]
    assert metrics["volumeMm3"] == 48000
    packet = json.loads(Path("qa/ParameterSet.json").read_bytes())
    proposed = post("transfers", packet, 201)
    assert proposed["payload"]["proposedValueMm"] == 150
    tid = proposed["transferId"]
    assert post("transfers", packet)["transferId"] == tid
    refusal = post("transfers/" + tid + "/reject", {"reason": "S03"})
    assert refusal["status"] == "rejected"
    assert read()["geometryHash"] == original["geometryHash"]
    print("S03", tid, "150 mm rejected", metrics["volumeMm3"])
    # E05 uses the first stored run from the Fedora fixture.
    import engine
    import storage

    state = storage.checked_archive(Path("qa/S02.zip").read_bytes())
    state["cells"] = state["runs"][0]["cells"]
    packet.update(
        operationId="first", eventId="first", payload=dict(index=0, runId="r1")
    )
    packet["source"]["rev"] = 1
    exchange.prepare(
        state, packet, lambda r: engine.calculate(r["cells"]) == r["results"]
    )
    accepted = post("transfers", packet, 201)
    choice = post("transfers/" + accepted["transferId"] + "/accept", {})
    width = choice["resultRef"]["proposedValueMm"]
    assert width == 120
    snapshot = original["snapshot"]
    snapshot["features"][0]["parameters"]["profile"]["width"] = width
    post(
        "artifacts/" + part + "/revisions",
        dict(snapshot=snapshot),
        201,
        headers={"If-Match": str(original["rev"]), "Idempotency-Key": "e05-rebuild"},
    )
    post("parts/" + part + "/rebuild", dict(features=snapshot["features"]))
    updated = read()
    metrics = updated["metrics"]
    assert metrics["volumeMm3"] == 58000, metrics["volumeMm3"]
    loops = client.get("/v1/parts/" + part + "/face-loops").json()
    assert len(loops["innerLoops"]) == 2
    print(
        "X26",
        accepted["transferId"],
        part,
        updated["rev"],
        width,
        metrics["volumeMm3"],
        "3 loops",
    )
    back = json.loads(Path("qa/BodyMetrics.json").read_bytes())
    back["source"].update(artifactId=part, rev=updated["rev"])
    back["payload"] = dict(
        surfaceAreaMm2=metrics["surfaceAreaMm2"],
        volumeMm3=metrics["volumeMm3"],
        materialCode=updated["materialCode"],
        bodyVersion=updated["rev"],
        objectId=part,
    )
    release = post("transfers", back, 201)
    with closing(sqlite3.connect(":memory:")) as db:
        code, data = service.dispatch(db, "POST", "/v1/transfers", {}, release)
        assert code == 201, data
        links.apply(state, db, dict(action="adopt", eventId=release["eventId"]))
        result = engine.calculate(state["cells"])[-1]
        assert result["value"] == 58000 and result["unit"] == "mm³", result
        print(
            "X27",
            release["transferId"],
            part,
            updated["rev"],
            result["value"],
            result["unit"],
        )

    release_metrics = release
    confirmed = post("parts/" + part + "/confirm-contour", {})
    laser = dict(
        back,
        eventId="laser-rev2",
        operationId="laser-rev2",
        target="OpenLaser",
        kind="FaceLoops",
        payload=dict(confirmed["loops"], contourHash=confirmed["geometryHash"]),
    )
    issued = post("transfers", laser, 201)
    assert post("transfers", laser)["transferId"] == issued["transferId"]
    missing = next(
        edge
        for edge in metrics["edges"]
        if edge["topoRef"]["featureId"] == "f_cut_2"
        and edge["midpoint"] == [70, 25, 10]
    )

    def project(model, face, status):
        name = "projection-" + str(model["rev"])
        return dict(
            back,
            eventId=name,
            operationId=name,
            kind="PartViews",
            target="OpenCad",
            source=dict(back["source"], rev=model["rev"]),
            payload=dict(
                views=[
                    dict(
                        name="top",
                        unit="mm",
                        outerLoop=face["outerLoop"],
                        innerLoops=face["innerLoops"],
                        geometryHash=model["geometryHash"],
                    )
                ],
                scale=1,
                edgeRefs=[
                    dict(
                        missing["topoRef"],
                        status=status,
                        midpoint=missing["midpoint"],
                        lengthMm=missing["lengthMm"],
                    )
                ],
            ),
        )

    before = post("transfers", project(updated, confirmed["loops"], "CURRENT"), 201)
    snapshot["features"].pop()
    post(
        "artifacts/" + part + "/revisions",
        dict(snapshot=snapshot),
        201,
        headers={"If-Match": str(updated["rev"]), "Idempotency-Key": "e05-remove"},
    )
    changed = read()
    assert changed["isStale"] and not changed["confirmedContourHash"]
    after = client.get("/v1/parts/" + part + "/face-loops").json()
    assert len(after["innerLoops"]) == 1
    assert all(
        edge["topoRef"]["canonical"] != missing["topoRef"]["canonical"]
        and edge["midpoint"] != missing["midpoint"]
        for edge in changed["metrics"]["edges"]
    )
    view = project(changed, after, "DELETED")
    stale = post("transfers", view, 201)
    assert stale["payload"]["staleDimensionsCount"] == 1
    release = dict(
        view,
        eventId="blocked",
        operationId="blocked",
        target="OpenLaser",
        kind="FaceLoops",
        payload=dict(confirmed["loops"], contourHash=confirmed["geometryHash"]),
    )
    result = client.post("/v1/transfers", json=release)
    assert result.status_code == 409, result.text[:200]
    print(
        "E05 OpenSolid",
        stale["transferId"],
        changed["rev"],
        missing["topoRef"],
        result.json().get("code"),
    )

    assert result.json()["code"] == "CONTOUR_UNCONFIRMED"
    return dict(
        parameter=accepted,
        metrics=release_metrics,
        refusalId=tid,
        confirmed=confirmed,
        issued=issued,
        views=[before, stale],
        blocked=result.json()["code"],
        solid=app.version,
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(
            OPENSOLID_DATA_DIR=tmp,
            DATABASE_URL="sqlite:///" + tmp + "/test.db",
            OPENSOLID_AUTO_SEED="false",
        )
        sys.path.insert(0, str(Path(sys.argv[1]).resolve() / "backend"))
        from importlib import import_module

        TestClient = import_module("fastapi.testclient").TestClient
        app = import_module("app.main").app
        print("OpenSolid", app.version)
        with TestClient(app) as client:
            report = json.dumps(
                test(client), allow_nan=False, ensure_ascii=False, indent=2
            )
            if len(sys.argv) > 2:
                Path(sys.argv[2]).write_text(report, encoding="utf-8")
            else:
                print("E05JSON " + report)
