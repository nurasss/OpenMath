"""Local control recipients and transactional commands for a single project DB."""

import datetime
import hashlib
import json
import math
import re
import uuid

ROUTES = {
    "ParameterSet": ("OpenMath", "OpenSolid"),
    "BodyMetrics": ("OpenSolid", "OpenMath"),
    "DesignValues": ("OpenMath", "OpenElectric"),
    "ResultSeries": ("OpenMath", "OpenBI"),
    "CalcSheet": ("OpenMath", "OpenPDF"),
}
SCHEMA = """
CREATE TABLE IF NOT EXISTS cmd_ops(k TEXT PRIMARY KEY, fingerprint TEXT, status INT, response TEXT);
CREATE TABLE IF NOT EXISTS cmd_revs(doc TEXT, rev INT, body TEXT, PRIMARY KEY(doc,rev));
CREATE TABLE IF NOT EXISTS cmd_events(id TEXT PRIMARY KEY, stream TEXT, rev INT, packet TEXT, result TEXT);
CREATE TABLE IF NOT EXISTS cmd_params(id TEXT PRIMARY KEY, value REAL, rev INT);
CREATE TABLE IF NOT EXISTS cmd_outbox(k TEXT PRIMARY KEY, request TEXT, response TEXT);
CREATE TABLE IF NOT EXISTS cmd_unknown(trace TEXT PRIMARY KEY, request TEXT);
CREATE TABLE IF NOT EXISTS cmd_audit(at TEXT DEFAULT CURRENT_TIMESTAMP, actor TEXT, action TEXT, trace TEXT, outcome TEXT, previous INT, current INT);
"""


def encode(data):
    return json.dumps(data, sort_keys=True, allow_nan=False, separators=(",", ":"))


class Problem(Exception):
    pass


def require(ok, status=422, code="INVALID_PROFILE"):
    if not ok:
        raise Problem(status, code)


def ident(s):
    require(isinstance(s, str) and re.fullmatch(r"[\w.:-]{1,160}", s))
    return s


def number(n):
    require(type(n) in (int, float) and math.isfinite(n))
    return n


def label(s):
    require(isinstance(s, str) and s.strip())
    return s


def profile(kind, p):
    require(isinstance(p, dict))
    if kind in ("ParameterSet", "DesignValues"):
        ident(p["objectId"])
        x = number(p["value"])
        if kind == "ParameterSet":
            ident(p["runId"])
            require(x > 0 and p.get("parameter", p["objectId"]) == p["objectId"])
            require(number(p["tolerance"]) > 0)
            scales = {"m": 1000, "м": 1000, "cm": 10, "см": 10, "mm": 1, "мм": 1}
            scale = scales[p["unit"]]
            return dict(
                newValue=number(x * scale),
                tolerance=number(p["tolerance"] * scale),
                unit="mm",
            )
        require(
            p["unit"] == {"voltage": "V", "current": "A", "power": "W"}[p["objectId"]]
        )
        if "values" in p:
            require(isinstance(p["values"], list) and len(p["values"]) == 1)
            v = p["values"][0]
            ident(v["id"])
            label(v["name"])
            require(
                v["unit"] == p["unit"]
                and v["dimension"] == p["objectId"]
                and number(v["value"]) == x
            )
        return dict(newValue=x, unit=p["unit"])
    if kind == "BodyMetrics":
        ident(p["objectId"])
        label(p["material"])
        require(not p.get("autoUpdate") and not p.get("autoFeedbackLoop"))
        for key, unit in [("area", "mm²"), ("volume", "mm³")]:
            require(p[key]["unit"] == unit and number(p[key]["value"]) >= 0)
    if kind == "ResultSeries":
        label(p["method"])
        require(
            (
                number(p["error"]) >= 0
                if p.get("error") is not None
                else number(p["tolerance"]) > 0
            )
            and p["unit"] in ("mm", "mm²", "m", "s", "V", "A", "W", "1")
        )
        require(isinstance(p["series"], list) and len(p["series"]) <= 100000)
        for item in p["series"]:
            if item is not None:
                number(item)
    if kind == "CalcSheet":
        ident(p["runId"])
        label(p["formula"])
        label(p["assumptions"])
        number(p["result"])
        require(p["unit"] in ("mm", "mm²", "m", "s", "V", "A", "W", "1"))
    return {"snapshot": p}


