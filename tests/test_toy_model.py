import subprocess
import sys
import unittest
from pathlib import Path

from model import sq_model

ROOT = Path(__file__).resolve().parent.parent
GRID = [i / 20 for i in range(21)]


class ToyModelTest(unittest.TestCase):
    def test_simulate_agrees_with_success(self):
        P = sq_model.PARAMS
        for c in (0.1, 0.5, 0.9):
            exact = sq_model.success(c, P["p"], P["a"], P["p_m"], P["b"])
            simulated = sq_model.simulate(c, P["p"], P["a"], P["p_m"], P["b"])
            for arm in ("A", "B", "C"):
                self.assertAlmostEqual(simulated[arm], exact[arm], delta=0.01, msg=f"arm {arm} at c={c}")

    def test_b_beats_a_iff_c_below_threshold(self):
        P = sq_model.PARAMS
        threshold = sq_model.b_beats_a_threshold(P["p"], P["a"])
        for c in GRID:
            s = sq_model.success(c, P["p"], P["a"], P["p_m"], P["b"])
            self.assertEqual(s["B"] > s["A"], c < threshold, msg=f"c={c}")

    def test_c_beats_a_iff_b_below_threshold(self):
        P = sq_model.PARAMS
        for c in GRID:
            s = sq_model.success(c, P["p"], P["a"], P["p_m"], P["b"])
            threshold = sq_model.c_beats_a_threshold(c, P["p_m"])
            if s["C"] == s["A"] or abs(P["b"] - threshold) < 1e-12:
                continue
            self.assertEqual(s["C"] > s["A"], P["b"] < threshold, msg=f"c={c}")

    def test_cost(self):
        P = sq_model.PARAMS
        self.assertEqual(sq_model.cost(0.5, P["delta"], P["lam"]), {"A": 1.0, "B": 1.15, "C": 1.0 + 0.25 * 0.5})

    def test_script_writes_svg_with_three_paths(self):
        done = subprocess.run([sys.executable, str(ROOT / "model" / "sq_model.py")], cwd=str(ROOT), capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, msg=done.stderr)
        svg = (ROOT / "model" / "sim.svg").read_text(encoding="utf-8")
        self.assertGreaterEqual(svg.count("<path"), 3)


if __name__ == "__main__":
    unittest.main()
