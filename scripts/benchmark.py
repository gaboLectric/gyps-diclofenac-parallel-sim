"""Ejecuta benchmarks (secuencial vs. 1, 2, 4 y 8 procesos) y dinámica ecológica."""

from __future__ import annotations

import argparse
import csv
import os
from pathlib import Path
import platform
import statistics
import sys

# Permite ejecutar `python scripts/benchmark.py` desde la raíz
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.model import SPECIES_KEYS, SimConfig
from src.paralelo.main import run_parallel
from src.secuencial.main import run_sequential


def _get_windows_physical_cores() -> str:
    """Obtiene el número de núcleos físicos usando GetLogicalProcessorInformationEx."""
    import ctypes
    import ctypes.wintypes

    kernel32 = ctypes.windll.kernel32
    length = ctypes.wintypes.DWORD(0)
    kernel32.GetLogicalProcessorInformationEx(0, None, ctypes.byref(length))
    if length.value == 0:
        return "Desconocido"

    buf = (ctypes.c_ubyte * length.value)()
    if not kernel32.GetLogicalProcessorInformationEx(0, buf, ctypes.byref(length)):
        return "Desconocido"

    cores = 0
    offset = 0
    while offset + 8 <= length.value:
        size = int.from_bytes(bytes(buf[offset + 4 : offset + 8]), "little")
        if size == 0:
            break
        cores += 1
        offset += size
    return str(cores) if cores > 0 else "Desconocido"


def get_hardware_info() -> dict[str, str]:
    """Recopila especificaciones reales del equipo de pruebas usando librería estándar."""
    processor = platform.processor() or "Desconocido"
    physical_cores = "Desconocido"
    ram = "Desconocida"

    if sys.platform == "darwin":
        import subprocess

        def sysctl(name: str) -> str | None:
            out = subprocess.run(["sysctl", "-n", name], capture_output=True, text=True)
            return out.stdout.strip() if out.returncode == 0 and out.stdout.strip() else None

        processor = sysctl("machdep.cpu.brand_string") or processor
        physical_cores = sysctl("hw.physicalcpu") or physical_cores
        mem = sysctl("hw.memsize")
        if mem:
            ram = f"{int(mem) / 1024**3:.1f} GB"

    if sys.platform == "win32":
        import ctypes
        import ctypes.wintypes
        import winreg

        try:
            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
            ) as key:
                processor = str(winreg.QueryValueEx(key, "ProcessorNameString")[0]).strip()
        except OSError:
            pass

        try:
            class _MemoryStatusEx(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.wintypes.DWORD),
                    ("dwMemoryLoad", ctypes.wintypes.DWORD),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            mem = _MemoryStatusEx()
            mem.dwLength = ctypes.sizeof(_MemoryStatusEx)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
                ram = f"{mem.ullTotalPhys / 1024**3:.1f} GB"
        except Exception:
            pass

        try:
            physical_cores = _get_windows_physical_cores()
        except Exception:
            pass

    return {
        "system": platform.platform(),
        "processor": processor,
        "physical_cores": physical_cores,
        "logical_cores": str(os.cpu_count() or "Desconocido"),
        "ram": ram,
        "python": platform.python_version(),
    }


def measure(fn, runs: int) -> tuple[float, float]:
    times = [fn().elapsed_seconds for _ in range(runs)]
    mean = statistics.mean(times)
    stdev = statistics.stdev(times) if len(times) > 1 else 0.0
    return mean, stdev


