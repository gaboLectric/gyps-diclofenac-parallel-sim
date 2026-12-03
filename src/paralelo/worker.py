"""Worker paralelo con descomposición de dominio, barrera, doble búfer y lock."""

from __future__ import annotations

from array import array
import queue
import threading

from src.model import SPECIES_KEYS, STATE_KEYS, SimConfig, step_rows
from src.paralelo.shared_grid import SharedGridBuffers, SharedGridSpec
from src.paralelo.telemetry import StepTelemetry


def worker_loop(
    worker_id: int,
    r0: int,
    r1: int,
    spec: SharedGridSpec,
    config: SimConfig,
    barrier,
    telemetry_queue,
    deaths_lock,
    shared_total_deaths,
    abort_event,
) -> None:
    """Procesa la franja de filas [r0, r1) durante `config.steps` pasos."""
    rows, cols = config.rows, config.cols
    border_rows = (r0,) if r0 == r1 - 1 else (r0, r1 - 1)
    halo_rows = tuple(
        dict.fromkeys(r for r in ((r0 - 1) % rows, r1 % rows) if not (r0 <= r < r1))
    )

    try:
        with SharedGridBuffers.attach(spec) as grid:
            local_cattle: list[list[float]] = [[] for _ in range(rows)]
            for i in range(r0, r1):
                local_cattle[i] = grid.cattle[i].tolist()

            local_old: dict[str, list[list[float]]] = {
                key: [[] for _ in range(rows)] for key in STATE_KEYS
            }
            for key in STATE_KEYS:
                src_layer = grid.buf_a[key]
                dst_layer = local_old[key]
                for i in range(r0, r1):
                    dst_layer[i] = src_layer[i].tolist()
            if halo_rows:
                for sp_key in SPECIES_KEYS:
                    src_layer = grid.buf_a[sp_key]
                    dst_layer = local_old[sp_key]
                    for hr in halo_rows:
                        dst_layer[hr] = src_layer[hr].tolist()

            local_new: dict[str, list[list[float]]] = {
                key: [[0.0] * cols if r0 <= i < r1 else [] for i in range(rows)]
                for key in STATE_KEYS
            }

            old_shm = grid.buf_a
            new_shm = grid.buf_b
            local_deaths = 0.0

            for t in range(config.steps):
                if abort_event.is_set():
                    return

                deaths = step_rows(local_cattle, local_old, local_new, config, t, r0, r1)
                local_deaths += deaths

                if halo_rows:
                    for sp_key in SPECIES_KEYS:
                        src_layer = local_new[sp_key]
                        dst_layer = new_shm[sp_key]
                        for br in border_rows:
                            dst_layer[br][:] = array("d", src_layer[br])

                barrier.wait()

                local_old, local_new = local_new, local_old
                old_shm, new_shm = new_shm, old_shm

                if halo_rows and t + 1 < config.steps:
                    for sp_key in SPECIES_KEYS:
                        src_layer = old_shm[sp_key]
                        dst_layer = local_old[sp_key]
                        for hr in halo_rows:
                            dst_layer[hr] = src_layer[hr].tolist()

                if abort_event.is_set():
                    return

                sp_counts = {
                    sp_key: sum(sum(local_old[sp_key][i]) for i in range(r0, r1))
                    for sp_key in SPECIES_KEYS
                }
                strip_dirty = sum(sum(local_old["D"][i]) for i in range(r0, r1))
                packet = StepTelemetry(
                    step=t,
                    worker_id=worker_id,
                    species_counts=sp_counts,
                    contaminated_carcasses=strip_dirty,
                    diclofenac_deaths=deaths,
                )
                while not abort_event.is_set():
                    try:
                        telemetry_queue.put(packet, timeout=0.5)
                        break
                    except queue.Full:
                        continue

        # Exclusión mutua fuera del bucle espacial (sin contención ni cerrojos anidados)
        with deaths_lock:
            shared_total_deaths.value += local_deaths
    except threading.BrokenBarrierError:
        if not abort_event.is_set():
            abort_event.set()
            raise
    except Exception:
        abort_event.set()
        try:
            barrier.abort()
        except Exception:
            pass
        raise
