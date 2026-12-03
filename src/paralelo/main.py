"""Versión paralela con multiprocessing (descomposición de dominio + Productor-Consumidor)."""

import argparse

from src.model import SimConfig, SimResult, format_species_summary
from src.secuencial.main import run_sequential


def run_parallel(config: SimConfig, workers: int = 4) -> SimResult:
    """Ejecuta la simulación en paralelo usando `workers` procesos.

    TODO (Integrante 2):
    - Dividir las filas de la grilla en `workers` franjas horizontales.
    - Compartir doble búfer (las 3 especies de Gyps más carroña C y D) en memoria
      compartida (`multiprocessing.shared_memory` o `Array`).
    - Sincronizar cada paso t con `multiprocessing.Barrier(workers)`.
    - Enviar telemetría por paso a un proceso consumidor vía `multiprocessing.Queue`.
    """
    if workers < 1:
        raise ValueError("workers debe ser >= 1")

    # Placeholder: todavía corre en secuencial hasta implementar el motor paralelo
    return run_sequential(config)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Simulación paralela de buitres Gyps")
    parser.add_argument("--rows", type=int, default=100)
    parser.add_argument("--cols", type=int, default=100)
    parser.add_argument("--steps", type=int, default=100)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--ban-step", type=int, default=None)
    parser.add_argument("--workers", type=int, default=4)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = SimConfig(
        rows=args.rows,
        cols=args.cols,
        steps=args.steps,
        seed=args.seed,
        diclofenac_ban_step=args.ban_step,
    )
    result = run_parallel(config, workers=args.workers)
    species_summary = format_species_summary(result.species_totals)
    print(
        f"[Paralelo x{args.workers}] grilla={config.rows}x{config.cols} pasos={config.steps} "
        f"tiempo={result.elapsed_seconds:.4f}s buitres={result.total_vultures:.1f} "
        f"({species_summary})"
    )


if __name__ == "__main__":
    main()
