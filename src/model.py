"""Modelo ecológico compartido por la versión secuencial y la paralela.

Cada celda de la grilla tiene:
  cattle:         ganado (fijo, se repone solo)
  C:              carroña limpia
  D:              carroña contaminada con diclofenaco
  V_bengalensis:  buitre dorsiblanco bengalí (Gyps bengalensis)
  V_indicus:      buitre indio (Gyps indicus)
  V_tenuirostris: buitre picofino (Gyps tenuirostris)

Cada paso t lee la grilla `old` y escribe `new` (doble búfer). La grilla es
toroidal (los bordes se conectan), así cada celda siempre tiene 8 vecinos.
"""

import random
from dataclasses import dataclass, field

# Parámetros ambientales compartidos (valores ilustrativos, ajustables)
CATTLE_DEATH_RATE = 0.01   # fracción del ganado que muere por paso y se vuelve carroña
CARRION_DECAY = 0.10       # fracción de carroña que se degrada por paso


@dataclass(frozen=True)
class SpeciesParams:
    """Parámetros ecológicos específicos para una especie del género Gyps."""

    key: str
    scientific_name: str
    common_name: str
    init_min: float
    init_max: float
    appetite: float
    lethality: float
    birth_rate: float
    carrying_capacity: float
    dispersion: float


SPECIES: tuple[SpeciesParams, ...] = (
    SpeciesParams(
        key="V_bengalensis",
        scientific_name="Gyps bengalensis",
        common_name="Buitre dorsiblanco bengalí",
        init_min=4.0,
        init_max=12.0,
        appetite=0.45,
        lethality=0.85,
        birth_rate=0.025,
        carrying_capacity=12.0,
        dispersion=0.25,
    ),
    SpeciesParams(
        key="V_indicus",
        scientific_name="Gyps indicus",
        common_name="Buitre indio",
        init_min=2.0,
        init_max=7.0,
        appetite=0.50,
        lethality=0.72,
        birth_rate=0.020,
        carrying_capacity=7.0,
        dispersion=0.18,
    ),
    SpeciesParams(
        key="V_tenuirostris",
        scientific_name="Gyps tenuirostris",
        common_name="Buitre picofino",
        init_min=1.0,
        init_max=4.0,
        appetite=0.50,
        lethality=0.65,
        birth_rate=0.015,
        carrying_capacity=4.0,
        dispersion=0.15,
    ),
)

SPECIES_KEYS: tuple[str, ...] = tuple(sp.key for sp in SPECIES)
STATE_KEYS: tuple[str, ...] = (*SPECIES_KEYS, "C", "D")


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
    species_totals: dict[str, float] = field(default_factory=dict)
    species_history: dict[str, list[float]] = field(default_factory=dict)
    diclofenac_deaths: float = 0.0  # mortalidad acumulada por gota visceral


def init_grid(config: SimConfig):
    """Crea (cattle, state) con valores aleatorios reproducibles según config.seed."""
    rng = random.Random(config.seed)
    r, c = config.rows, config.cols
    cattle = [[rng.uniform(50, 150) for _ in range(c)] for _ in range(r)]
    state = {
        sp.key: [[rng.uniform(sp.init_min, sp.init_max) for _ in range(c)] for _ in range(r)]
        for sp in SPECIES
    }
    state["C"] = [[0.0] * c for _ in range(r)]
    state["D"] = [[0.0] * c for _ in range(r)]
    return cattle, state


def new_state(config: SimConfig):
    """Grilla vacía para escribir el siguiente paso."""
    return {k: [[0.0] * config.cols for _ in range(config.rows)] for k in STATE_KEYS}


def species_totals(state) -> dict[str, float]:
    """Calcula la población total actual por cada especie de buitre."""
    return {key: sum(map(sum, state[key])) for key in SPECIES_KEYS}


def format_species_summary(totals: dict[str, float]) -> str:
    """Formatea en una línea el desglose poblacional por especie para salida CLI."""
    return " ".join(
        f"{sp.scientific_name.replace('Gyps ', 'G.')}={totals.get(sp.key, 0.0):.1f}"
        for sp in SPECIES
    )


def step_rows(cattle, old, new, config: SimConfig, t: int, r0: int, r1: int) -> float:
    """Calcula el paso t+1 solo para las filas [r0, r1). Lee `old`, escribe `new`.

    Retorna las muertes acumuladas por diclofenaco (gota visceral) en esta franja.
    La versión paralela llamará esta misma función con una franja por worker.
    """
    treated = config.treatment_rate
    if config.diclofenac_ban_step is not None and t >= config.diclofenac_ban_step:
        treated = 0.0

    rows, cols = config.rows, config.cols
    old_C, old_D = old["C"], old["D"]
    new_C, new_D = new["C"], new["D"]
    species_layers = [(sp, old[sp.key], new[sp.key]) for sp in SPECIES]
    j_neighbors = [((j - 1) % cols, (j + 1) % cols) for j in range(cols)]
    total_deaths = 0.0

    for i in range(r0, r1):
        r_prev = (i - 1) % rows
        r_next = (i + 1) % rows
        cattle_row = cattle[i]
        old_C_row, old_D_row = old_C[i], old_D[i]
        new_C_row, new_D_row = new_C[i], new_D[i]
        sp_rows = [
            (sp, o_sp[r_prev], o_sp[i], o_sp[r_next], n_sp[i])
            for sp, o_sp, n_sp in species_layers
        ]

        for j in range(cols):
            clean, dirty = old_C_row[j], old_D_row[j]

            # 1. Muere ganado -> nueva carroña (limpia o contaminada)
            carcasses = cattle_row[j] * CATTLE_DEATH_RATE
            clean += carcasses * (1.0 - treated)
            dirty += carcasses * treated

            # 2. Las 3 especies compiten por la carroña; se determina fracción tóxica
            total = clean + dirty
            total_demand = 0.0
            for sp, _, o_curr, _, _ in sp_rows:
                total_demand += o_curr[j] * sp.appetite
            eaten = min(total, total_demand)
            dirty_share = dirty / total if total > 0.0 else 0.0

            if total > 0.0:
                clean = max(0.0, clean - eaten * (clean / total))
                dirty = max(0.0, dirty - eaten * dirty_share)

            # 3. Degradación de carroña restante
            new_C_row[j] = clean * (1.0 - CARRION_DECAY)
            new_D_row[j] = dirty * (1.0 - CARRION_DECAY)

            # 4. Mortalidad por diclofenaco, natalidad logística y dispersión toroidal
            j_prev, j_next = j_neighbors[j]
            for sp, o_prev, o_curr, o_next, n_curr in sp_rows:
                v = o_curr[j]
                deaths = v * sp.lethality * dirty_share
                total_deaths += deaths
                v -= deaths
                v += v * sp.birth_rate * (1.0 - v / sp.carrying_capacity)
                if v < 0.0:
                    v = 0.0

                neighbors = (
                    o_prev[j_prev] + o_prev[j] + o_prev[j_next]
                    + o_curr[j_prev] + o_curr[j_next]
                    + o_next[j_prev] + o_next[j] + o_next[j_next]
                )
                n_curr[j] = v * (1.0 - sp.dispersion) + sp.dispersion * neighbors / 8.0

    return total_deaths
