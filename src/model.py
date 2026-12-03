"""Parámetros y tipos compartidos entre la versión secuencial y la paralela."""

from dataclasses import dataclass


@dataclass(frozen=True)
class SimConfig:
    """Configuración base de la simulación espacial."""

    rows: int = 100
    cols: int = 100
    steps: int = 100
    seed: int = 42
    diclofenac_ban_step: int | None = None
    treatment_rate: float = 0.10


@dataclass
class SimResult:
    """Resumen de salida para comparar equivalencia y reportar métricas."""

    elapsed_seconds: float
    total_vultures: float
    total_cattle: float
    contaminated_carcasses: float
