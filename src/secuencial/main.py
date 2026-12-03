"""Versión secuencial de la simulación ecológica de buitres (Gyps)."""

import argparse
import time

from src.model import (
    SPECIES_KEYS,
    SimConfig,
    SimResult,
    format_species_summary,
    init_grid,
    new_state,
    species_totals,
    step_rows,
)


def run_sequential(config: SimConfig) -> SimResult:
    """Un solo hilo recorre toda la grilla en cada paso (doble búfer: old -> new)."""
    cattle, old = init_grid(config)
    new = new_state(config)
    history: list[float] = []
    sp_history: dict[str, list[float]] = {k: [] for k in SPECIES_KEYS}
    total_deaths = 0.0

    start = time.perf_counter()
    for t in range(config.steps):
        total_deaths += step_rows(cattle, old, new, config, t, 0, config.rows)
        old, new = new, old
        totals = species_totals(old)
        for k in SPECIES_KEYS:
            sp_history[k].append(totals[k])
        history.append(sum(totals.values()))
    elapsed = time.perf_counter() - start

    final_species = (
        {k: sp_history[k][-1] for k in SPECIES_KEYS} if history else species_totals(old)
    )
    return SimResult(
        elapsed_seconds=elapsed,
        total_vultures=history[-1] if history else sum(final_species.values()),
        total_cattle=sum(map(sum, cattle)),
        contaminated_carcasses=sum(map(sum, old["D"])),
        vultures_history=history,
        species_totals=final_species,
        species_history=sp_history,
        diclofenac_deaths=total_deaths,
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
    species_summary = format_species_summary(result.species_totals)
    print(
        f"[Secuencial] grilla={config.rows}x{config.cols} pasos={config.steps} "
        f"tiempo={result.elapsed_seconds:.4f}s buitres={result.total_vultures:.1f} "
        f"({species_summary})"
    )


if __name__ == "__main__":
    main()
