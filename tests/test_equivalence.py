"""Pruebas de equivalencia numérica entre versión secuencial y paralela."""

import unittest

from src.model import SimConfig
from src.paralelo.main import run_parallel
from src.secuencial.main import run_sequential


class TestEquivalence(unittest.TestCase):
    def test_sequential_matches_parallel(self) -> None:
        config = SimConfig(rows=20, cols=20, steps=10, seed=123)
        seq = run_sequential(config)

        for workers in (1, 2, 4):
            with self.subTest(workers=workers):
                par = run_parallel(config, workers=workers)
                self.assertAlmostEqual(seq.total_vultures, par.total_vultures, places=5)
                self.assertAlmostEqual(seq.total_cattle, par.total_cattle, places=5)
                self.assertAlmostEqual(
                    seq.contaminated_carcasses, par.contaminated_carcasses, places=5
                )


if __name__ == "__main__":
    unittest.main()
