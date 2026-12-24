"""Deterministic, bounded worksheet interpreter. No Python evaluation."""

import ast
import keyword
import math
import re
import unicodedata
from collections import Counter
from fractions import Fraction
from typing import NamedTuple

ENGINE_VERSION = "1.1.0"
ZERO = (0, 0, 0, 0)


class Q(NamedTuple):
    n: float
    dim: tuple = ZERO


def check(condition, message="Неверный аргумент"):
    if not condition:
        raise ValueError(message)


def finite(n):
    check(isinstance(n, (int, float)) and math.isfinite(n), "Нет конечного результата")
    return float(n)


units = {}
for names, scale, dims in [
    ("m м", 1, (1, 0, 0, 0)),
    ("cm см", 0.01, (1, 0, 0, 0)),
    ("mm мм", 0.001, (1, 0, 0, 0)),
    ("km км", 1000, (1, 0, 0, 0)),
    ("s с сек", 1, (0, 1, 0, 0)),
    ("ms мс", 0.001, (0, 1, 0, 0)),
    ("kg кг", 1, (0, 0, 1, 0)),
    ("A_amp А ампер amp", 1, (0, 0, 0, 1)),
    ("V В", 1, (2, -3, 1, -1)),
    ("W Вт", 1, (2, -3, 1, 0)),
    ("Ohm Ом", 1, (2, -3, 1, -2)),
    ("N Н", 1, (1, -2, 1, 0)),
    ("Hz Гц", 1, (0, -1, 0, 0)),
    ("Pa Па", 1, (-1, -2, 1, 0)),
]:
    for name in names.split():
        units[name] = Q(scale, dims)
units["A"] = units["amp"]
constants = {**units, "pi": Q(math.pi), "π": Q(math.pi)}
functions = {k: getattr(math, k) for k in ("sin", "cos", "tan", "exp", "log")}


def scalar(q):
    check(isinstance(q, Q) and q.dim == ZERO, "Требуется безразмерное число")
    return q.n


def dot(a, b):
    return finite(math.fsum(x * y for x, y in zip(a, b, strict=True)))


def transpose(a):
    check(isinstance(a, list) and isinstance(a[0], list), "Ожидается матрица")
    return [list(row) for row in zip(*a, strict=True)]


def solve(a, b, info, absolute=None):
    # Exact elimination on the binary64 inputs. Only round the returned x.
    n = len(a)
    check(
        1 <= n <= 32
        and isinstance(b, list)
        and len(b) == n
        and all(isinstance(row, list) and len(row) == n for row in a),
        "Неверная матрица",
    )
    check(
        all(
            type(v) in (float, int) and math.isfinite(v) for row in [*a, b] for v in row
        )
    )
    if absolute is not None:
        check(absolute >= 0)
    matrix = [[Fraction(float(x)) for x in row] for row in a]
    rhs = [Fraction(float(x)) for x in b]
    rows = [
        row + [rhs[i]] + [Fraction(i == j) for j in range(n)]
        for i, row in enumerate(matrix)
    ]
    rank = 0
    for col in range(n):
        pivot = max(range(rank, n), key=lambda j: abs(rows[j][col]))
        if not rows[pivot][col]:
            continue
        rows[rank], rows[pivot] = rows[pivot], rows[rank]
        scale = rows[rank][col]
        basis = rows[rank] = [v / scale for v in rows[rank]]
        for j, row in enumerate(rows):
            factor = row[col]
            if j != rank and factor:
                rows[j] = [x - factor * y for x, y in zip(row, basis, strict=True)]
        rank += 1
    info.update(
        method="Gauss-Jordan exact binary64 inputs",
        rank=rank,
        norm="inf",
        policy="1.1",
        engineVersion=ENGINE_VERSION,
        rcondMin=1e-12,
        etaMax=1e-12,
        absoluteTolerance=absolute,
    )
    if rank < n:
        info.update(
            rcond=0.0,
            code="INCONSISTENT" if any(r[n] for r in rows[rank:]) else "NON_UNIQUE",
        )
        raise ValueError(
            "Вырожденная матрица. Система несовместима"
            if info["code"] == "INCONSISTENT"
            else "Вырожденная матрица. Бесконечно много решений"
        )
    norm = max(sum(map(abs, row)) for row in matrix)
    inv = max(sum(map(abs, row[n + 1 :])) for row in rows)
    rc = Fraction(1) / (norm * inv)
    info.update(rcond=float(rc))
    if rc <= Fraction(1, 10**12):
        info["code"] = "ILL_CONDITIONED"
        raise ValueError("Плохая обусловленность. Проверьте коэффициенты")
    x = [finite(float(row[n])) for row in rows]
    rounded = list(map(Fraction, x))
    check(all(v or not row[n] for v, row in zip(x, rows)), "Потеря точности")
    residual = max(
        abs(sum(u * v for u, v in zip(row, rounded)) - target)
        for row, target in zip(matrix, rhs)
    )
    denominator = norm * max(map(abs, rounded)) + max(map(abs, rhs))
    eta = residual / denominator if denominator else Fraction(0)
    info.update(residual=finite(float(residual)), eta=float(eta))
    check(
        eta <= Fraction(1, 10**12) and (absolute is None or residual <= absolute),
        "Превышен допуск",
    )
    return x


