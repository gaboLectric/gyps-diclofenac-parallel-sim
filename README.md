# Impacto del Diclofenaco en Buitres (*Gyps*)

Proyecto final de **Programación Paralela y Concurrente**.

Modela en una grilla espacial $N \times M$ el impacto del diclofenaco veterinario en poblaciones de buitres del género *Gyps*, comparando una implementación **secuencial** contra una **paralela** usando `multiprocessing` (para evitar el GIL de Python).

## Requisitos

- **Python 3.10+** (probado en Python 3.14)
- Librería estándar de Python (`multiprocessing`, `unittest`, `csv`) para la simulación y benchmarks
- Opcional para gráficas: `pip install -r requirements.txt` (`matplotlib`)

## Estructura del proyecto

```text
.
├── src/
│   ├── model.py              # Configuración y parámetros compartidos
│   ├── secuencial/
│   │   └── main.py           # Versión secuencial
│   └── paralelo/
│       └── main.py           # Versión paralela con multiprocessing
├── tests/
│   └── test_equivalence.py   # Verifica que secuencial y paralelo den el mismo resultado
└── scripts/
    ├── benchmark.py          # Mide secuencial y 1, 2, 4, 8 procesos -> results/benchmark.csv
    └── plot_results.py       # Genera gráficas de tiempo y speedup
```

## Ejecución

Ejecutar desde la raíz del repositorio:

```bash
# Versión secuencial
python3 -m src.secuencial.main --rows 100 --cols 100 --steps 50 --seed 42

# Versión paralela (ej. 4 procesos)
python3 -m src.paralelo.main --rows 100 --cols 100 --steps 50 --seed 42 --workers 4

# Pruebas de equivalencia
python3 -m unittest discover -s tests -v

# Benchmark (secuencial vs. 1, 2, 4 y 8 procesos)
python3 scripts/benchmark.py --rows 100 --cols 100 --steps 50 --runs 3

# Gráficas (requiere matplotlib)
python3 scripts/plot_results.py
```

