"""Genera gráficas de Tiempo y Speedup a partir de results/benchmark.csv."""

import csv
from pathlib import Path

try:
    import matplotlib.pyplot as plt
except ImportError:
    raise SystemExit("Falta matplotlib. Instálalo con: pip install -r requirements.txt")

ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "results" / "benchmark.csv"
OUT_DIR = ROOT / "results"


def main() -> None:
    if not CSV_PATH.exists():
        raise SystemExit(f"No existe {CSV_PATH}. Ejecuta primero: python3 scripts/benchmark.py")

    workers, times, speedups = [], [], []
    with CSV_PATH.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["modo"].startswith("paralelo"):
                workers.append(int(row["workers"]))
                times.append(float(row["tiempo_promedio_s"]))
                speedups.append(float(row["speedup"]))

    # Gráfica 1: Tiempo vs. Procesos
    plt.figure()
    plt.plot(workers, times, marker="o")
    plt.title("Tiempo de ejecución vs. Número de procesos")
    plt.xlabel("Procesos")
    plt.ylabel("Tiempo promedio (s)")
    plt.grid(True)
    plt.savefig(OUT_DIR / "tiempo_vs_procesos.png", dpi=150, bbox_inches="tight")

    # Gráfica 2: Speedup Real vs. Ideal
    plt.figure()
    plt.plot(workers, speedups, marker="o", label="Speedup real")
    plt.plot(workers, workers, linestyle="--", label="Speedup ideal")
    plt.title("Speedup Real vs. Ideal")
    plt.xlabel("Procesos")
    plt.ylabel("Speedup")
    plt.legend()
    plt.grid(True)
    plt.savefig(OUT_DIR / "speedup.png", dpi=150, bbox_inches="tight")

    print(f"Gráficas guardadas en {OUT_DIR}")


if __name__ == "__main__":
    main()
