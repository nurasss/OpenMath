"""Generate review materials in a temporary project."""

import json
import platform
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import app
import exchange
from test_service import ROUTES, packet


def main():
    folder = Path("evidence/generated")
    folder.mkdir(exist_ok=True, parents=True)
    state = app.initial()
    for i, length in enumerate(["12 см", "0,15 м"], 1):
        cells = [dict(c) for c in state["cells"]]
        cells[0]["expr"] = length
        state["cells"] = cells
        results = app.calculate(cells)
        assert results[2]["value"] == [6000, 7500][i - 1]
        run = dict(
            runId=f"r{i}",
            expressionRev=i,
            cells=cells,
            results=results,
            precision=6,
            date=f"2026-12-24T00:00:0{i}Z",
            seed=0,
            tolerance=1e-6,
            engineVersion=app.engine.ENGINE_VERSION,
            status="ok",
        )
        state["runs"].append(run)
        assert app.replay(run)
    with TemporaryDirectory() as tmp:
        store = app.Store(Path(tmp))
        store.save(state)
        data = store.export()
        store.restore(data, app.validate_import)
        (folder / "S02.zip").write_bytes(data)
    for kind in ROUTES:
        p = packet(kind, kind)
        if kind == "DesignValues":
            cells = [dict(name="P", expr="120 Вт", unit="W")]
            electric = dict(
                run, runId="power2", cells=cells, results=app.calculate(cells)
            )
            p["source"]["artifactId"] = "sheet"
            p["payload"] = dict(index=0, runId="power2")
            exchange.prepare(dict(cells=cells, runs=[run, electric]), p, app.replay)
        if kind == "BodyMetrics":
            p.update(
                schemaVersion="1.0",
                payload=dict(
                    surfaceAreaMm2=6000,
                    volumeMm3=60000,
                    materialCode="steel",
                    bodyVersion=2,
                    objectId="body",
                    pinnedSource=True,
                ),
            )
        if kind == "ParameterSet":
            p.update(schemaVersion="1.0")
            p["source"].update(artifactId="sheet")
            p["payload"].update(
                parameter="length", value=150, unit="mm", runId="r2", index=0
            )
        (folder / (kind + ".json")).write_text(
            json.dumps(p, indent=2, ensure_ascii=False), encoding="utf8"
        )
    cells = [
        dict(name=f"a{i}", expr=f"a{i - 1}+1" if i else "1", unit="")
        for i in range(1000)
    ]
    times = []
    for _ in range(33):
        start = perf_counter()
        results = app.calculate(cells)
        times.append((perf_counter() - start) * 1000)
        assert results[-1]["value"] == 1000
    (folder / "times.json").write_text(json.dumps(times))
    print(
        platform.platform(),
        platform.python_version(),
        "1000 cells p95 ms",
        sorted(times[3:])[28],
    )


if __name__ == "__main__":
    main()
