"""Revision history, dependency preview and outbox dispatcher."""

import hashlib
import json
import time
from graphlib import CycleError, TopologicalSorter

import isolated as engine
from service import encode, ident, label, require

SCHEMA = """
CREATE TABLE IF NOT EXISTS held(k TEXT PRIMARY KEY, request TEXT, response TEXT);
CREATE TABLE IF NOT EXISTS resolution_log(original TEXT PRIMARY KEY,replacement TEXT,detail TEXT,action TEXT);
CREATE TABLE IF NOT EXISTS aligned(doc TEXT, rev INTEGER, PRIMARY KEY(doc,rev));
CREATE TABLE IF NOT EXISTS diverged(doc TEXT PRIMARY KEY, first_rev INTEGER);
CREATE TABLE IF NOT EXISTS decisions(doc TEXT, rev INT, actor TEXT, action TEXT, reason TEXT,
 state TEXT, at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS delivery(k TEXT PRIMARY KEY, status TEXT, attempts INT, due REAL, detail TEXT);
CREATE TABLE IF NOT EXISTS conflicts(trace TEXT PRIMARY KEY, actor TEXT, detail TEXT);
"""
TRANSITIONS = {
    "submit": ("editor", ("draft",), "review"),
    "approve": ("reviewer", ("review",), "approved"),
    "reject": ("reviewer", ("review",), "draft"),
    "publish": ("publisher", ("approved",), "published"),
    "withdraw": ("publisher", ("published",), "withdrawn"),
    "archive": ("publisher", ("published", "withdrawn"), "archived"),
}
LINKS = ("adopt", "pin", "defer", "detach", "restore", "map", "broken")


def role(action):
    if action in LINKS:
        return "editor"
    if action == "comment":
        return "commenter"
    require(action in TRANSITIONS)
    return TRANSITIONS[action][0]


def snapshot(q, doc, rev):
    if rev == 0:
        return {}
    row = q("SELECT body FROM cmd_revs WHERE doc=? AND rev=?", (doc, rev)).fetchone()
    require(row, 404, "NOT_FOUND")
    return json.loads(row[0])


def index(body):
    cells = body.get("cells", [])
    require(isinstance(cells, list) and len(cells) <= 1000)
    for c in cells:
        require(
            isinstance(c, dict)
            and all(isinstance(c[k], str) for k in ("name", "expr", "unit"))
        )
        require(
            len(c["name"]) <= 64 and len(c["expr"]) <= 8192 and len(c["unit"]) <= 32
        )
        ident(c.get("objectId", c["name"]))
    ids = {c["name"]: c.get("objectId", c["name"]) for c in cells}
    require(len(set(ids.values())) == len(ids) == len(cells))
    return {
        ids[c["name"]]: dict(
            cell=c,
            value=r["value"],
            error=r["error"],
            unit=r["unit"],
            deps=[ids[d] for d in r["deps"]],
        )
        for c, r in zip(cells, engine.calculate(cells))
    }


def impact(before, after):
    old, new = index(before), index(after)
    changed: set[str] = set()
    result = []
    graph = TopologicalSorter({k: v["deps"] for k, v in new.items()})
    try:
        graph.prepare()
    except CycleError:
        pass
    order = [key for key in old if key not in new]
    while graph.is_active():
        ready = graph.get_ready()
        order.extend(ready)
        graph.done(*ready)
    visited = set(order)
    order.extend(key for key in new if key not in visited)
    for key in order:
        a, b = old.get(key, {}), new.get(key, {})
        x, y = a.get("cell", {}), b.get("cell", {})
        fields = sorted(k for k in x.keys() | y.keys() if x.get(k) != y.get(k))
        deps = sorted(changed.intersection(b.get("deps", [])))
        if fields or deps or a != b:
            changed.add(key)
            result.append(
                dict(
                    objectId=key,
                    name=(y or x)["name"],
                    before=a.get("value"),
                    after=b.get("value"),
                    oldUnit=a.get("unit"),
                    unit=b.get("unit"),
                    error=b.get("error"),
                    reasonType="field"
                    if fields
                    else "dependency"
                    if deps
                    else "result",
                    reason=fields or deps or ["result"],
                )
            )
    return result


