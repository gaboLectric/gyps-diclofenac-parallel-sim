"""Gestión de grilla en memoria compartida con doble búfer y particionamiento por filas."""

from __future__ import annotations

from array import array
from dataclasses import dataclass
from multiprocessing.shared_memory import SharedMemory

from src.model import STATE_KEYS, SimConfig


@dataclass(frozen=True)
class SharedGridSpec:
    """Metadatos serializables para adjuntarse al bloque de memoria compartida."""

    shm_name: str
    rows: int
    cols: int


def slice_rows(rows: int, workers: int) -> list[tuple[int, int]]:
    """Divide `rows` filas en franjas contiguas [r0, r1) para hasta `workers` procesos."""
    if workers < 1:
        raise ValueError("workers debe ser >= 1")
    if rows <= 0:
        return []

    active = min(workers, rows)
    base, rem = divmod(rows, active)
    strips: list[tuple[int, int]] = []
    start = 0
    for idx in range(active):
        size = base + (1 if idx < rem else 0)
        strips.append((start, start + size))
        start += size
    return strips


class SharedGridBuffers:
    """Doble búfer de grilla en `multiprocessing.shared_memory.SharedMemory`.

    Layout plano en float64 ('d'):
      - Capa 0: `cattle`
      - Capas 1..N: `buf_a` (una capa por llave en `STATE_KEYS`)
      - Capas N+1..2N: `buf_b` (una capa por llave en `STATE_KEYS`)
    """

    def __init__(
        self,
        shm: SharedMemory,
        rows: int,
        cols: int,
        owner: bool,
    ) -> None:
        self._shm: SharedMemory | None = shm
        self._owner = owner
        self._closed = False
        self.spec = SharedGridSpec(shm_name=shm.name, rows=rows, cols=cols)
        self._flat_mv: memoryview | None = None
        self._row_views: list[memoryview] = []

        try:
            self._flat_mv = memoryview(shm.buf).cast("d")

            offset = 0
            self.cattle, offset = self._build_matrix_view(rows, cols, offset)
            self.buf_a: dict[str, list[memoryview]] = {}
            for key in STATE_KEYS:
                self.buf_a[key], offset = self._build_matrix_view(rows, cols, offset)
            self.buf_b: dict[str, list[memoryview]] = {}
            for key in STATE_KEYS:
                self.buf_b[key], offset = self._build_matrix_view(rows, cols, offset)
        except Exception:
            self.close()
            raise

    def _build_matrix_view(
        self, rows: int, cols: int, offset: int
    ) -> tuple[list[memoryview], int]:
        assert self._flat_mv is not None
        matrix: list[memoryview] = []
        for _ in range(rows):
            row_mv = self._flat_mv[offset : offset + cols]
            self._row_views.append(row_mv)
            matrix.append(row_mv)
            offset += cols
        return matrix, offset

    @classmethod
    def create(
        cls, config: SimConfig, cattle: list[list[float]], initial_state: dict[str, list[list[float]]]
    ) -> SharedGridBuffers:
        """Crea el bloque compartido y copia el estado inicial en `cattle` y `buf_a`."""
        total_doubles = (1 + 2 * len(STATE_KEYS)) * config.rows * config.cols
        nbytes = max(8, total_doubles * 8)
        shm = SharedMemory(create=True, size=nbytes)
        try:
            buffers = cls(shm=shm, rows=config.rows, cols=config.cols, owner=True)
        except Exception:
            shm.close()
            try:
                shm.unlink()
            except FileNotFoundError:
                pass
            raise

        try:
            for i in range(config.rows):
                buffers.cattle[i][:] = array("d", cattle[i])
            for key in STATE_KEYS:
                src_layer = initial_state[key]
                dst_layer = buffers.buf_a[key]
                for i in range(config.rows):
                    dst_layer[i][:] = array("d", src_layer[i])
        except Exception:
            buffers.unlink()
            raise

        return buffers

    @classmethod
    def attach(cls, spec: SharedGridSpec) -> SharedGridBuffers:
        """Adjunta un worker a un bloque de memoria compartida existente."""
        shm = SharedMemory(name=spec.shm_name, create=False)
        try:
            return cls(shm=shm, rows=spec.rows, cols=spec.cols, owner=False)
        except Exception:
            shm.close()
            raise

    def close(self) -> None:
        """Libera todas las vistas memoryview antes de cerrar el descriptor compartido."""
        if self._closed:
            return
        self._closed = True

        for mv in self._row_views:
            mv.release()
        self._row_views.clear()
        self.cattle = []
        self.buf_a = {}
        self.buf_b = {}

        if self._flat_mv is not None:
            self._flat_mv.release()
            self._flat_mv = None

        if self._shm is not None:
            self._shm.close()
            if not self._owner:
                self._shm = None

    def unlink(self) -> None:
        """Cierra las vistas y desvincula la memoria compartida si este proceso la creó."""
        self.close()
        if self._shm is not None:
            if self._owner:
                try:
                    self._shm.unlink()
                except FileNotFoundError:
                    pass
            self._shm = None

    def __enter__(self) -> SharedGridBuffers:
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        if self._owner:
            self.unlink()
        else:
            self.close()
