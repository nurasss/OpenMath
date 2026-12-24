"""Derive outbound parameters from a recorded worksheet."""

UNITS = {
    "мм": "mm",
    "мм²": "mm²",
    "м": "m",
    "с": "s",
    "Вт": "W",
    "А": "A",
    "В": "V",
    "amp": "A",
    "A_amp": "A",
    "": "1",
}


def prepare(state, packet, replay):
    source, payload = packet["source"], packet["payload"]
    rev = source["rev"]
    if source["artifactId"] != "sheet" or type(rev) is not int or rev < 1:
        raise ValueError("source")
    run = state["runs"][rev - 1]
    if (
        state["cells"] != run["cells"]
        or run["runId"] != payload["runId"]
        or not replay(run)
    ):
        raise ValueError("snapshot")
    i = payload["index"]
    if type(i) is not int or i < 0:
        raise ValueError("index")
    result, cell = run["results"][i], run["cells"][i]
    unit = UNITS.get(result["unit"], result["unit"])
    value = result["value"]
    kind = packet["kind"]
    data = dict(runId=run["runId"], index=i, unit=unit)
    if kind == "ParameterSet":
        if unit != "mm":
            raise ValueError("unit")
        version = packet["schemaVersion"]
        if not ((type(version) is int and version == 1) or version in ("1.0", "1.1")):
            raise ValueError("schema")
        packet["schemaVersion"] = "1.0" if version == 1 else version
        data.update(
            objectId="length",
            parameter="length",
            value=value,
            tolerance=run["tolerance"],
        )
    elif kind == "DesignValues":
        obj = {"V": "voltage", "A": "current", "W": "power"}[unit]
        data.update(
            objectId=obj,
            value=value,
            values=[
                dict(
                    id=cell.get("objectId", cell["name"]),
                    name=cell["name"],
                    value=value,
                    unit=unit,
                    dimension=obj,
                )
            ],
        )
    elif kind == "CalcSheet":
        data.update(
            formula=cell["expr"],
            assumptions=payload["assumptions"],
            result=value,
            inputs=result["inputs"],
            precision=run["precision"],
        )
    elif kind == "ResultSeries":
        values = []
        for item in state["runs"][:rev]:
            pos = next(
                (j for j, c in enumerate(item["cells"]) if c["name"] == cell["name"]),
                None,
            )
            r = item["results"][pos] if pos is not None else {}
            values.append(r.get("value") if r.get("unit") == result["unit"] else None)
        data.update(method=cell["expr"], error=run["tolerance"], series=values)
    else:
        raise ValueError("kind")
    if any(k not in data or data[k] != v for k, v in payload.items()):
        raise ValueError("payload mismatch")
    packet["payload"] = data