def history(q, doc, rev):
    fields = "actor,action,reason,state,at"
    rows = q(
        f"SELECT {fields} FROM decisions WHERE doc=? AND rev=? ORDER BY rowid",
        (doc, rev),
    )
    return [dict(zip(fields.split(","), r)) for r in rows]


def decide(q, doc, rev, action, b, actor):
    body = snapshot(q, doc, rev)
    log = history(q, doc, rev)
    state = log[-1]["state"] if log else "draft"
    reason = b.get("reason", "")
    require(isinstance(reason, str) and len(reason) <= 2000)
    if action in ("reject", "withdraw", "comment", "pin", "map", "detach"):
        label(reason)
    if action in TRANSITIONS:
        _, allowed, target = TRANSITIONS[action]
        require(state in allowed, 409, "INVALID_TRANSITION")
        if action in ("approve", "publish"):
            require(
                engine.releasable(engine.calculate(body.get("cells", []))),
                422,
                "INVALID_RUN",
            )
        state = target
    if action == "adopt":
        require(state == "draft", 409, "NOT_DRAFT")
    q(
        "INSERT INTO decisions(doc,rev,actor,action,reason,state) VALUES(?,?,?,?,?,?)",
        (doc, rev, actor, action, reason, state),
    )
    return dict(status=state, artifactId=doc, rev=rev, action=action)


# Bound the time a missing remote receipt can be polled without intervention.
MISSING_GRACE = 900


def stopped(q, key):
    """Read old held records as well as current receipts, after authorisation."""
    row = q(
        """SELECT h.response,r.replacement FROM held h LEFT JOIN resolution_log r
             ON h.k=r.original WHERE h.k=?""",
        (key,),
    ).fetchone()
    if not row:
        return None
    receipt = json.loads(row[0])
    info = dict(
        status="held",
        detail=receipt.get("deliveryDetail"),
        operationId=json.loads(key)[1],
    )
    if row[1]:
        info.update(status="replaced", replacement=json.loads(row[1])[1])
    return info


def keep(q, key, detail, replacement=None):
    saved = json.loads(
        q("SELECT response FROM cmd_outbox WHERE k=?", (key,)).fetchone()[0]
    )
    saved["deliveryDetail"] = json.loads(detail or "null")
    q(
        "INSERT INTO held SELECT k,request,? FROM cmd_outbox WHERE k=?",
        (encode(saved), key),
    )
    # Keep the original idempotent result for completed local commands.
    saved["status"] = "replaced" if replacement else "held"
    if replacement:
        saved["replacement"] = replacement
    q(
        "UPDATE cmd_ops SET status=200,response=? WHERE k=? AND status=202",
        (encode(saved), key),
    )


def read(q, path, ref, roles, actor):
    if path == "/v1/audit":
        require("auditor" in roles and "export" in roles, 403, "DENIED")
        rows = q("SELECT * FROM cmd_audit ORDER BY rowid DESC LIMIT 1000")
        return dict(
            items=[dict(zip([d[0] for d in rows.description], row)) for row in rows]
        )
    if path == "/v1/held":
        require("editor" in roles, 403, "DENIED")
        return dict(
            items=[
                dict(request=json.loads(raw), **stopped(q, k))
                for k, raw in q("SELECT k,request FROM held")
                if json.loads(k)[0] == actor
            ]
        )
    if path == "/v1/queue":
        require("editor" in roles, 403, "DENIED")
        rows = q("""SELECT o.k,d.status,d.attempts,d.due,d.detail FROM cmd_outbox o
                    LEFT JOIN delivery d USING(k) ORDER BY o.rowid""")
        return dict(
            items=[
                dict(
                    operationId=json.loads(k)[1],
                    status=s or "pending",
                    attempts=n or 0,
                    due=t,
                    detail=json.loads(detail or "null"),
                )
                for k, s, n, t, detail in rows
                if json.loads(k)[0] == actor
            ]
        )
    if path.startswith("/v1/conflicts/"):
        require("editor" in roles, 403, "DENIED")
        row = q(
            "SELECT detail FROM conflicts WHERE actor=? AND trace=?",
            (actor, path.split("/")[-1]),
        ).fetchone()
        require(row, 404, "NOT_FOUND")
        return json.loads(row[0])
    require(ref, 404, "NOT_FOUND")
    doc = ref[1]
    if ref[2] == "latest":
        if set(roles).intersection(("editor", "reviewer", "publisher")):
            rev = q("SELECT max(rev) FROM cmd_revs WHERE doc=?", (doc,)).fetchone()[0]
        else:
            require("reader" in roles, 403, "DENIED")
            rev = q(
                """SELECT max(rev) FROM decisions WHERE rowid IN
                    (SELECT max(rowid) FROM decisions WHERE doc=? GROUP BY rev)
                    AND state='published'""",
                (doc,),
            ).fetchone()[0]
        if not rev:
            return dict(rev=0)
    else:
        rev = int(ref[2])
    log = history(q, doc, rev)
    state = log[-1]["state"] if log else "draft"
    privileged = set(roles).intersection(("reviewer", "editor", "publisher"))
    require(privileged or ("reader" in roles and state == "published"), 403, "DENIED")
    body = snapshot(q, doc, rev)
    latest = q("SELECT max(rev) FROM cmd_revs WHERE doc=?", (doc,)).fetchone()[0]
    link = next((d["action"] for d in reversed(log) if d["action"] in LINKS), None)
    return dict(
        artifactId=doc,
        rev=rev,
        body=body,
        status=state,
        link=link,
        stale=latest > rev or link == "broken",
        history=log if privileged else [],
        impact=impact(snapshot(q, doc, rev - 1), body) if privileged else [],
    )


