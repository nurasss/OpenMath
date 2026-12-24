"""Check X26/X27 against a trusted checkout of OpenSolid. No product DB required."""

import ast
import hashlib
import json
import runpy
import sys
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace


def check(root):
    units = root / "backend/app/core/units.py"
    transfer = root / "backend/app/services/transfer_service.py"
    from typing import Any

    scope: dict[str, Any] = dict(runpy.run_path(str(units)), datetime=datetime, UTC=UTC)
    for f in (units, transfer):
        print(f.name, hashlib.sha256(f.read_bytes()).hexdigest())
    tree = ast.parse(transfer.read_text(encoding="utf8"))
    names = {
        "_parse_utc_iso",
        "_validate_envelope_and_route",
        "_normalize_route_payload",
    }
    tree.body = [
        node
        for node in tree.body
        if (isinstance(node, ast.ImportFrom) and node.module == "__future__")
        or (isinstance(node, ast.FunctionDef) and node.name in names)
        or isinstance(node, (ast.Assign, ast.AnnAssign))
    ]
    exec(compile(tree, str(transfer), "exec"), scope)
    principal = SimpleNamespace(trace_id="qa")
    for kind in ("ParameterSet", "BodyMetrics"):
        packet = json.loads(Path("qa", kind + ".json").read_bytes())
        route, _, _ = scope["_validate_envelope_and_route"](None, principal, packet)
        payload = scope["_normalize_route_payload"](route, packet["payload"], "qa")
        if kind == "ParameterSet":
            assert route == "X26" and payload["proposedValueMm"] == 150
        else:
            assert route == "X27" and payload["pinnedSource"]
        print(route, packet["eventId"], payload)


if __name__ == "__main__":
    check(Path(sys.argv[1]))
