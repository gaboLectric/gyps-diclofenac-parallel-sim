"""Ejecuta benchmarks (secuencial vs. 1, 2, 4 y 8 procesos) y guarda results/benchmark.csv."""

import argparse
import csv
import statistics
import sys
from pathlib import Path

# Permite ejecutar `python3 scripts/benchmark.py` desde la raíz
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.model import SimConfig
from src.paralelo.main import run_parallel
from src.secuencial.main import run_sequential


def measure(fn, runs: int) -> tuple[float, float]:
    times = [fn().elapsed_seconds for _ in range(runs)]
    mean = statistics.mean(times)
    stdev = statistics.stdev(times) if len(times) > 1 else 0.0
    return mean, stdev


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark secuencial vs. paralelo")
    parser.add_argument("--rows", type=int, default=100)
    parser.add_argument("--cols", type=int, default=100)
    parser.add_argument("--steps", type=int, default=50)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--output", type=Path, default=ROOT / "results" / "benchmark.csv")
    args = parser.parse_args()

    config = SimConfig(rows=args.rows, cols=args.cols, steps=args.steps, seed=args.seed)
    rows_out = []

    seq_mean, seq_std = measure(lambda: run_sequential(config), args.runs)
    rows_out.append(("secuencial", 1, seq_mean, seq_std, 1.0, 100.0))

    for workers in (1, 2, 4, 8):
        mean, std = measure(lambda w=workers: run_parallel(config, workers=w), args.runs)
        speedup = (seq_mean / mean) if mean > 0 else 0.0
        efficiency = (speedup / workers) * 100.0
        rows_out.append((f"paralelo_{workers}", workers, mean, std, speedup, efficiency))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["modo", "workers", "tiempo_promedio_s", "desv_std_s", "speedup", "eficiencia_pct"])
        writer.writerows(rows_out)

    print(f"Resultados guardados en {args.output}")
    for row in rows_out:
        print(f"  {row[0]:<12} workers={row[1]}  t={row[2]:.6f}s ± {row[3]:.6f}s  S={row[4]:.2f}x  E={row[5]:.1f}%")


if __name__ == "__main__":
    main()
