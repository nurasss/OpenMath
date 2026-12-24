"""Explicit mapping between an OpenSolid release and local worksheet cells."""

import json
import uuid
from datetime import UTC, datetime


def apply(state, db, command):
    action = command["action"]
    target = command.get("localId")
    cells = state["cells"]
    previous = next((c for c in cells if c.get("objectId") == target and target), None)
    reason = command.get("reason", "").strip()
    if (
        action not in ("adopt", "restore", "broken", "detach", "map", "pin", "defer")
        or len(reason) > 500
    ):
        raise ValueError("action")
    if action in ("map", "detach", "pin", "broken") and not reason:
        raise ValueError("reason")
    if not previous and (action != "adopt" or target is not None):
        raise ValueError("target")
    before = previous.get("source") if previous else None
    if previous and (not before or before.get("app") != "OpenSolid"):
        raise ValueError("not linked")
    group = [
        c
        for c in cells
        if previous
        and c.get("source") == before
        and c.get("externalId") == previous["externalId"]
    ]
    if action in ("adopt", "restore", "map"):
        event = command["eventId"]
        row = db.execute(
            "SELECT result,packet FROM cmd_events WHERE id=?", (event,)
        ).fetchone()
        if not row:
            raise ValueError("missing release")
        result, packet = map(json.loads, row)
        if packet["kind"] != "BodyMetrics" or result["status"] != "released":
            raise ValueError("profile")
        snap, source = result["snapshot"], result["source"]
        if previous:
            if before is None:
                raise ValueError("source")
            if action != "map" and (
                before["artifactId"] != source["artifactId"]
                or previous["externalId"] != snap["objectId"]
                or before["rev"] > source["rev"]
            ):
                raise ValueError("wrong object")
        else:
            if len(cells) > 998 or any(c["name"] in ("area", "volume") for c in cells):
                raise ValueError("area/volume")
            group = [
                dict(name=k, metric=k, objectId=uuid.uuid4().hex)
                for k in ("area", "volume")
            ]
            cells.extend(group)
        for cell in group:
            m = snap[cell["metric"]]
            cell.update(
                expr=f"{m['value']} {m['unit']}",
                unit=m["unit"],
                source=source,
                link="current",
                externalId=snap["objectId"],
                material=snap["material"],
                bodyVersion=snap.get("bodyVersion", source["rev"]),
                eventId=event,
            )
    elif action == "detach":
        if previous is None:
            raise ValueError("target")
        group = [previous]
        previous.update(
            derivedFrom=dict(source=before, objectId=previous["objectId"]),
            objectId=uuid.uuid4().hex,
        )
        for key in (
            "source",
            "metric",
            "externalId",
            "link",
            "eventId",
            "material",
            "bodyVersion",
        ):
            previous.pop(key, None)
    else:
        for cell in group:
            cell["link"] = action
    log = dict(
        actor="owner",
        at=datetime.now(UTC).isoformat(),
        action=action,
        reason=reason,
        previous=before,
        source=group[0].get("source"),
        target=target,
        ids=[c["objectId"] for c in group],
        traceId=uuid.uuid4().hex,
    )
    state.setdefault("linkEvents", []).append(log)
    state["version"] = uuid.uuid4().hex
    return log


def recover(db, store):
    db.execute(
        "CREATE TABLE IF NOT EXISTS link_pending(version TEXT PRIMARY KEY, event TEXT)"
    )
    with db:
        for version, event in db.execute(
            "SELECT version,event FROM link_pending"
        ).fetchall():
            if (store.load() or {}).get("version") == version:
                db.execute(
                    "INSERT INTO cmd_audit(actor,action,trace,outcome,previous,current) VALUES(?,?,?,?,?,?)",
                    json.loads(event),
                )
            db.execute("DELETE FROM link_pending WHERE version=?", (version,))


def commit(db, store, state, log):
    recover(db, store)
    record = (
        "owner",
        "link/" + log["action"] + "/" + log["ids"][0],
        log["traceId"],
        "ok",
        (log["previous"] or {}).get("rev"),
        (log["source"] or {}).get("rev"),
    )
    with db:
        db.execute(
            "INSERT INTO link_pending VALUES(?,?)",
            (state["version"], json.dumps(record)),
        )
    try:
        store.save(state)
    finally:
        recover(db, store)
