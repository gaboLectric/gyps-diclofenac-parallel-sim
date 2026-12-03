# Impacto del Diclofenaco en Buitres (*Gyps*)

Proyecto final de **Programación Paralela y Concurrente**.

Modela en una grilla espacial $N \times M$ el impacto del diclofenaco veterinario en poblaciones de buitres del género *Gyps*, comparando una implementación **secuencial** contra una **paralela** usando `multiprocessing` (para evitar el GIL de Python).

## Requisitos

- **Python 3.10+** (probado en Python 3.14.5)
- Librería estándar de Python (`multiprocessing`, `unittest`, `csv`) para la simulación y benchmarks
- Opcional para gráficas: `pip install -r requirements.txt` (`matplotlib`)

## Estructura del proyecto

```text
.
├── build_and_run.bat         # Automatización completa en Windows (tests, demo, benchmark, gráficas)
├── build_and_run.sh          # Automatización completa en Linux/macOS
├── src/
│   ├── model.py              # Configuración, especies Gyps y función step_rows compartida
│   ├── secuencial/
│   │   └── main.py           # Versión secuencial pura
│   └── paralelo/
│       ├── main.py           # Coordinador paralelo (descomposición de dominio + Productor-Consumidor)
│       ├── shared_grid.py    # Doble búfer en multiprocessing.shared_memory y particionamiento
│       ├── worker.py         # Bucle de worker por franja con Barrier, intercambio de halos y Lock
│       └── telemetry.py      # Proceso consumidor en Queue concurrente y exportación CSV
├── tests/
│   └── test_equivalence.py   # Pruebas del modelo y equivalencia numérica secuencial-paralelo
└── scripts/
    ├── benchmark.py          # Mide secuencial y 1, 2, 4, 8 procesos -> results/{benchmark.csv,population_dynamics.csv,hardware_info.txt}
    └── plot_results.py       # Genera tiempo_vs_procesos.png, speedup.png y dinamica_poblacional.png
```

## Ejecución

Ejecutar desde la raíz del repositorio:

```bash
# Flujo completo automatizado (Windows / Linux-macOS)
build_and_run.bat
./build_and_run.sh

# Versión secuencial
python -m src.secuencial.main --rows 150 --cols 150 --steps 100 --seed 42

# Versión paralela (ej. 4 procesos, opcionalmente exportando telemetría por paso)
python -m src.paralelo.main --rows 150 --cols 150 --steps 100 --seed 42 --workers 4 --telemetry-csv results/telemetry.csv

# Pruebas unitarias y de equivalencia
python -m unittest discover -s tests -v

# Benchmark (secuencial vs. 1, 2, 4 y 8 procesos + dinámica ecológica + hardware)
python scripts/benchmark.py --rows 150 --cols 150 --steps 100 --runs 5

# Gráficas (requiere matplotlib) -> results/{tiempo_vs_procesos,speedup,dinamica_poblacional}.png
python scripts/plot_results.py
```


## Modelo (resumen)

Grilla toroidal; cada celda guarda ganado, carroña limpia, carroña contaminada y las tres especies de buitres del género *Gyps* (*Gyps bengalensis*, *Gyps indicus* y *Gyps tenuirostris*), cada una con parámetros diferenciados (apetito, letalidad por diclofenaco, natalidad, capacidad de carga y dispersión). En cada paso:

1. Parte del ganado muere y se vuelve carroña (contaminada según `treatment_rate`).
2. Las tres especies compiten por la carroña disponible; mueren por gota visceral en proporción a la fracción contaminada y a su letalidad específica.
3. La carroña se degrada y cada especie crece logísticamente hasta su capacidad de carga.
4. Parte de cada población se reparte entre las 8 celdas vecinas.

Con `--ban-step N` se prohíbe el diclofenaco desde el paso N. Parámetros en `src/model.py`.
El paso `t+1` lee la grilla `t` y escribe otra (doble búfer), por lo que `step_rows` se reparte por franjas horizontales en la versión paralela.


## Lo ya realizado

- Modelo ecológico de 3 especies y versión **secuencial** funcionando, con semilla reproducible y registro de mortalidad por diclofenaco.
- **Motor paralelo** completo en `src/paralelo/` usando `multiprocessing` (para eludir el GIL):
  - **Descomposición de dominio** por franjas horizontales de filas sobre `SharedMemory` con doble búfer e intercambio de filas frontera (*halos*).
  - **Sincronización explícita** por paso con `Barrier` y acumulación global protegida con `Lock` + `Value` fuera del bucle interno.
  - **Pipeline Productor-Consumidor** mediante `Queue` acotada hacia un proceso dedicado de telemetría (con exportación opcional a CSV).
- **11 pruebas automatizadas** en `tests/test_equivalence.py`: reproducibilidad, efecto de prohibición en las 3 especies, consistencia de suma, filas no divisibles, `workers > rows`, `steps = 0`, exportación CSV y equivalencia numérica secuencial-paralelo para 1, 2, 4 y 8 procesos.
- **Benchmarks y gráficas generadas** (`150x150`, `100` pasos, `--seed 42`, promedio de 5 corridas con *warmup* en `Windows-11-10.0.26100-SP0`, `Intel(R) Core(TM) i7-7700HQ CPU @ 2.80GHz`, 4 núcleos físicos / 8 lógicos, `15.9 GB` RAM, Python `3.14.5`):

| Modo | Procesos | Tiempo promedio (s) | Desv. Est. (s) | Speedup | Eficiencia |
| --- | --- | --- | --- | --- | --- |
| `secuencial` | 1 | 7.363411 | 0.583201 | 1.00x | 100.0% |
| `paralelo_1` | 1 | 7.117530 | 0.308641 | 1.03x | 103.5% |
| `paralelo_2` | 2 | 3.854334 | 0.108677 | 1.91x | 95.5% |
| `paralelo_4` | 4 | 2.843005 | 0.100252 | 2.59x | 64.8% |
| `paralelo_8` | 8 | 3.380443 | 0.164038 | 2.18x | 27.2% |

- Resultado ecológico de referencia (`150x150`, `100` pasos, `--seed 42`): sin prohibición quedan `2,745.6` buitres (`G.bengalensis=1231.6`, `G.indicus=940.7`, `G.tenuirostris=573.2`); con `--ban-step 20`, se recuperan a `276,127.5` (`G.bengalensis=151852.4`, `G.indicus=83077.4`, `G.tenuirostris=41197.7`).
- Salidas generadas en `results/`: `benchmark.csv`, `population_dynamics.csv`, `hardware_info.txt`, `tiempo_vs_procesos.png`, `speedup.png` y `dinamica_poblacional.png`.

## Qué sigue

- Redacción del **Documento Técnico PDF** (20% de la calificación).
- Diseño de diapositivas y ensayos para la **Presentación oral y demostración en vivo** (10% de la calificación).

## Arquitectura paralela

La grilla se divide en franjas de filas, una por proceso (`multiprocessing`). Todos leen el paso `t` y escriben en un búfer separado (doble búfer), eliminando condiciones de carrera entre celdas sin cerrojos en el bucle interno. Una `Barrier` sincroniza el intercambio de bordes y búferes al cierre de cada paso. Cada worker envía sus métricas por paso a una `Queue` acotada que agrega un proceso consumidor dedicado (Productor-Consumidor), produciendo exactamente los mismos resultados numéricos que la versión secuencial con la misma semilla.
