"""Versión paralela con multiprocessing (descomposición de dominio + Productor-Consumidor)."""

import argparse
import time

from src.model import SimConfig, SimResult


def run_parallel(config: SimConfig, workers: int = 4) -> SimResult:
    """Ejecuta la simulación en paralelo usando `workers` procesos.

    TODO (Integrante 2):
    - Dividir las filas de la grilla en `workers` franjas horizontales.
    - Compartir doble búfer en memoria compartida (`multiprocessing.shared_memory` o `Array`).
    - Sincronizar cada paso t con `multiprocessing.Barrier(workers)`.
    - Enviar telemetría por paso a un proceso consumidor vía `multiprocessing.Queue`.
    """
    if workers < 1:
        raise ValueError("workers debe ser >= 1")

    start = time.perf_counter()

    # Placeholder inicial para validar estructura, pruebas y benchmarks
    total_cells = config.rows * config.cols
    elapsed = time.perf_counter() - start

    return SimResult(
        elapsed_seconds=elapsed,
        total_vultures=float(total_cells),
        total_cattle=float(total_cells * 10),
        contaminated_carcasses=0.0,
    )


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
    print(
        f"[Paralelo x{args.workers}] grilla={config.rows}x{config.cols} pasos={config.steps} "
        f"tiempo={result.elapsed_seconds:.4f}s buitres={result.total_vultures:.1f}"
    )


if __name__ == "__main__":
    main()