def export_population_dynamics(
    config: SimConfig,
    ban_step: int,
    output_path: Path,
) -> None:
    """Genera las curvas comparativas sin regulación vs. con prohibición del diclofenaco."""
    eco_workers = min(8, os.cpu_count() or 1)
    sin_ban_cfg = SimConfig(
        rows=config.rows,
        cols=config.cols,
        steps=config.steps,
        seed=config.seed,
        diclofenac_ban_step=None,
        treatment_rate=config.treatment_rate,
    )
    con_ban_cfg = SimConfig(
        rows=config.rows,
        cols=config.cols,
        steps=config.steps,
        seed=config.seed,
        diclofenac_ban_step=ban_step,
        treatment_rate=config.treatment_rate,
    )

    sin_ban = run_parallel(sin_ban_cfg, workers=eco_workers)
    con_ban = run_parallel(con_ban_cfg, workers=eco_workers)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    header = [
        "paso",
        "ban_step",
        "sin_ban_total",
        *(f"sin_ban_{k}" for k in SPECIES_KEYS),
        "con_ban_total",
        *(f"con_ban_{k}" for k in SPECIES_KEYS),
    ]
    with output_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        for t in range(config.steps):
            writer.writerow(
                [
                    t,
                    ban_step,
                    sin_ban.vultures_history[t],
                    *(sin_ban.species_history[k][t] for k in SPECIES_KEYS),
                    con_ban.vultures_history[t],
                    *(con_ban.species_history[k][t] for k in SPECIES_KEYS),
                ]
            )

    print(
        f"Dinámica ecológica guardada en {output_path} "
        f"(sin_ban={sin_ban.total_vultures:.1f}, con_ban@{ban_step}={con_ban.total_vultures:.1f})"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark secuencial vs. paralelo")
    parser.add_argument("--rows", type=int, default=150)
    parser.add_argument("--cols", type=int, default=150)
    parser.add_argument("--steps", type=int, default=100)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--ban-step", type=int, default=20)
    parser.add_argument("--no-warmup", action="store_true")
    parser.add_argument("--output", type=Path, default=ROOT / "results" / "benchmark.csv")
    parser.add_argument(
        "--ecology-output",
        type=Path,
        default=ROOT / "results" / "population_dynamics.csv",
    )
    parser.add_argument(
        "--hardware-output",
        type=Path,
        default=ROOT / "results" / "hardware_info.txt",
    )
    parser.add_argument("--skip-ecology", action="store_true")
    args = parser.parse_args()

    hw = get_hardware_info()
    hardware_lines = [
        "=== Entorno de ejecución ===",
        f"Sistema:        {hw['system']}",
        f"Procesador:     {hw['processor']}",
        f"Núcleos:        {hw['physical_cores']} físicos / {hw['logical_cores']} lógicos",
        f"Memoria RAM:    {hw['ram']}",
        f"Python:         {hw['python']}",
        f"Carga:          {args.rows}x{args.cols}, {args.steps} pasos, seed={args.seed}, runs={args.runs}",
    ]
    for line in hardware_lines:
        print(line)

    args.hardware_output.parent.mkdir(parents=True, exist_ok=True)
    args.hardware_output.write_text("\n".join(hardware_lines) + "\n", encoding="utf-8")

    if not args.no_warmup:
        run_parallel(SimConfig(rows=10, cols=10, steps=1, seed=args.seed), workers=1)

    config = SimConfig(rows=args.rows, cols=args.cols, steps=args.steps, seed=args.seed)
    rows_out = []

    seq_mean, seq_std = measure(lambda: run_sequential(config), args.runs)
    rows_out.append(("secuencial", 1, seq_mean, seq_std, 1.0, 100.0))

    for workers in (1, 2, 4, 8):
        mean, std = measure(lambda w=workers: run_parallel(config, workers=w), args.runs)
        speedup = (seq_mean / mean) if mean > 0 else 0.0
        efficiency = (speedup / workers) * 100.0
        rows_out.append((f"paralelo_{workers}", workers, mean, std, speedup, efficiency))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            ["modo", "workers", "tiempo_promedio_s", "desv_std_s", "speedup", "eficiencia_pct"]
        )
        writer.writerows(rows_out)

    print(f"\nResultados guardados en {args.output}")
    for row in rows_out:
        print(
            f"  {row[0]:<12} workers={row[1]}  t={row[2]:.6f}s ± {row[3]:.6f}s  "
            f"S={row[4]:.2f}x  E={row[5]:.1f}%"
        )

    if not args.skip_ecology:
        export_population_dynamics(config, args.ban_step, args.ecology_output)


if __name__ == "__main__":
    main()
