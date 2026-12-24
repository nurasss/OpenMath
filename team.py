"""TLS-only command service. A provisioned certificate maps to one project."""

import argparse
import hashlib
import json
import os
import re
import sqlite3
import ssl
import threading
import uuid
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import admin
import service
from admin import ROLES
from storage import decode


def verify_source(folder, packet):
    # Separate operator-controlled, project-local allowlist. No upload route.
    encoded = service.encode(packet).encode()
    source = folder / "confirmed" / (hashlib.sha256(encoded).hexdigest() + ".json")
    if (
        source.is_symlink()
        or not source.is_file()
        or source.stat().st_size != len(encoded)
        or source.read_bytes() != encoded
    ):
        raise service.Problem(422, "SOURCE_UNVERIFIED")


def identity(config, der):
    members = json.loads(Path(config).read_text(encoding="utf8"))
    member = members[hashlib.sha256(der).hexdigest()]
    for key in ("org", "project", "actor"):
        if not re.fullmatch("[a-z0-9][a-z0-9_-]{0,62}", member[key]):
            raise ValueError(key)
    if not isinstance(member["roles"], list) or not set(member["roles"]) <= ROLES:
        raise ValueError("roles")
    if set(member) != {"actor", "org", "project", "roles"}:
        raise ValueError("profile")
    return member


class Commands(BaseHTTPRequestHandler):
    server: "TeamServer"
    timeout = 15

    def log_request(self, code="-", size="-"):
        pass

    def reply(self, status, body):
        raw = json.dumps(body, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header(
            "Content-Type",
            "application/problem+json" if status >= 400 else "application/json",
        )
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(raw)

    def error(self, status, code, action):
        self.reply(
            status,
            dict(status=status, code=code, action=action, traceId=uuid.uuid4().hex),
        )

    def do_GET(self):
        try:
            principal = identity(
                self.server.members, self.connection.getpeercert(binary_form=True)
            )
        except (OSError, TypeError, ValueError, KeyError):
            return self.error(403, "DENIED", "request_access")
        if self.headers.get("Origin") or not self.path.startswith("/v1/"):
            return self.error(403, "DENIED", "use_command_client")
        body = {}
        if self.command == "POST":
            try:
                if (
                    self.headers.get_content_type() != "application/json"
                    or self.headers.get("Transfer-Encoding")
                ):
                    raise ValueError()
                length = int(self.headers["Content-Length"])
                if not 0 < length <= 8000000:
                    return self.error(429, "LIMIT", "reduce_request")
                body = decode(self.rfile.read(length))
            except (ValueError, TypeError, RecursionError):
                return self.error(422, "INVALID_PROFILE", "check_request")
        org = principal.pop("org")
        folder = self.server.root / org / principal["project"]
        try:
            folder.mkdir(exist_ok=True, parents=True, mode=0o700)
            with (
                self.server.guard(org, principal["project"]),
                closing(sqlite3.connect(folder / "api.sqlite")) as db,
            ):
                db.executescript(service.SCHEMA + admin.SCHEMA)
                actor = principal["actor"]
                if self.path == "/v1/admin":
                    records = json.loads(
                        Path(self.server.members).read_text(encoding="utf8")
                    )
                    members = {
                        m["actor"]: m["roles"]
                        for m in records.values()
                        if m["org"] == org and m["project"] == principal["project"]
                    }
                    status, result = admin.manage(
                        db,
                        self.command,
                        actor,
                        principal["roles"],
                        members,
                        body,
                        self.headers,
                    )
                else:
                    _, settings, roles = admin.policy(db, actor, principal["roles"])
                    principal["roles"] = roles
                    if not settings["allowTransfers"] and self.path.startswith(
                        "/v1/transfers"
                    ):
                        principal["roles"] = set()
                    if (
                        self.path.endswith("/revisions")
                        and isinstance(body, dict)
                        and isinstance(body.get("cells"), list)
                        and len(body["cells"]) > settings["maxCells"]
                    ):
                        return self.error(429, "LIMIT", "reduce_request")

                    def trusted(packet):
                        verify_source(folder, packet)

                    status, result = service.dispatch(
                        db,
                        self.command,
                        self.path,
                        dict(self.headers.items()),
                        body,
                        prepare=trusted,
                        **principal,
                    )
        except (OSError, sqlite3.Error):
            return self.error(503, "STORAGE", "retry_same_operation")
        self.reply(status, result)

    do_POST = do_GET


class TeamServer(ThreadingHTTPServer):
    request_queue_size = 64

    def __init__(self, address, root, members, context):
        self.root, self.members, self.context = Path(root), members, context
        self.locks = [threading.Lock() for _ in range(64)]
        self.slots = threading.BoundedSemaphore(32)
        super().__init__(address, Commands)

    def guard(self, org, project):
        return self.locks[hash((org, project)) % len(self.locks)]

    def process_request(self, request, client_address):
        if not self.slots.acquire(False):
            self.shutdown_request(request)
            return
        super().process_request(request, client_address)

    def process_request_thread(self, request, client_address):
        try:
            request.settimeout(10)
            with self.context.wrap_socket(request, server_side=True) as secure:
                self.finish_request(secure, client_address)
        except OSError:
            pass
        finally:
            request.close()
            self.slots.release()


def context(ca, cert, key):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.load_verify_locations(cafile=str(ca))
    ctx.load_cert_chain(cert, key)
    return ctx


if __name__ == "__main__":
    if hasattr(os, "umask"):
        os.umask(0o077)
    parser = argparse.ArgumentParser()
    for name in ("ca", "cert", "key", "members", "data"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--backup-dir", type=Path)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9443)
    args = parser.parse_args()
    with TeamServer(
        (args.host, args.port),
        args.data,
        args.members,
        context(args.ca, args.cert, args.key),
    ) as server:
        if args.backup_dir:
            import ops

            ops.schedule_team(args.data, args.backup_dir, server.guard)
        server.serve_forever()