def binary(op, a, b):
    if isinstance(a, list) or isinstance(b, list):
        check(isinstance(a, list) and isinstance(b, list))
        if op is ast.Mult:
            cols = transpose(b)
            transpose(a)
            return [[dot(row, col) for col in cols] for row in a]
        check(op is ast.Add and len(a) == len(b))
        return [
            binary(op, x, y) if isinstance(x, list) else finite(x + y)
            for x, y in zip(a, b)
        ]
    if op in (ast.Add, ast.Sub):
        check(a.dim == b.dim, "Конфликт единиц")
        return Q(finite(a.n + (b.n if op is ast.Add else -b.n)), a.dim)
    if op is ast.Pow:
        p = scalar(b)
        check(
            abs(p) <= 1024 and all((i * p).is_integer() for i in a.dim),
            "Недопустимая степень",
        )
        check(all(abs(i * p) <= 999 for i in a.dim), "Недопустимая размерность")
        return Q(finite(a.n**p), tuple(int(i * p) for i in a.dim))
    check(op in (ast.Mult, ast.Div), "Неизвестная операция")
    dims = tuple(i - j if op is ast.Div else i + j for i, j in zip(a.dim, b.dim))
    check(all(abs(i) <= 999 for i in dims), "Недопустимая размерность")
    return Q(finite(a.n / b.n if op is ast.Div else a.n * b.n), dims)


def run(node, env, info, budget, x=None):
    def ev(child):
        return run(child, env, info, budget, x)

    budget[0] -= 1
    check(budget[0] >= 0, "Лимит вычислений")
    if isinstance(node, ast.Constant) and type(node.value) in (float, int):
        return Q(finite(node.value))
    if isinstance(node, ast.Name):
        if node.id.startswith("_unit_"):
            return units[node.id[6:]]
        if node.id == "x" and x is not None:
            return Q(x)
        return env[node.id]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        return binary(
            ast.Mult,
            Q(-1.0 if isinstance(node.op, ast.USub) else 1.0),
            ev(node.operand),
        )
    if isinstance(node, ast.BinOp):
        return binary(type(node.op), ev(node.left), ev(node.right))
    if isinstance(node, ast.List):
        check(0 < len(node.elts) <= 32, "Размер от 1 до 32")
        items = list(map(ev, node.elts))
        if isinstance(items[0], list):
            check(
                all(
                    isinstance(r, list)
                    and len(r) == len(items[0])
                    and isinstance(r[0], float)
                    for r in items
                ),
                "Неверная матрица",
            )
            return items
        return list(map(scalar, items))
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and not node.keywords
    ):
        f = node.func.id
        if f == "root":
            check(x is None and len(node.args) == 5)

            def fun(t):
                return scalar(run(node.args[0], env, info, budget, t))

            lo, hi, tol, limit = [scalar(ev(arg)) for arg in node.args[1:]]
            check(lo < hi and tol > 0 and limit.is_integer() and 1 <= limit <= 1024)
            left, right = fun(lo), fun(hi)
            info.update(
                iterations=0,
                tolerance=tol,
                interval=[lo, hi],
                method="bisection",
                limit=int(limit),
            )
            if left == 0 or right == 0:
                info["residual"] = 0.0
                return Q(lo if left == 0 else hi)
            check((left < 0) != (right < 0), "Нет смены знака")
            for i in range(int(limit)):
                mid = lo / 2 + hi / 2
                y = fun(mid)
                info.update(iterations=i + 1, residual=abs(y))
                if y == 0 or (abs(y) <= tol and max(mid - lo, hi - mid) <= tol):
                    return Q(mid)
                if (left < 0) == (y < 0):
                    lo = mid
                else:
                    hi = mid
            raise ValueError("Исчерпан лимит итераций")
        args = list(map(ev, node.args))
        if f == "solve" and len(args) in (2, 3):
            return solve(
                args[0], args[1], info, scalar(args[2]) if len(args) == 3 else None
            )
        check(len(args) == 1)
        a = args[0]
        if f == "transpose":
            return transpose(a)
        if f == "abs":
            return Q(abs(a.n), a.dim)
        if f == "sqrt":
            return binary(ast.Pow, a, Q(0.5))
        if f in functions:
            return Q(finite(functions[f](scalar(a))))
    raise ValueError(
        f"Недопустимое выражение, строка {node.lineno}, столбец {node.col_offset + 1}"
    )


