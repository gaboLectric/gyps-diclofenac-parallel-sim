"""Modelo ecológico compartido por la versión secuencial y la paralela.

Cada celda de la grilla tiene:
  cattle: ganado (fijo, se repone solo)
  C:      carroña limpia
  D:      carroña contaminada con diclofenaco
  V:      buitres

Cada paso t lee la grilla `old` y escribe `new` (doble búfer). La grilla es
toroidal (los bordes se conectan), así cada celda siempre tiene 8 vecinos.
"""

import random
from dataclasses import dataclass, field

# Parámetros ecológicos (valores ilustrativos, ajustables)
CATTLE_DEATH_RATE = 0.01   # fracción del ganado que muere por paso y se vuelve carroña
CARRION_DECAY = 0.10       # fracción de carroña que se degrada por paso
APPETITE = 0.5             # carroña que come cada buitre por paso
LETHALITY = 0.8            # prob. de morir si toda la carroña ingerida está contaminada
BIRTH_RATE = 0.02          # natalidad de buitres
CARRYING_CAPACITY = 20.0   # buitres máximos por celda
DISPERSION = 0.2           # fracción de buitres que se reparte entre vecinos


@dataclass(frozen=True)
class SimConfig:
    rows: int = 100
    cols: int = 100
    steps: int = 100
    seed: int = 42
    diclofenac_ban_step: int | None = None  # paso desde el cual se prohíbe el diclofenaco
    treatment_rate: float = 0.10            # fracción del ganado tratado con diclofenaco


@dataclass
class SimResult:
    elapsed_seconds: float
    total_vultures: float
    total_cattle: float
    contaminated_carcasses: float
    vultures_history: list[float] = field(default_factory=list)  # buitres totales por paso


def init_grid(config: SimConfig):
    """Crea (cattle, state) con valores aleatorios reproducibles según config.seed."""
    rng = random.Random(config.seed)
    r, c = config.rows, config.cols
    cattle = [[rng.uniform(50, 150) for _ in range(c)] for _ in range(r)]
    V = [[rng.uniform(5, CARRYING_CAPACITY) for _ in range(c)] for _ in range(r)]
    state = {"V": V, "C": [[0.0] * c for _ in range(r)], "D": [[0.0] * c for _ in range(r)]}
    return cattle, state


def new_state(config: SimConfig):
    """Grilla vacía para escribir el siguiente paso."""
    return {k: [[0.0] * config.cols for _ in range(config.rows)] for k in ("V", "C", "D")}


def step_rows(cattle, old, new, config: SimConfig, t: int, r0: int, r1: int) -> None:
    """Calcula el paso t+1 solo para las filas [r0, r1). Lee `old`, escribe `new`.

    La versión paralela llamará esta misma función con una franja por worker.
    """
    treated = config.treatment_rate
    if config.diclofenac_ban_step is not None and t >= config.diclofenac_ban_step:
        treated = 0.0

    rows, cols = config.rows, config.cols
    for i in range(r0, r1):
        for j in range(cols):
            v, clean, dirty = old["V"][i][j], old["C"][i][j], old["D"][i][j]

            # 1. Muere ganado -> nueva carroña (limpia o contaminada)
            carcasses = cattle[i][j] * CATTLE_DEATH_RATE
            clean += carcasses * (1 - treated)
            dirty += carcasses * treated

            # 2. Los buitres comen carroña; mueren según qué tan contaminada está
            total = clean + dirty
            eaten = min(total, v * APPETITE)
            dirty_share = dirty / total if total > 0 else 0.0
            v -= v * LETHALITY * dirty_share
            if total > 0:
                clean -= eaten * (clean / total)
                dirty -= eaten * dirty_share

            # 3. Degradación de carroña y natalidad de buitres
            new["C"][i][j] = clean * (1 - CARRION_DECAY)
            new["D"][i][j] = dirty * (1 - CARRION_DECAY)
            v += v * BIRTH_RATE * (1 - v / CARRYING_CAPACITY)

            # 4. Dispersión: parte de los buitres se reparte entre los 8 vecinos
            neighbors = 0.0
            for di in (-1, 0, 1):
                for dj in (-1, 0, 1):
                    if di or dj:
                        neighbors += old["V"][(i + di) % rows][(j + dj) % cols]
            new["V"][i][j] = v * (1 - DISPERSION) + DISPERSION * neighbors / 8
