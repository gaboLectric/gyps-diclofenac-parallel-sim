"""Versión paralela con multiprocessing (descomposición de dominio + Productor-Consumidor)."""

from __future__ import annotations

import argparse
import multiprocessing
from pathlib import Path
import time

from src.model import (
    SPECIES_KEYS,
    SimConfig,
    SimResult,
    format_species_summary,
    init_grid,
    species_totals,
)
from src.paralelo.shared_grid import SharedGridBuffers, slice_rows
from src.paralelo.telemetry import telemetry_consumer_loop, write_empty_telemetry_csv
from src.paralelo.worker import worker_loop


def run_parallel(
    config: SimConfig,
    workers: int = 4,
    telemetry_csv: str | Path | None = None,
) -> SimResult:
    """Ejecuta la simulación en paralelo usando `workers` procesos.

    Combina descomposición de dominio por franjas horizontales en memoria compartida
    (doble búfer sincronizado por `Barrier`), exclusión mutua (`Lock` + `Value`) para
    acumular mortalidad global y un proceso consumidor vía `Queue` para telemetría.
    """
    if workers < 1:
        raise ValueError("workers debe ser >= 1")

    cattle, initial_state = init_grid(config)
    total_cattle = sum(map(sum, cattle))

    if config.steps == 0 or config.rows == 0:
        final_species = species_totals(initial_state)
        if telemetry_csv is not None:
            write_empty_telemetry_csv(telemetry_csv)
        return SimResult(
            elapsed_seconds=0.0,
            total_vultures=sum(final_species.values()),
            total_cattle=total_cattle,
            contaminated_carcasses=sum(map(sum, initial_state["D"])),
            vultures_history=[],
            species_totals=final_species,
            species_history={k: [] for k in SPECIES_KEYS},
            diclofenac_deaths=0.0,
        )

    strips = slice_rows(config.rows, workers)
    active_workers = len(strips)

    ctx = multiprocessing.get_context("spawn")
    barrier = ctx.Barrier(active_workers)
    telemetry_queue = ctx.Queue(maxsize=max(64, active_workers * 8))
    result_queue = ctx.Queue(maxsize=1)
    deaths_lock = ctx.Lock()
    shared_total_deaths = ctx.Value("d", 0.0, lock=False)
    abort_event = ctx.Event()

    shared_grid = SharedGridBuffers.create(config, cattle, initial_state)
    consumer = None
    worker_procs = []

    try:
        start = time.perf_counter()

        consumer = ctx.Process(
            target=telemetry_consumer_loop,
            args=(
                telemetry_queue,
                result_queue,
                active_workers,
                config.steps,
                str(telemetry_csv) if telemetry_csv is not None else None,
                abort_event,
            ),
        )
        consumer.start()

        for worker_id, (r0, r1) in enumerate(strips):
            proc = ctx.Process(
                target=worker_loop,
                args=(
                    worker_id,
                    r0,
                    r1,
                    shared_grid.spec,
                    config,
                    barrier,
                    telemetry_queue,
                    deaths_lock,
                    shared_total_deaths,
                    abort_event,
                ),
            )
            proc.start()
            worker_procs.append(proc)

        for proc in worker_procs:
            proc.join()

        failed = [p for p in worker_procs if p.exitcode != 0]
        if failed:
            abort_event.set()
            try:
                barrier.abort()
            except Exception:
                pass
            raise RuntimeError(
                f"Fallaron {len(failed)} worker(s) con códigos {[p.exitcode for p in failed]}"
            )

        if not abort_event.is_set():
            telemetry_queue.put(None)
        elif consumer.is_alive():
            telemetry_queue.put(None, timeout=2)
        # Leer result_queue ANTES de consumer.join() evita deadlock del feeder thread de Queue
        summary = result_queue.get(timeout=5)
        consumer.join()

        if isinstance(summary, Exception):
            raise RuntimeError(f"Error en el proceso consumidor de telemetría: {summary}") from summary
        if consumer.exitcode != 0:
            raise RuntimeError(f"El proceso consumidor terminó con código {consumer.exitcode}")

        elapsed = time.perf_counter() - start
        return SimResult(
            elapsed_seconds=elapsed,
            total_vultures=summary.vultures_history[-1],
            total_cattle=total_cattle,
            contaminated_carcasses=summary.final_contaminated_carcasses,
            vultures_history=summary.vultures_history,
            species_totals=summary.final_species_totals,
            species_history=summary.species_history,
            diclofenac_deaths=shared_total_deaths.value,
        )
    finally:
        for proc in worker_procs:
            if proc.is_alive():
                proc.terminate()
                proc.join(timeout=2)
        if consumer is not None and consumer.is_alive():
            consumer.terminate()
            consumer.join(timeout=2)
        for q in (telemetry_queue, result_queue):
            q.close()
            q.cancel_join_thread()
        shared_grid.unlink()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Simulación paralela de buitres Gyps")
    parser.add_argument("--rows", type=int, default=100)
    parser.add_argument("--cols", type=int, default=100)
    parser.add_argument("--steps", type=int, default=100)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--ban-step", type=int, default=None)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--telemetry-csv", type=Path, default=None)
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
    result = run_parallel(config, workers=args.workers, telemetry_csv=args.telemetry_csv)
    species_summary = format_species_summary(result.species_totals)
    print(
        f"[Paralelo x{args.workers}] grilla={config.rows}x{config.cols} pasos={config.steps} "
        f"tiempo={result.elapsed_seconds:.4f}s buitres={result.total_vultures:.1f} "
        f"({species_summary})"
    )


if __name__ == "__main__":
    main()
