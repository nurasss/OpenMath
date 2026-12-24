import csv
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from engine import ENGINE_VERSION, calculate
from formats import parse_csv, validate_run
from storage import Store


def snapshot(count):
    cells = [dict(name=f"L{i}", expr="12 см", unit="мм") for i in range(count)]
    return dict(
        runId="fixture",
        cells=cells,
        results=calculate(cells),
        date="2026-12-24T00:00:00Z",
        status="ok",
        expressionRev=1,
        precision=6,
        seed=0,
        engineVersion=ENGINE_VERSION,
        tolerance=1e-6,
    )


class Formats(unittest.TestCase):
    def test_run_and_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp))
            for count in (1, 1000):
                run = snapshot(count)
                copy = json.loads(json.dumps(run))
                validate_run(copy)
                self.assertEqual(copy["results"], calculate(copy["cells"]))
                self.assertEqual(copy["results"][-1]["value"], 120)
                state = dict(cells=run["cells"], precision=6, runs=[copy])
                store.save(state)
                archive = store.export()
                self.assertEqual(store.restore(archive), state)
                self.assertEqual(store.load(), state)
            patches: list[dict] = [
                dict(engineVersion="0.1"),
                dict(results=[]),
                dict(status="partial"),
            ]
            for patch in patches:
                with self.assertRaises(ValueError):
                    validate_run({**run, **patch})
            for mode in ("old", "partial", "corrupt"):
                buf = io.BytesIO()
                with (
                    zipfile.ZipFile(io.BytesIO(archive)) as src,
                    zipfile.ZipFile(buf, "w") as dest,
                ):
                    for path in src.namelist():
                        raw = src.read(path)
                        if mode == "old" and path == "project.json":
                            raw = raw.replace(
                                b'"schemaVersion":1', b'"schemaVersion":0'
                            )
                        if mode == "partial" and path.startswith("refs/"):
                            continue
                        if mode == "corrupt" and path.startswith("blobs/"):
                            raw = raw.replace(b"120.0", b"121.0")
                        dest.writestr(path, raw)
                with self.assertRaises(ValueError):
                    store.restore(buf.getvalue())
                self.assertEqual(store.load(), state)

    def test_csv(self):
        for raw in [
            b"x;y\n0;0",
            b"x;y\n" + b"0;2\n" * 100000,
            b'\xef\xbb\xbf"x;s";y\r\n0;0\r\n1;NA\r\n2;1,2\r\n3;',
        ]:
            data = parse_csv(raw, ";", "NA")
            out = io.StringIO()
            writer = csv.writer(out, delimiter=";")
            writer.writerow(data["labels"])
            writer.writerows(data["points"])
            self.assertEqual(parse_csv(out.getvalue().encode(), ";", "NA"), data)
        self.assertEqual(data["points"], [[0, 0], [1, None], [2, 1.2], [3, None]])
        for raw in (b"x;y\n0;inf", b"x;y;z\n0;1;2", b'x;y\n"2;3'):
            with self.assertRaises(ValueError):
                parse_csv(raw, ";", "NA")
