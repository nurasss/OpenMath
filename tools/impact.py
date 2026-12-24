"""Read-only review of a detached project copy. No delivery or decisions."""

import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app
import isolated  # noqa:E402
import storage


def review(state, db):
    runs = []
    revisions = []
    recipients = []
    for run in state["runs"]:
        try:
            valid = app.replay(run)
        except (ValueError, KeyError, TypeError):
            valid = False
        if not valid:
            runs.append(run["runId"])
    if db:
        for doc, rev, body in db.execute("SELECT doc,rev,body FROM cmd_revs"):
            if not isolated.releasable(
                app.calculate(json.loads(body).get("cells", []))
            ):
                revisions.append([doc, rev])
        for event, raw in db.execute("SELECT id,packet FROM cmd_events"):
            packet = json.loads(raw)
            source = packet["source"]
            rid = packet["payload"].get("runId")
            if source["app"] == "OpenMath" and (
                rid in runs
                or not rid
                or [source["artifactId"], source["rev"]] in revisions
            ):
                recipients.append(
                    dict(
                        eventId=event,
                        target=packet["target"],
                        runId=rid,
                        rev=source["rev"],
                    )
                )
    return dict(
        invalidRuns=runs,
        invalidRevisions=revisions,
        reviewRecipients=recipients,
        hasDatabase=db is not None,
    )


if __name__ == "__main__":
    data = Path(sys.argv[1]).resolve()
    state = storage.checked_archive(data.read_bytes())
    if len(sys.argv) > 2:
        with closing(
            sqlite3.connect(Path(sys.argv[2]).resolve().as_uri() + "?mode=ro", uri=True)
        ) as db:
            print(json.dumps(review(state, db)))
    else:
        print(json.dumps(review(state, None)))