def next_command(db, now):
    # Only distinct artifact streams may bypass an unresolved receipt.
    blocked: set[str] = set()
    for row in db.execute("""SELECT o.k,o.request,c.fingerprint,d.attempts,d.status,d.due,d.detail
        FROM cmd_outbox o JOIN cmd_ops c USING(k) LEFT JOIN delivery d USING(k)
        ORDER BY o.rowid"""):
        key, request, fp, attempts, state, due, raw = row
        path, match, body = json.loads(request)
        doc = path.split("/")[3] if path.startswith("/v1/artifacts/") else None
        if blocked and not doc:
            return None
        if doc in blocked:
            continue
        detail = json.loads(raw or "null") or {}
        paused = state in (
            "denied",
            "conflict",
            "invalid",
            "review_required",
            "reconcile",
        ) or (due and due > now)
        if not paused:
            return key, request, fp, attempts, state, detail
        if doc and (state == "reconcile" or "missingSince" in detail):
            blocked.add(doc)
            continue
        return None
    return None


def deliver(db, transport, now=None, verify=None):
    now = time.time() if now is None else now
    row = next_command(db, now)
    if not row:
        return
    key, request, fp, attempts, state, previous = row
    actor, op = json.loads(key)
    path, match, body = json.loads(request)
    invalid = hashlib.sha256(request.encode()).hexdigest() != fp
    if path.endswith(("/approve", "/publish")):
        parts = path.split("/")
        original = snapshot(db.execute, parts[3], int(parts[4]))
        invalid = invalid or not engine.releasable(
            engine.calculate(original.get("cells", []))
        )
    if path == "/v1/transfers" or path.endswith("/accept"):
        if path.endswith("/accept"):
            event = db.execute(
                "SELECT packet FROM cmd_events WHERE id=?", (path.split("/")[-2],)
            ).fetchone()
            packet = json.loads(event[0]) if event else {}
        else:
            packet = body
            # prepare() expands the request after the idempotency fingerprint.
            receipt = db.execute(
                "SELECT response FROM cmd_ops WHERE k=?", (key,)
            ).fetchone()
            if receipt and json.loads(receipt[0]).get("packet") == body and fp:
                invalid = False
        if packet.get("source", {}).get("app") == "OpenMath" or not packet:
            try:
                invalid = invalid or not verify or not verify(packet)
            except (ValueError, KeyError, TypeError, IndexError):
                invalid = True
    if invalid:
        with db:
            db.execute(
                "INSERT OR REPLACE INTO delivery VALUES(?,?,?,?,?)",
                (key, "invalid", attempts or 0, 0, encode({"code": "SOURCE_RECHECK"})),
            )
        return "invalid"
    if (
        path.startswith("/v1/artifacts/")
        and not db.execute(
            "SELECT 1 FROM resolution_log WHERE replacement=?", (key,)
        ).fetchone()
    ):
        doc, rev = path.split("/")[3:5]
        fork = db.execute(
            "SELECT first_rev FROM diverged WHERE doc=?", (doc,)
        ).fetchone()
        if (
            fork
            and rev != "revisions"
            and int(rev) >= fork[0]
            and not db.execute(
                "SELECT 1 FROM aligned WHERE doc=? AND rev=?", (doc, int(rev))
            ).fetchone()
        ):
            with db:
                db.execute(
                    "INSERT OR REPLACE INTO delivery VALUES(?, 'review_required',0,0,?)",
                    (key, encode(dict(path=path, reason="REVIEW_CHANGED_REVISION"))),
                )
            return "review_required"
    headers = {"Idempotency-Key": op}
    if match is not None:
        headers["If-Match"] = match
    try:
        if state == "waiting":
            code, result = transport(actor, "/v1/operations/" + op, {}, None)
        else:
            code, result = transport(actor, path, headers, body)
    except OSError:
        code, result = 503, {}
    with db:
        db.execute("BEGIN IMMEDIATE")
        current = db.execute(
            """SELECT fingerprint,d.attempts,d.status FROM cmd_outbox JOIN cmd_ops USING(k)
            LEFT JOIN delivery d USING(k) WHERE k=?""",
            (key,),
        ).fetchone()
        if not current or tuple(current) != (fp, attempts, state):
            return
        if code in (200, 201) and result.get("operationId") == op:
            if db.execute(
                "SELECT 1 FROM resolution_log WHERE replacement=?", (key,)
            ).fetchone():
                db.execute(
                    "UPDATE cmd_ops SET status=?,response=? WHERE k=?",
                    (code, encode(result), key),
                )
            elif (
                path.endswith("/revisions")
                and result.get("rev") == int(str(match).strip('"')) + 1
            ):
                db.execute(
                    "INSERT OR IGNORE INTO aligned VALUES(?,?)",
                    (path.split("/")[3], result["rev"]),
                )
            db.execute("DELETE FROM cmd_outbox WHERE k=?", (key,))
            db.execute("DELETE FROM delivery WHERE k=?", (key,))
            return "sent"
        polling = state == "waiting" or (
            code == 202 and result.get("operationId") == op
        )
        count = (attempts or 0) + 1
        state = {403: "denied", 409: "conflict", 412: "conflict", 422: "invalid"}.get(
            code, "waiting" if polling else "retry"
        )
        due = now + min(300, 2 ** min(count, 9))
        detail = result.get("conflict") if state == "conflict" else None
        if detail and path.endswith("/revisions"):
            doc = path.split("/")[3]
            base = int(str(match).strip('"'))
            detail = dict(
                detail,
                base=snapshot(db.execute, doc, base)
                if base
                and db.execute(
                    "SELECT 1 FROM cmd_revs WHERE doc=? AND rev=?", (doc, base)
                ).fetchone()
                else {},
            )
        if polling or state in ("denied", "invalid", "conflict"):
            detail = dict(detail or {})
            detail.update(
                httpStatus=code,
                code=str(result.get("code") or f"HTTP_{code}")[:96],
                traceId=str(result.get("traceId") or "")[:160],
                requestedAt=now,
                pollOnly=polling,
            )
            if polling and code == 404:
                detail.update(
                    missingSince=previous.get("missingSince", now),
                    action="poll_operation",
                )
                if now - detail["missingSince"] >= MISSING_GRACE:
                    state = "reconcile"
                    detail.update(action="recheck_operation")
                    due = 0
            elif polling and code >= 500 and "missingSince" in previous:
                detail.update(missingSince=previous["missingSince"])
        db.execute(
            "INSERT OR REPLACE INTO delivery VALUES(?,?,?,?,?)",
            (key, state, count, due, encode(detail)),
        )
        return state


