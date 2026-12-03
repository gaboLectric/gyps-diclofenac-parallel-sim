"""Pruebas de equivalencia numérica entre versión secuencial y paralela."""

import csv
from pathlib import Path
import tempfile
import unittest

from src.model import SPECIES_KEYS, SimConfig, SimResult
from src.paralelo.main import run_parallel
from src.paralelo.telemetry import TELEMETRY_CSV_HEADER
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
    def _assert_results_equal(self, seq: SimResult, par: SimResult) -> None:
        self.assertAlmostEqual(seq.total_vultures, par.total_vultures, places=5)
        self.assertAlmostEqual(seq.total_cattle, par.total_cattle, places=5)
        self.assertAlmostEqual(seq.contaminated_carcasses, par.contaminated_carcasses, places=5)
        self.assertAlmostEqual(seq.diclofenac_deaths, par.diclofenac_deaths, places=5)
        self.assertEqual(len(seq.vultures_history), len(par.vultures_history))
        for s_val, p_val in zip(seq.vultures_history, par.vultures_history):
            self.assertAlmostEqual(s_val, p_val, places=5)
        for key in SPECIES_KEYS:
            self.assertAlmostEqual(seq.species_totals[key], par.species_totals[key], places=5)
            self.assertEqual(len(seq.species_history[key]), len(par.species_history[key]))
            for s_val, p_val in zip(seq.species_history[key], par.species_history[key]):
                self.assertAlmostEqual(s_val, p_val, places=5)

    def test_sequential_matches_parallel(self) -> None:
        config = SimConfig(rows=20, cols=20, steps=10, seed=123)
        seq = run_sequential(config)
        for workers in (1, 2, 4, 8):
            with self.subTest(workers=workers):
                self._assert_results_equal(seq, run_parallel(config, workers=workers))

    def test_non_divisible_rows_equivalence(self) -> None:
        config = SimConfig(rows=25, cols=19, steps=12, seed=314)
        seq = run_sequential(config)
        for workers in (2, 4, 8):
            with self.subTest(workers=workers):
                self._assert_results_equal(seq, run_parallel(config, workers=workers))

    def test_workers_exceeding_rows(self) -> None:
        config = SimConfig(rows=3, cols=10, steps=8, seed=11)
        seq = run_sequential(config)
        self._assert_results_equal(seq, run_parallel(config, workers=8))

    def test_parallel_with_diclofenac_ban(self) -> None:
        config = SimConfig(rows=21, cols=17, steps=30, seed=77, diclofenac_ban_step=10)
        seq = run_sequential(config)
        self._assert_results_equal(seq, run_parallel(config, workers=4))

    def test_parallel_zero_steps(self) -> None:
        config = SimConfig(rows=10, cols=10, steps=0, seed=7)
        seq = run_sequential(config)
        self._assert_results_equal(seq, run_parallel(config, workers=4))

    def test_parallel_invalid_workers(self) -> None:
        config = SimConfig(rows=10, cols=10, steps=5, seed=1)
        for invalid in (0, -1):
            with self.subTest(workers=invalid):
                with self.assertRaises(ValueError):
                    run_parallel(config, workers=invalid)

    def test_parallel_telemetry_csv_export(self) -> None:
        config = SimConfig(rows=12, cols=10, steps=6, seed=99)
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "telemetry.csv"
            result = run_parallel(config, workers=3, telemetry_csv=csv_path)
            self.assertTrue(csv_path.exists())
            with csv_path.open(encoding="utf-8", newline="") as f:
                reader = csv.DictReader(f)
                self.assertEqual(reader.fieldnames, TELEMETRY_CSV_HEADER)
                rows = list(reader)

            self.assertEqual(len(rows), config.steps)
            self.assertEqual([int(r["paso"]) for r in rows], list(range(config.steps)))
            for t, row in enumerate(rows):
                self.assertAlmostEqual(float(row["buitres_total"]), result.vultures_history[t], places=5)
                for key in SPECIES_KEYS:
                    self.assertAlmostEqual(float(row[key]), result.species_history[key][t], places=5)


if __name__ == "__main__":
    unittest.main()
