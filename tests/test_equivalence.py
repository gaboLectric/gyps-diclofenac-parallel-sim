"""Pruebas de equivalencia numérica entre versión secuencial y paralela."""

import unittest

from src.model import SPECIES_KEYS, SimConfig
from src.paralelo.main import run_parallel
from src.secuencial.main import run_sequential


class TestModel(unittest.TestCase):
    def test_same_seed_is_reproducible(self) -> None:
        config = SimConfig(rows=20, cols=20, steps=10, seed=7)
        res_a = run_sequential(config)
        res_b = run_sequential(config)
        self.assertEqual(res_a.vultures_history, res_b.vultures_history)
        self.assertEqual(res_a.species_history, res_b.species_history)
        self.assertEqual(res_a.species_totals, res_b.species_totals)
        self.assertEqual(res_a.diclofenac_deaths, res_b.diclofenac_deaths)

    def test_ban_helps_vultures(self) -> None:
        base = SimConfig(rows=20, cols=20, steps=100, treatment_rate=0.5)
        sin_ban = run_sequential(base)
        con_ban = run_sequential(SimConfig(**{**base.__dict__, "diclofenac_ban_step": 20}))
        self.assertGreater(con_ban.total_vultures, sin_ban.total_vultures)
        self.assertLess(con_ban.diclofenac_deaths, sin_ban.diclofenac_deaths)
        for key in SPECIES_KEYS:
            with self.subTest(species=key):
                self.assertGreater(con_ban.species_totals[key], sin_ban.species_totals[key])

    def test_species_totals_match_aggregate(self) -> None:
        config = SimConfig(rows=15, cols=15, steps=12, seed=99)
        res = run_sequential(config)
        self.assertEqual(tuple(res.species_totals.keys()), SPECIES_KEYS)
        self.assertAlmostEqual(sum(res.species_totals.values()), res.total_vultures, places=6)
        for t in range(config.steps):
            step_sum = sum(res.species_history[k][t] for k in SPECIES_KEYS)
            self.assertAlmostEqual(step_sum, res.vultures_history[t], places=6)

    def test_ban_from_step_zero_causes_no_diclofenac_deaths(self) -> None:
        config = SimConfig(rows=12, cols=12, steps=15, seed=5, diclofenac_ban_step=0)
        res = run_sequential(config)
        self.assertEqual(res.diclofenac_deaths, 0.0)
        self.assertEqual(res.contaminated_carcasses, 0.0)


class TestEquivalence(unittest.TestCase):
    def test_sequential_matches_parallel(self) -> None:
        config = SimConfig(rows=20, cols=20, steps=10, seed=123)
        seq = run_sequential(config)

        for workers in (1, 2, 4, 8):
            with self.subTest(workers=workers):
                par = run_parallel(config, workers=workers)
                self.assertAlmostEqual(seq.total_vultures, par.total_vultures, places=5)
                self.assertAlmostEqual(seq.total_cattle, par.total_cattle, places=5)
                self.assertAlmostEqual(
                    seq.contaminated_carcasses, par.contaminated_carcasses, places=5
                )
                self.assertAlmostEqual(seq.diclofenac_deaths, par.diclofenac_deaths, places=5)
                for key in SPECIES_KEYS:
                    self.assertAlmostEqual(seq.species_totals[key], par.species_totals[key], places=5)
                    for s_val, p_val in zip(seq.species_history[key], par.species_history[key]):
                        self.assertAlmostEqual(s_val, p_val, places=5)
                for s_val, p_val in zip(seq.vultures_history, par.vultures_history):
                    self.assertAlmostEqual(s_val, p_val, places=5)


if __name__ == "__main__":
    unittest.main()
