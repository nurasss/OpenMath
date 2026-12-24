"""Opt-in outbox delivery to a single configured authority over mutual TLS."""

import http.client
import json
import logging
import sqlite3
import ssl
import threading
import time
from contextlib import closing

import service
import workflow


def transport(config):
    settings = json.loads(config.read_text(encoding="utf-8"))
    ctx = ssl.create_default_context(cafile=settings["ca"])
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.load_cert_chain(settings["cert"], settings["key"])
    host, port = settings["host"], settings["port"]

    def post(actor, path, headers, body):
        if actor != "owner" or not path.startswith("/v1/"):
            return 403, {}
        with closing(
            http.client.HTTPSConnection(host, port, context=ctx, timeout=12)
        ) as conn:
            conn.request(
                "POST",
                path,
                json.dumps(body),
                {**headers, "Content-Type": "application/json"},
            )
            response = conn.getresponse()
            try:
                result = json.loads(response.read(8_000_001))
                if not isinstance(result, dict):
                    raise ValueError()
            except ValueError as err:
                raise OSError("Invalid command response") from err
            return response.status, result

    return post


def schedule(root, config):
    send = transport(config)

    def loop():
        with closing(sqlite3.connect(root / "api.sqlite")) as db:
            db.executescript(service.SCHEMA + workflow.SCHEMA)
            while True:
                try:
                    if workflow.deliver(db, send) == "sent":
                        continue
                except (OSError, http.client.HTTPException, sqlite3.Error) as err:
                    logging.warning("SYNC-12 %s", type(err).__name__)
                time.sleep(2)

    threading.Thread(target=loop, daemon=True, name="outbox").start()
