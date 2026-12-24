import unittest

from engine import calculate


def sheet(**rows):
    return calculate([dict(name=k, expr=v[0], unit=v[1]) for k, v in rows.items()])


class Engine(unittest.TestCase):
    def test_sheet(self):
        rows = sheet(
            S=("L*B", "мм²"),
            L=("12 см", "мм"),
            B=("50 мм", "мм"),
            C=("2+3×4", ""),
            D=("1 м+20 см", "м"),
            E=("1 м+1 с", ""),
        )
        self.assertEqual([r["value"] for r in rows], [6000, 120, 50, 14, 1.2, None])

    def test_cycle(self):
        rows = sheet(A=("B", ""), B=("A", ""), C=("4", ""))
        self.assertTrue(all("Цикл" in r["error"] for r in rows[:2]))
        self.assertEqual(rows[-1]["value"], 4)

    def test_methods(self):
        a, b, c = sheet(
            M=("solve([[1,1],[1,-1]],[5,1])", ""),
            R=("root(x^2-4;0;3;1e-6;100)", ""),
            T=("root(x^2-4;0;3;1e-6;1)", ""),
        )
        self.assertEqual(a["value"], [3, 2])
        self.assertLessEqual(a["residual"], 1e-9)
        self.assertAlmostEqual(b["value"], 2, delta=1e-6)
        self.assertEqual(c["status"], "error")

    def test_reverse_order(self):
        import isolated

        rows = [
            dict(name=f"x{i}", expr=f"x{i - 1}+1" if i else "1", unit="")
            for i in reversed(range(1000))
        ]
        results = isolated.calculate(rows)
        self.assertEqual(results[0]["value"], 1000)
        self.assertTrue(all(r["status"] == "ok" for r in results))

    def test_syntax_and_limits(self):
        rows = sheet(
            A=("2 + (3", ""),
            B=("2*" * 200 + "3", ""),
            C=("__import__('sys')", ""),
            D=("2**2000", ""),
            E=("[" + "0," * 33 + "]", ""),
            F=("1e999", ""),
        )
        self.assertIn("строка 1, столбец 5", rows[0]["error"])
        self.assertTrue(all(r["status"] == "error" for r in rows))

    def test_scope(self):
        rows = sheet(
            R=("root(x^2-4;x;3;1e-6;100)", ""),
            x=("0", ""),
            m=("99", ""),
            L=("1 m", "мм"),
        )
        self.assertEqual(rows[0]["deps"], ["x"])
        self.assertAlmostEqual(rows[0]["value"], 2, delta=1e-6)
        self.assertEqual(rows[-1]["value"], 1000)
        self.assertEqual(rows[-1]["deps"], [])

    def test_failures(self):
        rows = sheet(
            A=("1/0", ""),
            B=("A*2", ""),
            L=("12 с", "мм"),
            S=("L * 50 мм", "мм²"),
            C=("9", ""),
        )
        self.assertIn("Деление на ноль", rows[1]["error"])
        self.assertIn("Конфликт единиц", rows[3]["error"])
        self.assertTrue(all(r["value"] is None for r in rows[:-1]))
        self.assertEqual(rows[-1]["value"], 9)

    def test_matrices(self):
        a, b, c = sheet(
            A=("[[1,2],[3,4]]", ""),
            B=("A * transpose(A) + A", ""),
            C=("solve([[1,1],[2,2]],[1,1])", ""),
        )
        self.assertEqual(b["value"], [[6, 13], [14, 29]])
        self.assertIn("Вырожденная", c["error"])

    def test_original_columns(self):
        for expr in ["  12 мм² + (4", "2^3 + (4", "5 см + (1"]:
            error = sheet(A=(expr, ""))[0]["error"]
            self.assertIn(f"столбец {expr.index('(') + 1}", error)
