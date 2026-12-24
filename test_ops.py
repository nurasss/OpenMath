import sqlite3
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path

import app
from ops import backup, restore
from storage import Store, decode


class Recovery(unittest.TestCase):
    def test_points(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "live"
            project = Store(root / "project")
            points = []
            for rev in (1, 2):
                state = app.initial()
                state["precision"] = rev
                project.save(state)
                with closing(sqlite3.connect(root / "api.sqlite")) as db:
                    db.execute("CREATE TABLE IF NOT EXISTS sample (rev int)")
                    db.execute("INSERT INTO sample VALUES (?)", (rev,))
                    db.commit()
                point = backup(root, base / "backups", threading.Lock())
                points.append(point)
            for rev, point in enumerate(points, 1):
                destination = base / str(rev)
                report = restore(point, destination)
                self.assertEqual(rev, report["revisions"])
                self.assertEqual(
                    rev, Store(destination / "project").load()["precision"]
                )
                with closing(sqlite3.connect(destination / "api.sqlite")) as db:
                    self.assertEqual(
                        rev, db.execute("SELECT max(rev) FROM sample").fetchone()[0]
                    )
                with self.assertRaises(ValueError):
                    restore(point, root)
            sha = decode(point.read_bytes())["files"]["api.sqlite"][0]
            (point.parent / sha).write_bytes(b"fault")
            with self.assertRaises(ValueError):
                restore(point, base / "broken")
            self.assertFalse((base / "broken").exists())
            self.assertEqual(2, project.load()["precision"])
