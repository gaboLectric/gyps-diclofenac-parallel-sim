"""Compara los benchmarks de cada máquina en docs/resultados/*/ y genera la gráfica comparativa."""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

RESULTS = Path(__file__).resolve().parent.parent / "docs" / "resultados"
MACHINES = {"windows-i7": "Intel i7-7700HQ (4N/8H)", "macos-m1": "Apple M1 (4P+4E)"}


def load(name: str) -> list[dict[str, str]]:
    with (RESULTS / name / "benchmark.csv").open(encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["modo"].startswith("paralelo")]


def main() -> None:
    fig, (ax_t, ax_s) = plt.subplots(1, 2, figsize=(11, 4.5))
    for name, label in MACHINES.items():
        rows = load(name)
        n = [int(r["workers"]) for r in rows]
        ax_t.errorbar(n, [float(r["tiempo_promedio_s"]) for r in rows],
                      yerr=[float(r["desv_std_s"]) for r in rows], marker="o", capsize=3, label=label)
        ax_s.plot(n, [float(r["speedup"]) for r in rows], marker="o", label=label)
    ax_s.plot([1, 2, 4, 8], [1, 2, 4, 8], "k--", label="Ideal")
    ax_t.set(title="Tiempo vs. procesos", xlabel="Procesos", ylabel="Tiempo promedio (s)", xticks=[1, 2, 4, 8])
    ax_s.set(title="Speedup vs. procesos", xlabel="Procesos", ylabel="Speedup", xticks=[1, 2, 4, 8])
    for ax in (ax_t, ax_s):
        ax.grid(True, alpha=0.3)
        ax.legend()
    fig.tight_layout()
    out = RESULTS / "comparacion_maquinas.png"
    fig.savefig(out, dpi=150)
    print(f"Gráfica guardada en {out}")


if __name__ == "__main__":
    main()
