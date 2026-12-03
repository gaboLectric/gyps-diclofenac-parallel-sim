"""Ejecuta benchmarks (secuencial vs. 1, 2, 4 y 8 procesos) y dinámica ecológica."""

from __future__ import annotations

import argparse
import csv
import os
from pathlib import Path
import platform
import statistics
import sys

# Permite ejecutar `python scripts/benchmark.py` desde la raíz
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.model import SPECIES_KEYS, SimConfig
from src.paralelo.main import run_parallel
from src.secuencial.main import run_sequential


def measure(fn, runs: int) -> tuple[float, float]:
    times = [fn().elapsed_seconds for _ in range(runs)]
    mean = statistics.mean(times)
    stdev = statistics.stdev(times) if len(times) > 1 else 0.0
    return mean, stdev


def export_population_dynamics(
    config: SimConfig,
    ban_step: int,
    output_path: Path,
) -> None:
    """Genera las curvas comparativas sin regulación vs. con prohibición del diclofenaco."""
    eco_workers = min(4, os.cpu_count() or 1)
    sin_ban_cfg = SimConfig(
        rows=config.rows,
        cols=config.cols,
        steps=config.steps,
        seed=config.seed,
        diclofenac_ban_step=None,
        treatment_rate=config.treatment_rate,
    )
    con_ban_cfg = SimConfig(
        rows=config.rows,
        cols=config.cols,
        steps=config.steps,
        seed=config.seed,
        diclofenac_ban_step=ban_step,
        treatment_rate=config.treatment_rate,
    )

    sin_ban = run_parallel(sin_ban_cfg, workers=eco_workers)
    con_ban = run_parallel(con_ban_cfg, workers=eco_workers)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    header = [
        "paso",
        "ban_step",
        "sin_ban_total",
        *(f"sin_ban_{k}" for k in SPECIES_KEYS),
        "con_ban_total",
        *(f"con_ban_{k}" for k in SPECIES_KEYS),
    ]
    with output_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        for t in range(config.steps):
            writer.writerow(
                [
                    t,
                    ban_step,
                    sin_ban.vultures_history[t],
                    *(sin_ban.species_history[k][t] for k in SPECIES_KEYS),
                    con_ban.vultures_history[t],
                    *(con_ban.species_history[k][t] for k in SPECIES_KEYS),
                ]
            )

    print(
        f"Dinámica ecológica guardada en {output_path} "
        f"(sin_ban={sin_ban.total_vultures:.1f}, con_ban@{ban_step}={con_ban.total_vultures:.1f})"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark secuencial vs. paralelo")
    parser.add_argument("--rows", type=int, default=100)
    parser.add_argument("--cols", type=int, default=100)
    parser.add_argument("--steps", type=int, default=100)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--ban-step", type=int, default=20)
    parser.add_argument("--output", type=Path, default=ROOT / "results" / "benchmark.csv")
    parser.add_argument(
        "--ecology-output",
        type=Path,
        default=ROOT / "results" / "population_dynamics.csv",
    )
    parser.add_argument("--skip-ecology", action="store_true")
    args = parser.parse_args()

    print("=== Entorno de ejecución ===")
    print(f"Sistema:    {platform.platform()}")
    print(f"Procesador: {platform.processor() or 'Desconocido'} ({os.cpu_count()} núcleos lógicos)")
    print(f"Python:     {platform.python_version()}")
    print(f"Carga:      {args.rows}x{args.cols}, {args.steps} pasos, seed={args.seed}, runs={args.runs}")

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
        writer.writerow(
            ["modo", "workers", "tiempo_promedio_s", "desv_std_s", "speedup", "eficiencia_pct"]
        )
        writer.writerows(rows_out)

    print(f"\nResultados guardados en {args.output}")
    for row in rows_out:
        print(
            f"  {row[0]:<12} workers={row[1]}  t={row[2]:.6f}s ± {row[3]:.6f}s  "
            f"S={row[4]:.2f}x  E={row[5]:.1f}%"
        )

    if not args.skip_ecology:
        export_population_dynamics(config, args.ban_step, args.ecology_output)


if __name__ == "__main__":
    main()