def parse(text):
    check(0 < len(text) <= 8192, "Длина выражения от 1 до 8192")
    invalid = re.search(r"_unit_|[^\w\s.,;×·−²³+*/^()\[\]\-]", text)
    if invalid:
        line = text.count("\n", 0, invalid.start()) + 1
        col = invalid.start() - text.rfind("\n", 0, invalid.start())
        raise ValueError(f"Недопустимый символ, строка {line}, столбец {col}")
    if "[" not in text and (not re.search(r"\broot\s*\(", text) or ";" in text):
        text = re.sub(r"(?<=\d),(?=\d)", ".", text)
    # Preserve the character offset of every inserted operator and unit prefix.
    transform = {"×": "*", "·": "*", "−": "-", "²": "^2", "³": "^3", ";": ","}
    expanded = "".join(transform.get(ch, ch) for ch in text)
    positions = [i for i, ch in enumerate(text) for _ in transform.get(ch, ch)]
    tagged: list[tuple[str, int]] = []
    start = 0
    for match in re.finditer(
        r"(?<![\w.])((?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?) *([a-zA-Zа-яА-Я]+)\b(\^-?\d+\b)?",
        expanded,
    ):
        if match[2] not in units:
            continue
        tagged.extend(
            zip(expanded[start : match.start()], positions[start : match.start()])
        )
        tagged.append(("(", positions[match.start()]))
        tagged.extend(zip(match[1], positions[match.start() : match.end(1)]))
        tagged.extend((ch, positions[match.start(2)]) for ch in "*_unit_")
        tagged.extend(
            zip(
                expanded[match.start(2) : match.end()],
                positions[match.start(2) : match.end()],
            )
        )
        tagged.append((")", positions[match.end() - 1]))
        start = match.end()
    tagged.extend(zip(expanded[start:], positions[start:]))
    compiled = "".join("**" if ch == "^" else ch for ch, _ in tagged)
    source = [i for ch, i in tagged for _ in range(2 if ch == "^" else 1)]
    leading = len(compiled) - len(compiled.lstrip())
    compiled = compiled[leading:]
    source = source[leading:] + [len(text)]
    starts = [0] + [i + 1 for i, ch in enumerate(compiled) if ch == "\n"]

    def origin(line, column):
        pos = source[
            min(
                len(source) - 1, starts[min(line - 1, len(starts) - 1)] + max(0, column)
            )
        ]
        return text.count("\n", 0, pos) + 1, pos - text.rfind("\n", 0, pos)

    try:
        tree = ast.parse(compiled, mode="eval").body
    except SyntaxError as error:
        error.lineno, error.offset = origin(error.lineno or 1, (error.offset or 1) - 1)
        raise
    stack: list[tuple[ast.AST, int]] = [(tree, 1)]
    while stack:
        node, depth = stack.pop()
        check(depth <= 128, "Слишком глубокое выражение")
        if isinstance(node, ast.Call):
            # CPython AST offsets count UTF-8 bytes.
            col = len(
                compiled[starts[node.lineno - 1] :].encode()[: node.col_offset].decode()
            )
            line, offset = origin(node.lineno, col)
            node.lineno, node.col_offset = line, offset - 1
        stack.extend((child, depth + 1) for child in ast.iter_child_nodes(node))
    return tree