def resolve(db, op, body, actor="owner"):
    """Only called from the local owner's loopback endpoint, never replicated."""
    import hashlib
    import re
    import uuid

    from service import SCHEMA as COMMANDS
    from service import Problem

    db.executescript(COMMANDS + SCHEMA)
    trace = uuid.uuid4().hex
    with db:
        db.execute("BEGIN IMMEDIATE")
        try:
            key = encode([actor, ident(op)])
            row = db.execute(
                """SELECT o.rowid,request,d.status,d.detail FROM cmd_outbox o
                              JOIN delivery d USING(k) WHERE k=?""",
                (key,),
            ).fetchone()
            require(row, 409, "ALREADY_RESOLVED")
            order, raw, state, detail = row
            action = body["action"]
            path, match, original = json.loads(raw)
            ref = re.fullmatch(r"/v1/artifacts/([\w.:-]+)/revisions", path)
            result = dict(traceId=trace, operationId=op)
            if action == "recheck":
                require(state == "reconcile", 409, "INVALID_STATE")
                info = json.loads(detail)
                info.pop("missingSince", None)
                info.update(action="poll_operation")
                db.execute(
                    "UPDATE delivery SET status='waiting',due=0,detail=? WHERE k=?",
                    (encode(info), key),
                )
                result.update(status="waiting")
            elif action == "retry":
                require(state in ("denied", "retry", "invalid"), 409, "NOT_RETRYABLE")
                retry = (
                    "waiting"
                    if (json.loads(detail or "null") or {}).get("pollOnly")
                    else "retry"
                )
                db.execute("UPDATE delivery SET status=?,due=0 WHERE k=?", (retry, key))
            elif action == "hold":
                require(
                    state in ("review_required", "conflict", "invalid"),
                    409,
                    "INVALID_STATE",
                )
                keep(db.execute, key, detail)
                result.update(status="held")
                db.execute("DELETE FROM cmd_outbox WHERE k=?", (key,))
                db.execute("DELETE FROM delivery WHERE k=?", (key,))
            else:
                require(
                    state == "conflict" and ref and action in ("copy", "merge"),
                    409,
                    "INVALID_STATE",
                )
                conflict = json.loads(detail)
                require(
                    conflict and conflict["serverRev"] == body["serverRev"],
                    412,
                    "BASE_CHANGED",
                )
                if ref is None:
                    raise ValueError()
                doc = ref[1]
                local_rev = int(str(match).strip('"')) + 1
                if action == "copy":
                    dest = uuid.uuid4().hex
                    base = 0
                    data = dict(
                        original, derivedFrom=dict(artifactId=doc, rev=local_rev)
                    )
                else:
                    dest, base = doc, conflict["serverRev"]
                    data = dict(original, cells=body["cells"])
                    require(
                        data["cells"]
                        and not any(c["error"] for c in index(data).values())
                    )
                # Store a new request; the previous key and its original response stay immutable.
                replacement = uuid.uuid4().hex
                k = encode([actor, replacement])
                request = encode(
                    ["/v1/artifacts/" + dest + "/revisions", str(base), data]
                )
                require(len(request) <= 8000000, 429, "LIMIT")
                saved = encode(
                    dict(operationId=replacement, artifactId=dest, rev=base + 1)
                )
                db.execute(
                    "INSERT INTO cmd_ops VALUES(?,?,?,?)",
                    (k, hashlib.sha256(request.encode()).hexdigest(), 202, saved),
                )
                keep(db.execute, key, detail, replacement)
                db.execute("DELETE FROM delivery WHERE k=?", (key,))
                db.execute(
                    "UPDATE cmd_outbox SET k=?,request=?,response=? WHERE k=? AND rowid=?",
                    (k, request, saved, key, order),
                )
                # Decisions created against the old history require independent review.
                db.execute(
                    "INSERT OR REPLACE INTO diverged VALUES(?,?)", (doc, local_rev)
                )
                db.execute(
                    "INSERT INTO resolution_log VALUES(?,?,?,?)",
                    (key, k, detail, action),
                )
                result.update(replacement=replacement, artifactId=dest, rev=base + 1)
            status, outcome = 200, action
        except (TypeError, ValueError, KeyError, Problem) as exc:
            db.rollback()
            status, outcome = (
                exc.args if isinstance(exc, Problem) else (422, "INVALID_RESOLUTION")
            )
            result = dict(
                code=outcome, status=status, traceId=trace, action="refresh_queue"
            )
        db.execute(
            "INSERT INTO cmd_audit(actor,action,trace,outcome) VALUES(?,?,?,?)",
            (actor, "queue/" + op[:160], trace, outcome),
        )
        return status, result