def parameter(q, key):
    return q("SELECT value,rev FROM cmd_params WHERE id=?", (key,)).fetchone() or (0, 0)


def transfer(q, b, decision):
    if decision:
        event, action = decision.groups()
        row = q("SELECT result,packet FROM cmd_events WHERE id=?", (event,)).fetchone()
        require(row, 404, "NOT_FOUND")
        r, packet = map(json.loads, row)
        require(r["status"] == "pending", 409, "DECIDED")
        key = encode([packet["target"], packet["payload"]["objectId"]])
        value, base = parameter(q, key)
        if action == "accept":
            require(base == r["base"], 412, "BASE_CHANGED")
            value = r["newValue"]
            q("INSERT OR REPLACE INTO cmd_params VALUES(?,?,?)", (key, value, base + 1))
        r.update(status="accepted" if action == "accept" else "rejected", value=value)
        q("UPDATE cmd_events SET result=? WHERE id=?", (encode(r), event))
        return 200, r
    src, kind, p = b["source"], b["kind"], b["payload"]
    version = b["schemaVersion"]
    solid = kind in ("BodyMetrics", "ParameterSet") and version in ("1.0", "1.1")
    require(solid or (type(version) is int and version == 1))
    if solid and kind == "BodyMetrics":
        require(isinstance(p, dict) and not p.get("autoFeedbackLoop"))
        require(
            "bodyVersion" in p
            and type(p["bodyVersion"]) in (str, int)
            and str(p["bodyVersion"]) == str(src["rev"])
        )
        values = dict(
            material=p["materialCode"],
            area=dict(value=p["surfaceAreaMm2"], unit="mm²"),
            volume=dict(value=p["volumeMm3"], unit="mm³"),
        )
        require(all(p.get(k, v) == v for k, v in values.items()))
        p = dict(p, **values)
        p.setdefault("objectId", src.get("objectId", src["artifactId"]))
    if solid and kind == "ParameterSet":
        require(p["parameter"] == p["objectId"])
    require((src["app"], b["target"]) == ROUTES[kind])
    event, rev = ident(b["eventId"]), src["rev"]
    require(type(rev) is int and 0 < rev < 2**63)
    when = label(b["occurredAt"])
    require(when.endswith("Z") and "T" in when)
    datetime.datetime.fromisoformat(when[:-1] + "+00:00")
    data = profile(kind, p)
    stream = encode([kind, ident(src["artifactId"]), p.get("objectId")])
    require(
        not q("SELECT 1 FROM cmd_events WHERE id=?", (event,)).fetchone(),
        409,
        "EVENT_USED",
    )
    latest = q("SELECT max(rev) FROM cmd_events WHERE stream=?", (stream,)).fetchone()[
        0
    ]
    require(not latest or rev >= latest, 412, "LATE_REVISION")
    r = dict(
        id=event, source=src, status="released", result="/v1/transfers/" + event, **data
    )
    if "newValue" in data:
        value, base = parameter(q, encode([b["target"], p["objectId"]]))
        r.update(status="pending", oldValue=value, base=base)
    if kind == "ResultSeries":
        r.update(status="readonly")
    q(
        "INSERT INTO cmd_events VALUES(?,?,?,?,?)",
        (event, stream, rev, encode(b), encode(r)),
    )
    return 201, r


