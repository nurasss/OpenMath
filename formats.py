"""CSV import and run snapshot structure checks."""

import csv
import io
import json
import math
import re
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

if __name__ != "__main__":
    from engine import ENGINE_VERSION
    from storage import check_cells

NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:[.,][0-9]*)?|[.,][0-9]+)(?:[Ee][+-]?[0-9]+)?")


def require(condition):
    if not condition:
        raise ValueError("Неверная структура или версия")


def validate_run(run):
    require(isinstance(run, dict))
    check_cells(run.get("cells"))
    require(isinstance(run.get("runId"), str) and 0 < len(run["runId"]) <= 256)
    require(type(run.get("expressionRev")) is int and run["expressionRev"] >= 1)
    require(type(run.get("precision")) is int and 0 <= run["precision"] <= 12)
    require(run.get("engineVersion") == ENGINE_VERSION and run.get("status") == "ok")
    require(
        run.get("tolerance") == 1e-6
        and type(run.get("seed")) is int
        and run["seed"] == 0
    )
    require(
        isinstance(run.get("date"), str)
        and datetime.fromisoformat(run["date"]).utcoffset() == timedelta()
    )
    require(
        isinstance(run.get("results"), list)
        and len(run["results"]) == len(run["cells"]) > 0
    )

    def numeric(v, depth=0):
        if isinstance(v, list):
            require(depth < 2 and 1 <= len(v) <= 32)
            for item in v:
                numeric(item, depth + 1)
        else:
            require(type(v) in (int, float) and abs(v) <= sys.float_info.max)

    for row in run["results"]:
        require(
            isinstance(row, dict)
            and row.get("status") == "ok"
            and row.get("error") == ""
        )
        require(
            isinstance(row.get("unit"), str) and isinstance(row.get("inputs"), dict)
        )
        require(row.get("deps") == sorted(row["inputs"]))
        numeric(row.get("value"))


def number(value):
    require(len(value) <= 64 and NUMBER.fullmatch(value))
    result = float(value.replace(",", "."))
    require(math.isfinite(result))
    return result


def read_series(raw, delimiter, gap):
    rows = csv.reader(
        io.StringIO(raw.decode("utf-8-sig"), newline=""),
        delimiter=delimiter,
        strict=True,
    )
    labels = [s.strip() for s in next(rows, [])]
    require(
        len(labels) == 2 and all(0 < len(s) <= 256 and s.isprintable() for s in labels)
    )
    points: list[list[float | None]] = []
    for row in rows:
        require(len(points) < 100000 and len(row) == 2)
        x, y = map(str.strip, row)
        points.append([number(x), None if not y or y == gap else number(y)])
    require(points)
    return dict(points=points, labels=labels)


def parse_csv(raw: bytes, delimiter: str, gap: str):
    require(0 < len(raw) <= 8_000_000)
    require(
        isinstance(delimiter, str)
        and len(delimiter) == 1
        and delimiter not in '"\r\n\0'
    )
    require(isinstance(gap, str) and len(gap) <= 64)
    gap = gap.strip()
    require(not NUMBER.fullmatch(gap) or number(gap) != 0)
    options = json.dumps([delimiter, gap]).encode("ascii")
    try:
        process = subprocess.run(
            [sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve())],
            input=options + b"\n" + raw,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=True,
            timeout=3,
            close_fds=True,
        )
    except subprocess.SubprocessError as e:
        raise ValueError("Проверьте разделитель, числа, размер и заголовки CSV") from e
    return json.loads(process.stdout)


if __name__ == "__main__":
    if sys.platform == "linux":
        from isolated import restrict_linux

        restrict_linux(768)
    options = json.loads(sys.stdin.buffer.readline())
    series = read_series(sys.stdin.buffer.read(), *options)
    sys.stdout.buffer.write(json.dumps(series, allow_nan=False).encode("ascii"))
