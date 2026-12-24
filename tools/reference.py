"""Independent determinant oracle for small integer systems."""

import json
import random
import sys
from fractions import Fraction
from itertools import permutations
from math import prod
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import solve  # noqa:E402


def det(a):
    return sum(
        (-1) ** sum(i > j for k, i in enumerate(p) for j in p[k + 1 :])
        * prod(row[j] for row, j in zip(a, p))
        for p in permutations(range(len(a)))
    )


def reference():
    rng = random.Random(110)
    cases = []
    worst = 0.0
    for n in range(1, 6):
        for k in range(16):
            a = [[rng.randint(-9, 9) for _ in range(n)] for _ in range(n)]
            if k % 3 == 0:
                a[-1] = a[0][:] if n > 1 else [0]
            b = [rng.randint(-9, 9) for _ in range(n)]
            determinant = det(a)
            info: dict = {}
            try:
                result = solve(a, b, info)
            except ValueError:
                if determinant or info.get("rank", n) >= n:
                    raise
            else:
                if not determinant:
                    raise ValueError("singular")
                expected = [
                    float(
                        Fraction(
                            det([row[:j] + [v] + row[j + 1 :] for row, v in zip(a, b)]),
                            determinant,
                        )
                    )
                    for j in range(n)
                ]
                worst = max(worst, max(abs(u - v) for u, v in zip(result, expected)))
            cases.append(dict(a=a, b=b, det=determinant, info=info))
    print(json.dumps(dict(seed=110, worst=worst, cases=cases)))
    if worst > 1e-9:
        raise ValueError("reference mismatch")


if __name__ == "__main__":
    reference()