def dependencies(tree, index):
    # Only the function body binds x. Interval bounds can refer to the x cell.
    names = set()
    stack = [(tree, False)]
    while stack:
        node, local = stack.pop()
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            for i, arg in enumerate(node.args):
                stack.append((arg, local or (node.func.id == "root" and i == 0)))
        elif isinstance(node, ast.Name):
            if node.id in index and not (local and node.id == "x"):
                names.add(node.id)
        else:
            stack.extend((child, local) for child in ast.iter_child_nodes(node))
    return sorted(names)


def output(q, unit):
    if not unit:
        if isinstance(q, Q):
            unit = "*".join(
                k if p == 1 else f"{k}^{p}"
                for k, p in zip(("m", "s", "kg", "amp"), q.dim)
                if p
            )
            return q.n, unit
        return q, ""
    check(
        re.fullmatch(
            r"(?:1|[A-Za-zА-Яа-я]+(?:\^-?\d{1,3}|[²³])?)(?:[*/][A-Za-zА-Яа-я]+(?:\^-?\d{1,3}|[²³])?)*",
            unit,
        ),
        "Неверная единица",
    )
    tree = parse(unit)
    u = run(tree, units, {}, [64])
    check(isinstance(q, Q) and q.dim == u.dim, "Конфликт единиц")
    check(u.n > 0, "Недопустимый масштаб")
    return finite(q.n / u.n), unit


def calculate(cells):
    names = [c["name"] for c in cells]
    index = {name: i for i, name in enumerate(names)}
    counts = Counter(names)
    results, trees = [], {}
    env = constants.copy()
    for i, c in enumerate(cells):
        name = names[i]
        r = dict(
            status="error",
            value=None,
            error="",
            deps=[],
            inputs={},
            unit=c["unit"].strip(),
        )
        results.append(r)
        try:
            check(
                name.isidentifier()
                and counts[name] == 1
                and not keyword.iskeyword(name)
                and not name.startswith("_unit_")
                and unicodedata.normalize("NFKC", name) == name,
                "Имя неверно или повторяется",
            )
            tree = parse(c["expr"])
            r["deps"] = dependencies(tree, index)
            trees[i] = tree
        except SyntaxError as e:
            r["error"] = f"Синтаксис, строка {e.lineno}, столбец {e.offset}"
        except (ValueError, RecursionError) as e:
            r["error"] = str(e)
    done: set[int] = set()
    active: dict[int, int] = {}
    for start in trees:
        stack = [(start, False)]
        while stack:
            i, visiting = stack.pop()
            if i in done or i not in trees:
                continue
            r = results[i]
            if not visiting:
                if i in active:
                    cycle = list(active)[active[i] :] + [i]
                    reason = "Цикл " + " → ".join(names[j] for j in cycle)
                    if len(reason) > 2048:
                        reason = reason[:2045] + "…"
                    for j in cycle:
                        results[j]["error"] = reason
                    continue
                active[i] = len(active)
                stack.append((i, True))
                stack.extend((index[d], False) for d in r["deps"])
                continue
            del active[i]
            done.add(i)
            if r["error"]:
                continue
            try:
                for name in r["deps"]:
                    dep = results[index[name]]
                    if dep["error"]:
                        r.update(
                            code="DEPENDENCY",
                            path=[names[i], *dep.get("path", [name])][:64],
                        )
                    check(not dep["error"], f"{name} → {dep['error']}"[:512])
                    r["inputs"][name] = dict(value=dep["value"], unit=dep["unit"])
                q = run(trees[i], env, r, [50000])
                r["value"], r["unit"] = output(q, r["unit"])
                env[names[i]] = q
                r["status"] = "ok"
            except KeyError as e:
                r["error"] = f"Неизвестное имя или единица {e}"
            except ZeroDivisionError:
                r["error"] = "Деление на ноль"
            except ValueError as e:
                r["error"] = str(e)
            except (ArithmeticError, AttributeError, TypeError, RecursionError):
                r["error"] = "Ошибка аргумента или переполнение"
    for name, r in zip(names, results):
        if r["status"] == "error":
            r.setdefault("code", "INVALID_EXPRESSION")
            r.setdefault("path", [name])
    return results
