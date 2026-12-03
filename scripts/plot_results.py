"""Genera las gráficas de Tiempo, Speedup y Dinámica Poblacional en results/."""

from __future__ import annotations

import csv
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
except ImportError:
    raise SystemExit("Falta matplotlib. Instálalo con: pip install -r requirements.txt")

from src.model import SPECIES

CSV_PATH = ROOT / "results" / "benchmark.csv"
ECO_CSV_PATH = ROOT / "results" / "population_dynamics.csv"
OUT_DIR = ROOT / "results"


def plot_benchmark(csv_path: Path, out_dir: Path) -> None:
    workers: list[int] = []
    times: list[float] = []
    stds: list[float] = []
    speedups: list[float] = []
    efficiencies: list[float] = []
    seq_time: float | None = None

    with csv_path.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["modo"] == "secuencial":
                seq_time = float(row["tiempo_promedio_s"])
            elif row["modo"].startswith("paralelo"):
                workers.append(int(row["workers"]))
                times.append(float(row["tiempo_promedio_s"]))
                stds.append(float(row["desv_std_s"]))
                speedups.append(float(row["speedup"]))
                efficiencies.append(float(row["eficiencia_pct"]))

    # Gráfica 1: Tiempo vs. Procesos (con referencia secuencial y barras de error)
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.errorbar(workers, times, yerr=stds, marker="o", capsize=4, linewidth=2, label="Paralelo")
    if seq_time is not None:
        ax.axhline(
            seq_time,
            color="tab:red",
            linestyle="--",
            linewidth=1.5,
            label=f"Secuencial base ({seq_time:.2f} s)",
        )
    ax.set_title("Tiempo de ejecución vs. Número de procesos")
    ax.set_xlabel("Procesos")
    ax.set_ylabel("Tiempo promedio (s)")
    ax.set_xticks(workers)
    ax.grid(True, linestyle=":", alpha=0.7)
    ax.legend()
    fig.savefig(out_dir / "tiempo_vs_procesos.png", dpi=150, bbox_inches="tight")
    plt.close(fig)

    # Gráfica 2: Speedup Real vs. Ideal
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(workers, speedups, marker="o", linewidth=2, label="Speedup real")
    ax.plot(workers, workers, linestyle="--", color="gray", label="Speedup ideal (y = x)")
    for w, s, eff in zip(workers, speedups, efficiencies):
        offset = (14, -14) if w <= 2 else (0, 10)
        ax.annotate(
            f"{s:.2f}x\n({eff:.0f}%)",
            (w, s),
            textcoords="offset points",
            xytext=offset,
            ha="center",
            fontsize=8,
        )
    ax.set_ylim(0, max(workers) * 1.05)
    ax.set_title("Speedup Real vs. Speedup Ideal")
    ax.set_xlabel("Procesos")
    ax.set_ylabel("Speedup S(N)")
    ax.set_xticks(workers)
    ax.grid(True, linestyle=":", alpha=0.7)
    ax.legend()
    fig.savefig(out_dir / "speedup.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_ecology(eco_csv_path: Path, out_dir: Path) -> None:
    steps: list[int] = []
    sin_total: list[float] = []
    con_total: list[float] = []
    sin_species: dict[str, list[float]] = {sp.key: [] for sp in SPECIES}
    con_species: dict[str, list[float]] = {sp.key: [] for sp in SPECIES}
    ban_step: int | None = None

    with eco_csv_path.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            steps.append(int(row["paso"]))
            if ban_step is None:
                ban_step = int(row["ban_step"])
            sin_total.append(float(row["sin_ban_total"]))
            con_total.append(float(row["con_ban_total"]))
            for sp in SPECIES:
                sin_species[sp.key].append(float(row[f"sin_ban_{sp.key}"]))
                con_species[sp.key].append(float(row[f"con_ban_{sp.key}"]))

    fig, (ax_tot, ax_sp) = plt.subplots(1, 2, figsize=(12, 5))

    ax_tot.plot(steps, sin_total, color="tab:red", linewidth=2, label="Sin prohibición (diclofenaco)")
    ax_tot.plot(
        steps,
        con_total,
        color="tab:green",
        linewidth=2,
        label="Con prohibición / meloxicam",
    )
    if ban_step is not None:
        ax_tot.axvline(
            ban_step,
            color="black",
            linestyle=":",
            linewidth=1.3,
            label=f"Prohibición (paso {ban_step})",
        )
    ax_tot.set_title("Población total de buitres Gyps")
    ax_tot.set_xlabel("Paso de simulación")
    ax_tot.set_ylabel("Individuos totales")
    ax_tot.grid(True, linestyle=":", alpha=0.7)
    ax_tot.legend()

    colors = ("tab:blue", "tab:orange", "tab:purple")
    for sp, color in zip(SPECIES, colors):
        ax_sp.plot(
            steps,
            con_species[sp.key],
            color=color,
            linewidth=2,
            label=f"{sp.scientific_name} (con prohibición)",
        )
        ax_sp.plot(
            steps,
            sin_species[sp.key],
            color=color,
            linestyle="--",
            linewidth=1.5,
            alpha=0.8,
            label=f"{sp.scientific_name} (sin prohibición)",
        )
    if ban_step is not None:
        ax_sp.axvline(ban_step, color="black", linestyle=":", linewidth=1.3)
    ax_sp.set_title("Dinámica por especie (con vs. sin regulación)")
    ax_sp.set_xlabel("Paso de simulación")
    ax_sp.set_ylabel("Individuos por especie")
    ax_sp.grid(True, linestyle=":", alpha=0.7)
    ax_sp.legend(fontsize=8)

    fig.tight_layout()
    fig.savefig(out_dir / "dinamica_poblacional.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    if not CSV_PATH.exists():
        raise SystemExit(f"No existe {CSV_PATH}. Ejecuta primero: python scripts/benchmark.py")

    plot_benchmark(CSV_PATH, OUT_DIR)
    if ECO_CSV_PATH.exists():
        plot_ecology(ECO_CSV_PATH, OUT_DIR)
    else:
        print(f"Aviso: no existe {ECO_CSV_PATH}; se omitió dinamica_poblacional.png")

    print(f"Gráficas guardadas en {OUT_DIR}")


if __name__ == "__main__":
    main()
