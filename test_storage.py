import io
import tempfile
import unittest
import zipfile
from unittest.mock import patch

from storage import Store


class TestProject(unittest.TestCase):
    def test_roundtrip(self):
        with (
            tempfile.TemporaryDirectory() as source,
            tempfile.TemporaryDirectory() as target,
        ):
            a, b = Store(source), Store(target)
            cells = [dict(name="Қ", expr="12 см", unit="мм")]
            run = dict(runId="1", cells=cells, results=[dict(value=120)])
            state = dict(cells=cells, runs=[run])
            a.save(state)
            data = a.export()
            self.assertEqual(state, b.restore(data))
            self.assertEqual(state, Store(target).load())
            b.save(dict(cells=[], runs=[]))
            for bad in ("../outside", "blobs", "project.json", "refs"):
                out = io.BytesIO()
                with (
                    zipfile.ZipFile(io.BytesIO(data)) as src,
                    zipfile.ZipFile(out, "w") as dest,
                ):
                    for name in src.namelist():
                        content = src.read(name)
                        if name.startswith(bad):
                            content = (
                                content.replace(
                                    b'"schemaVersion":1', b'"schemaVersion":0'
                                )
                                if bad == "project.json"
                                else b"{}"
                            )
                        dest.writestr(name, content)
                    if bad.startswith(".."):
                        dest.writestr(bad, b"")
                with self.assertRaises(ValueError):
                    b.restore(out.getvalue())
                self.assertEqual([], b.load()["runs"])
            with patch("storage.os.replace", side_effect=OSError("disk full")):
                with self.assertRaises(OSError):
                    a.save(dict(cells=[], runs=[]))
            self.assertEqual(state, a.load())
