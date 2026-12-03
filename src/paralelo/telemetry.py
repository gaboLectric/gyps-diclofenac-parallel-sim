"""Consumidor de telemetría (patrón Productor-Consumidor con multiprocessing.Queue)."""

from __future__ import annotations

import contextlib
import csv
from dataclasses import dataclass
from pathlib import Path

from src.model import SPECIES_KEYS

TELEMETRY_CSV_HEADER = [
    "paso",
    "buitres_total",
    *SPECIES_KEYS,
    "carrona_contaminada",
    "muertes_diclofenaco",
]


@dataclass(frozen=True)
class StepTelemetry:
    """Métricas agregadas de una franja de filas al cierre del paso `step`."""

    step: int
    worker_id: int
    species_counts: dict[str, float]
    contaminated_carcasses: float
    diclofenac_deaths: float


@dataclass(frozen=True)
class TelemetrySummary:
    """Resumen consolidado que el proceso consumidor devuelve al coordinador."""

    vultures_history: list[float]
    species_history: dict[str, list[float]]
    final_species_totals: dict[str, float]
    final_contaminated_carcasses: float
    total_diclofenac_deaths: float
    completed_steps: int


def write_empty_telemetry_csv(output_csv_path: str | Path) -> None:
    """Crea un archivo CSV de telemetría con únicamente el encabezado."""
    csv_path = Path(output_csv_path)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow(TELEMETRY_CSV_HEADER)


def telemetry_consumer_loop(
    telemetry_queue,
    result_queue,
    num_workers: int,
    total_steps: int,
    output_csv_path: str | None = None,
    abort_event=None,
) -> None:
    """Consume paquetes `StepTelemetry`, ordena por paso y opcionalmente persiste CSV."""
    try:
        pending: dict[int, dict[int, StepTelemetry]] = {}
        completed_steps_data: dict[int, tuple[float, dict[str, float], float, float]] = {}
        next_step = 0

        vultures_history: list[float] = []
        species_history: dict[str, list[float]] = {k: [] for k in SPECIES_KEYS}
        total_deaths = 0.0
        last_contaminated = 0.0

        with contextlib.ExitStack() as stack:
            csv_writer = None
            if output_csv_path is not None:
                csv_path = Path(output_csv_path)
                csv_path.parent.mkdir(parents=True, exist_ok=True)
                csv_file = stack.enter_context(csv_path.open("w", newline="", encoding="utf-8"))
                csv_writer = csv.writer(csv_file)
                csv_writer.writerow(TELEMETRY_CSV_HEADER)

            while True:
                packet = telemetry_queue.get()
                if packet is None:
                    break

                step_packets = pending.setdefault(packet.step, {})
                step_packets[packet.worker_id] = packet
                if len(step_packets) < num_workers:
                    continue

                completed_packets = pending.pop(packet.step)
                ordered = [completed_packets[wid] for wid in range(num_workers)]
                step_species = {
                    key: sum(item.species_counts[key] for item in ordered) for key in SPECIES_KEYS
                }
                step_vultures = sum(step_species.values())
                step_dirty = sum(item.contaminated_carcasses for item in ordered)
                step_deaths = sum(item.diclofenac_deaths for item in ordered)
                completed_steps_data[packet.step] = (
                    step_vultures,
                    step_species,
                    step_dirty,
                    step_deaths,
                )

                while next_step in completed_steps_data:
                    s_vultures, s_species, s_dirty, s_deaths = completed_steps_data.pop(next_step)
                    vultures_history.append(s_vultures)
                    for key in SPECIES_KEYS:
                        species_history[key].append(s_species[key])
                    total_deaths += s_deaths
                    last_contaminated = s_dirty
                    if csv_writer is not None:
                        csv_writer.writerow(
                            [
                                next_step,
                                s_vultures,
                                *(s_species[key] for key in SPECIES_KEYS),
                                s_dirty,
                                s_deaths,
                            ]
                        )
                    next_step += 1

        final_species = (
            {key: species_history[key][-1] for key in SPECIES_KEYS}
            if vultures_history
            else {key: 0.0 for key in SPECIES_KEYS}
        )
        summary = TelemetrySummary(
            vultures_history=vultures_history,
            species_history=species_history,
            final_species_totals=final_species,
            final_contaminated_carcasses=last_contaminated if next_step == total_steps else 0.0,
            total_diclofenac_deaths=total_deaths,
            completed_steps=next_step,
        )
        result_queue.put(summary)
    except Exception as exc:
        if abort_event is not None:
            abort_event.set()
        result_queue.put(exc)
