import hashlib
import json
import shutil
import sqlite3
import ssl
import subprocess
import tempfile
import threading
import unittest
from contextlib import closing
from http.client import HTTPSConnection
from pathlib import Path

import service
import sync
import team
import workflow


@unittest.skipUnless(
    shutil.which("openssl"), "OpenSSL CLI required for test credentials"
)
class TLS(unittest.TestCase):
    def test_authority(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def openssl(*args):
                subprocess.run(
                    ["openssl", *args], cwd=tmp, check=True, capture_output=True
                )

            openssl(
                "req",
                "-new",
                "-x509",
                "-nodes",
                "-newkey",
                "ec",
                "-pkeyopt",
                "ec_paramgen_curve:prime256v1",
                "-keyout",
                "ca.key",
                "-addext",
                "basicConstraints=critical,CA:TRUE",
                "-addext",
                "keyUsage=critical,keyCertSign,cRLSign",
                "-addext",
                "subjectKeyIdentifier=hash",
                "-out",
                "ca.pem",
                "-days",
                "1",
                "-subj",
                "/CN=TestCA",
            )
            for name in ("localhost", "user"):
                openssl(
                    "req",
                    "-new",
                    "-nodes",
                    "-newkey",
                    "ec",
                    "-pkeyopt",
                    "ec_paramgen_curve:prime256v1",
                    "-subj",
                    "/CN=" + name,
                    "-out",
                    name + ".csr",
                    "-keyout",
                    name + ".key",
                )
                (root / "extensions").write_text(
                    "authorityKeyIdentifier=keyid:always\nsubjectAltName=DNS:" + name
                )
                openssl(
                    "x509",
                    "-req",
                    "-in",
                    name + ".csr",
                    "-CA",
                    "ca.pem",
                    "-CAkey",
                    "ca.key",
                    "-CAcreateserial",
                    "-out",
                    name + ".pem",
                    "-days",
                    "1",
                    "-extfile",
                    "extensions",
                )
            der = ssl.PEM_cert_to_DER_cert((root / "user.pem").read_text())
            fingerprint = hashlib.sha256(der).hexdigest()
            members = root / "members.json"
            ctx = team.context(
                root / "ca.pem", root / "localhost.pem", root / "localhost.key"
            )
            with team.TeamServer(("127.0.0.1", 0), root, members, ctx) as server:
                worker = threading.Thread(target=server.serve_forever, daemon=True)
                worker.start()
                client = ssl.create_default_context(cafile=str(root / "ca.pem"))
                client.load_cert_chain(root / "user.pem", root / "user.key")

                def post(
                    org, role, path="/v1/artifacts/sheet/revisions", key="one", **body
                ):
                    member = dict(org=org, project="local", actor="user", roles=[role])
                    members.write_text(json.dumps({fingerprint: member}))
                    with closing_connection(
                        "localhost", server.server_port, context=client
                    ) as conn:
                        conn.request(
                            "POST",
                            path,
                            json.dumps(body),
                            {
                                "Idempotency-Key": key,
                                "If-Match": "0",
                                "Content-Type": "application/json",
                            },
                        )
                        response = conn.getresponse()
                        return response.status, json.loads(response.read())

                try:
                    self.assertEqual(post("a", "editor", cells=[])[0], 201)
                    self.assertEqual(post("a", "reader", cells=[])[0], 403)
                    self.assertEqual(post("a", "editor", author="admin")[0], 403)
                    self.assertEqual(post("b", "editor", cells=[], precision=3)[0], 201)
                    self.assertEqual(post("a", "editor", projectId="other")[0], 403)
                    for doc, cells, valid in [
                        ("empty", [], False),
                        (
                            "bad",
                            [
                                dict(
                                    name="R",
                                    expr="solve([[1,2,3],[4,5,6],[7,8,9]],[6,15,25])",
                                    unit="",
                                )
                            ],
                            False,
                        ),
                        ("good", [dict(name="R", expr="2+3×4", unit="")], True),
                    ]:
                        path = "/v1/artifacts/" + doc + "/"
                        self.assertEqual(
                            post("a", "editor", path + "revisions", doc, cells=cells)[
                                0
                            ],
                            201,
                        )
                        for action, role, expected in [
                            ("submit", "editor", 200),
                            ("approve", "reviewer", 200 if valid else 422),
                            ("publish", "publisher", 200 if valid else 409),
                        ]:
                            op = doc + "-" + action
                            self.assertEqual(
                                post(
                                    "a", role, path + "1/" + action, op, operationId=op
                                )[0],
                                expected,
                            )
                    self.assertEqual(post("a", "editor", cells=[])[0], 201)
                    config = root / "client.json"
                    config.write_text(
                        json.dumps(
                            dict(
                                ca=str(root / "ca.pem"),
                                host="localhost",
                                cert=str(root / "user.pem"),
                                key=str(root / "user.key"),
                                port=server.server_port,
                            )
                        )
                    )
                    with closing(sqlite3.connect(":memory:")) as db:
                        code, result = service.dispatch(
                            db,
                            "POST",
                            "/v1/artifacts/remote/revisions",
                            {"If-Match": "0", "Idempotency-Key": "sync1"},
                            {"cells": []},
                        )
                        self.assertEqual(code, 201)
                        self.assertEqual(
                            workflow.deliver(db, sync.transport(config)), "sent"
                        )
                        self.assertFalse(
                            db.execute("SELECT * FROM cmd_outbox").fetchall()
                        )
                    code, remote = sync.transport(config)(
                        "owner", "/v1/artifacts/sheet/latest", {}, None
                    )
                    self.assertEqual(
                        (code, remote["rev"], remote["body"]["cells"]), (200, 1, [])
                    )
                    members.write_text("{}")
                    self.assertEqual(
                        sync.transport(config)(
                            "owner", "/v1/artifacts/sheet/latest", {}, None
                        )[0],
                        403,
                    )
                    with closing(sqlite3.connect(root / "a/local/api.sqlite")) as peer:
                        self.assertEqual(
                            peer.execute(
                                "SELECT rev FROM cmd_revs WHERE doc='remote'"
                            ).fetchone(),
                            (1,),
                        )
                finally:
                    server.shutdown()


class closing_connection(HTTPSConnection):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
