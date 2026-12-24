"""Project-scoped delegations for identities provisioned by the operator."""

import json
import re
import uuid

from service import Problem, encode, require

ROLES = {
    "reader",
    "commenter",
    "editor",
    "reviewer",
    "publisher",
    "admin",
    "auditor",
    "export",
}
SCHEMA = """
CREATE TABLE IF NOT EXISTS policy_version (version INTEGER PRIMARY KEY, settings TEXT);
CREATE TABLE IF NOT EXISTS grants (actor TEXT PRIMARY KEY, roles TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS admin_results (actor TEXT, op TEXT, request TEXT, response TEXT,
 PRIMARY KEY(actor,op));
"""
DEFAULTS = dict(allowTransfers=True, maxCells=1000)


def policy(db, actor, initial):
    version, settings = db.execute(
        "SELECT version,settings FROM policy_version ORDER BY version DESC LIMIT 1"
    ).fetchone() or (0, encode(DEFAULTS))
    grant = db.execute("SELECT roles FROM grants WHERE actor=?", (actor,)).fetchone()
    roles = set(initial) if not grant else set(json.loads(grant[0]))
    return version, json.loads(settings), roles


def manage(db, method, actor, initial, members, body, headers):
    trace = uuid.uuid4().hex
    target = "settings"
    with db:
        db.execute("BEGIN IMMEDIATE")
        version, settings, roles = policy(db, actor, initial)
        new = version
        try:
            require("admin" in roles, 403, "DENIED")
            if method == "GET":
                result = dict(
                    version=version,
                    settings=settings,
                    members={
                        name: sorted(policy(db, name, base)[2])
                        for name, base in members.items()
                    },
                )
            else:
                op = headers.get("Idempotency-Key", "")
                require(re.fullmatch(r"[\w.:-]{1,160}", op))
                match = headers.get("If-Match")
                request = encode([match, body])
                existing = db.execute(
                    "SELECT request,response FROM admin_results WHERE actor=? AND op=?",
                    (actor, op),
                ).fetchone()
                if existing:
                    require(request == existing[0], 409, "OP_MISMATCH")
                    return 200, json.loads(existing[1])
                require(match == str(version), 412, "BASE_CHANGED")
                require(isinstance(body, dict))
                if set(body) == {"actor", "roles"}:
                    target = body["actor"]
                    require(
                        isinstance(target, str)
                        and target in members
                        and target != actor,
                        403,
                        "DENIED",
                    )
                    requested = body["roles"]
                    require(isinstance(requested, list) and set(requested) <= ROLES)
                    # Provisioning administrators remain under operator control.
                    require(
                        "admin" not in requested and "admin" not in members[target],
                        403,
                        "DENIED",
                    )
                    db.execute(
                        "INSERT OR REPLACE INTO grants VALUES(?,?)",
                        (target, encode(sorted(set(requested)))),
                    )
                else:
                    require(
                        set(body) == {"settings"} and isinstance(body["settings"], dict)
                    )
                    settings = body["settings"]
                    require(
                        set(settings) == set(DEFAULTS)
                        and type(settings["allowTransfers"]) is bool
                        and type(settings["maxCells"]) is int
                        and 1 <= settings["maxCells"] <= 1000
                    )
                new += 1
                db.execute(
                    "INSERT INTO policy_version VALUES(?,?)", (new, encode(settings))
                )
                result = dict(version=new, operationId=op, traceId=trace)
                db.execute(
                    "INSERT INTO admin_results VALUES(?,?,?,?)",
                    (actor, op, request, encode(result)),
                )
            status, outcome = 200, "ok"
        except (TypeError, ValueError, Problem) as exc:
            db.rollback()
            status, outcome = (
                exc.args if isinstance(exc, Problem) else (422, "INVALID_PROFILE")
            )
            target, new = "policy", version
            result = dict(
                status=status, code=outcome, traceId=trace, action="refresh_policy"
            )
        db.execute(
            "INSERT INTO cmd_audit(actor,action,trace,outcome,previous,current) VALUES(?,?,?,?,?,?)",
            (actor, method + " /v1/admin/" + target, trace, outcome, version, new),
        )
        return status, result