def dispatch(
    db,
    method,
    path,
    headers,
    body,
    *,
    actor="owner",
    project="local",
    roles=(
        "editor",
        "reviewer",
        "export",
        "publisher",
        "auditor",
        "commenter",
        "reader",
    ),
    available=True,
    prepare=None,
):
    import workflow

    db.executescript(SCHEMA + workflow.SCHEMA)
    conflict = None
    q = db.execute
    trace = uuid.uuid4().hex
    prev = new = None
    with db:
        q("BEGIN IMMEDIATE")
        try:
            require(isinstance(body, dict) or method == "GET")
            b = body if method != "GET" else {}
            require(
                b.get("projectId", project) == project
                and b.get("author", actor) == actor,
                403,
                "DENIED",
            )
            read = re.fullmatch(r"/v1/(operations|transfers)/([\w.:-]+)", path)
            revision = re.fullmatch(r"/v1/artifacts/([\w.:-]+)/revisions", path)
            decision = re.fullmatch(r"/v1/transfers/([\w.:-]+)/(accept|reject)", path)
            ref = re.fullmatch(r"/v1/artifacts/([\w.:-]+)/(latest|[1-9]\d{0,17})", path)
            change = re.fullmatch(
                r"/v1/artifacts/([\w.:-]+)/([1-9]\d{0,17})/([a-z]+)", path
            )
            if method == "GET" and not read:
                data = workflow.read(q, path, ref, roles, actor)
                q(
                    "INSERT INTO cmd_audit(actor,action,trace,outcome) VALUES(?,?,?,?)",
                    (actor, path[:256], trace, "ok"),
                )
                return 200, data
            if method == "GET" and read:
                if read[1] == "operations":
                    require(roles, 403, "DENIED")
                    key = encode([actor, read[2]])
                    row = q(
                        "SELECT response,status FROM cmd_ops WHERE k=?", (key,)
                    ).fetchone()
                    if row:
                        saved = json.loads(row[0])
                        original_role = (
                            workflow.role(saved["action"])
                            if "action" in saved
                            else (
                                "editor"
                                if "artifactId" in saved
                                else "reviewer"
                                if saved.get("status") in ("accepted", "rejected")
                                else "export"
                            )
                        )
                        require(original_role in roles, 403, "DENIED")
                        terminal = workflow.stopped(q, key)
                        delivery = q(
                            "SELECT status,detail FROM delivery WHERE k=?", (key,)
                        ).fetchone()
                        phase = delivery[0] if delivery else None
                        paused = phase in (
                            "invalid",
                            "denied",
                            "review_required",
                            "conflict",
                        )
                        if (
                            terminal
                            or phase == "reconcile"
                            or (row[1] == 202 and paused)
                        ):
                            info = terminal or dict(
                                status=delivery[0],
                                detail=json.loads(delivery[1] or "null"),
                            )
                            q(
                                "INSERT INTO cmd_audit(actor,action,trace,outcome) VALUES(?,?,?,?)",
                                (actor, path[:256], trace, info["status"]),
                            )
                            return 200, dict(saved, **info)
                        if row[1] == 202 or (delivery and delivery[0] == "waiting"):
                            q(
                                "INSERT INTO cmd_audit(actor,action,trace,outcome) VALUES(?,?,?,?)",
                                (actor, path[:256], trace, "pending"),
                            )
                            return 202, dict(
                                saved,
                                status="pending",
                                traceId=trace,
                                action="poll_operation",
                                detail=json.loads(delivery[1] or "null")
                                if delivery
                                else None,
                            )
                else:
                    require("reviewer" in roles or "export" in roles, 403, "DENIED")
                    row = q(
                        "SELECT result FROM cmd_events WHERE id=?", (read[2],)
                    ).fetchone()
                require(row, 404, "NOT_FOUND")
                q(
                    "INSERT INTO cmd_audit(actor,action,trace,outcome) VALUES(?,?,?,?)",
                    (actor, path[:256], trace, "ok"),
                )
                return 200, json.loads(row[0])
            require(
                method == "POST"
                and (change or revision or decision or path == "/v1/transfers"),
                404,
                "NOT_FOUND",
            )
            role = "editor" if revision else "reviewer" if decision else "export"
            if change:
                role = workflow.role(change[3])
            require(role in roles, 403, "DENIED")
            h = {k.lower(): v for k, v in headers.items()}
            op = ident(h["idempotency-key"] if revision else b["operationId"])
            require(h.get("idempotency-key", op) == op)
            key = encode([actor, op])
            match = h.get("if-match")
            request = encode([path, match, b])
            require(len(request) <= 8000000, 429, "LIMIT")
            fp = hashlib.sha256(request.encode()).hexdigest()
            row = q("SELECT * FROM cmd_ops WHERE k=?", (key,)).fetchone()
            if row:
                require(row[1], 409, "OP_UNVERIFIED")
                require(row[1] == fp, 409, "OP_MISMATCH")
                q(
                    "INSERT INTO cmd_audit(actor,action,trace,outcome) VALUES(?,?,?,?)",
                    (actor, path[:256], trace, "replay"),
                )
                return row[2], json.loads(row[3])
            if (
                change
                and change[3] == "comment"
                and not set(roles).intersection(("editor", "reviewer", "publisher"))
            ):
                log = workflow.history(q, change[1], int(change[2]))
                require(log and log[-1]["state"] == "published", 403, "DENIED")
            if change:
                prev = new = int(change[2])
                status = 200
                result = workflow.decide(q, change[1], new, change[3], b, actor)
            elif revision:
                doc = ident(revision[1])
                prev = (
                    q("SELECT max(rev) FROM cmd_revs WHERE doc=?", (doc,)).fetchone()[0]
                    or 0
                )
                if match not in (str(prev), f'"{prev}"'):
                    base = str(match).strip('"')
                    conflict = dict(
                        base=workflow.snapshot(q, doc, int(base))
                        if re.fullmatch("[0-9]{1,18}", base) and int(base) <= prev
                        else None,
                        local=b,
                        server=workflow.snapshot(q, doc, prev),
                        serverRev=prev,
                    )
                    raise Problem(412, "BASE_CHANGED")
                diff = workflow.impact(workflow.snapshot(q, doc, prev), b)
                new = prev + 1
                q("INSERT INTO cmd_revs VALUES(?,?,?)", (doc, new, encode(b)))
                status, result = (
                    201,
                    dict(rev=new, artifactId=doc, status="draft", impact=diff),
                )
            else:
                if not decision:
                    require(b["projectId"] == project)
                    require(available, 409, "SOURCE_UNAVAILABLE")
                if not decision and prepare is not None:
                    b = json.loads(encode(b))
                    prepare(b)
                if decision and decision[2] == "accept" and prepare is not None:
                    original = q(
                        "SELECT packet FROM cmd_events WHERE id=?", (decision[1],)
                    ).fetchone()
                    require(original, 404, "NOT_FOUND")
                    checked = json.loads(original[0])
                    prepare(checked)
                    require(encode(checked) == original[0], 422, "SOURCE_CHANGED")
                status, result = transfer(q, b, decision)
                if prepare is not None and not decision:
                    result["packet"] = b
                prev = result.get("base")
                new = (
                    result["source"]["rev"]
                    if prev is None
                    else prev + int(result["status"] == "accepted")
                )
            result.update(operationId=op, traceId=trace)
            saved = encode(result)
            q("INSERT INTO cmd_ops VALUES(?,?,?,?)", (key, fp, status, saved))
            q(
                "INSERT INTO cmd_outbox VALUES(?,?,?)",
                (key, encode([path, match, b]), saved),
            )
            outcome = "ok"
        except (
            IndexError,
            KeyError,
            TypeError,
            ValueError,
            OverflowError,
            Problem,
        ) as e:
            db.rollback()
            status, outcome = (
                e.args if isinstance(e, Problem) else (422, "INVALID_PROFILE")
            )
            if status == 422 and path == "/v1/transfers":
                q(
                    "INSERT INTO cmd_unknown VALUES(?,?)",
                    (
                        trace,
                        encode(
                            dict(
                                code=outcome,
                                sha256=hashlib.sha256(
                                    json.dumps(body, sort_keys=True).encode()
                                ).hexdigest(),
                            )
                        ),
                    ),
                )
                q(
                    "DELETE FROM cmd_unknown WHERE rowid NOT IN (SELECT rowid FROM cmd_unknown ORDER BY rowid DESC LIMIT 100)"
                )
            action = {
                403: "request_access",
                412: "compare",
                429: "reduce_request",
                409: "inspect_operation",
            }
            result = dict(
                status=status,
                code=outcome,
                traceId=trace,
                action=action.get(status, "check_request"),
            )
            if conflict:
                q(
                    "INSERT INTO conflicts VALUES(?,?,?)",
                    (trace, actor, encode(conflict)),
                )
                result["conflict"] = conflict
        q(
            "INSERT INTO cmd_audit(actor,action,trace,outcome,previous,current) VALUES(?,?,?,?,?,?)",
            (actor, path[:256], trace, outcome, prev, new),
        )
        return status, result
