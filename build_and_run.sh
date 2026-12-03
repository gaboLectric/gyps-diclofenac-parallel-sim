#!/usr/bin/env bash
set -euo pipefail

if command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="python3"
else
  PYTHON_BIN="python"
fi

echo "=== 1/4 Pruebas de equivalencia y modelo ==="
"$PYTHON_BIN" -m unittest discover -s tests -v

echo ""
echo "=== 2/4 Demo comparativa: Secuencial vs Paralelo (8 procesos) ==="
"$PYTHON_BIN" -m src.secuencial.main --rows 150 --cols 150 --steps 100 --seed 42
"$PYTHON_BIN" -m src.paralelo.main --rows 150 --cols 150 --steps 100 --seed 42 --workers 8

echo ""
echo "=== 3/4 Benchmark completo (1, 2, 4 y 8 procesos) ==="
"$PYTHON_BIN" scripts/benchmark.py --rows 150 --cols 150 --steps 100 --runs 3

echo ""
echo "=== 4/4 Generación de gráficas ==="
"$PYTHON_BIN" scripts/plot_results.py

echo ""
echo "Flujo completado exitosamente. Resultados en results/"
