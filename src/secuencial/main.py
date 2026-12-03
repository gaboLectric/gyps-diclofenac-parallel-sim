"""Versión secuencial de la simulación ecológica de buitres (Gyps)."""

import argparse
import time

from src.model import SimConfig, SimResult, init_grid, new_state, step_rows


def run_sequential(config: SimConfig) -> SimResult:
    """Un solo hilo recorre toda la grilla en cada paso (doble búfer: old -> new)."""
    cattle, old = init_grid(config)
    new = new_state(config)
    history = []

    start = time.perf_counter()
    for t in range(config.steps):
        step_rows(cattle, old, new, config, t, 0, config.rows)
        old, new = new, old
        history.append(sum(map(sum, old["V"])))
    elapsed = time.perf_counter() - start

    return SimResult(
        elapsed_seconds=elapsed,
        total_vultures=history[-1] if history else sum(map(sum, old["V"])),
        total_cattle=sum(map(sum, cattle)),
        contaminated_carcasses=sum(map(sum, old["D"])),
        vultures_history=history,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Simulación secuencial de buitres Gyps")
    parser.add_argument("--rows", type=int, default=100)
    parser.add_argument("--cols", type=int, default=100)
    parser.add_argument("--steps", type=int, default=100)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--ban-step", type=int, default=None)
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
    result = run_sequential(config)
    print(
        f"[Secuencial] grilla={config.rows}x{config.cols} pasos={config.steps} "
        f"tiempo={result.elapsed_seconds:.4f}s buitres={result.total_vultures:.1f}"
    )


if __name__ == "__main__":
    main()
