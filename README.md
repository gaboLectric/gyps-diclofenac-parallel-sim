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
    ├── benchmark.py          # Mide secuencial y 1, 2, 4, 8 procesos -> results/benchmark.csv y dinámica ecológica
    └── plot_results.py       # Genera tiempo_vs_procesos.png, speedup.png y dinamica_poblacional.png
```

## Ejecución

Ejecutar desde la raíz del repositorio:

```bash
# Flujo completo automatizado (Windows / Linux-macOS)
build_and_run.bat
./build_and_run.sh

# Versión secuencial
python -m src.secuencial.main --rows 100 --cols 100 --steps 100 --seed 42

# Versión paralela (ej. 8 procesos, opcionalmente exportando telemetría por paso)
python -m src.paralelo.main --rows 100 --cols 100 --steps 100 --seed 42 --workers 8 --telemetry-csv results/telemetry.csv

# Pruebas unitarias y de equivalencia
python -m unittest discover -s tests -v

# Benchmark (secuencial vs. 1, 2, 4 y 8 procesos + dinámica ecológica)
python scripts/benchmark.py --rows 100 --cols 100 --steps 100 --runs 3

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
- **Benchmarks y gráficas generadas** (`100x100`, `100` pasos, `--seed 42`, promedio de 3 corridas en Windows 11, CPU `Intel64 Family 6 Model 158 Stepping 9`, 8 núcleos lógicos, Python 3.14.5):

| Modo | Procesos | Tiempo promedio (s) | Desv. Est. (s) | Speedup | Eficiencia |
| --- | --- | --- | --- | --- | --- |
| `secuencial` | 1 | 3.493028 | 0.268234 | 1.00x | 100.0% |
| `paralelo_1` | 1 | 6.137453 | 0.501765 | 0.57x | 56.9% |
| `paralelo_2` | 2 | 2.289741 | 0.164892 | 1.53x | 76.3% |
| `paralelo_4` | 4 | 1.831039 | 0.130739 | 1.91x | 47.7% |
| `paralelo_8` | 8 | 2.045500 | 0.055123 | 1.71x | 21.3% |

- Resultado ecológico de referencia (`100x100`, `100` pasos, `--seed 42`): sin prohibición quedan `1,221.0` buitres (`G.bengalensis=548.7`, `G.indicus=416.9`, `G.tenuirostris=255.3`); con `--ban-step 20`, se recuperan a `122,783.5` (`G.bengalensis=67,590.0`, `G.indicus=36,853.6`, `G.tenuirostris=18,339.8`).
- Gráficas generadas en `results/`: `tiempo_vs_procesos.png`, `speedup.png` y `dinamica_poblacional.png`.

## Qué sigue

- Redacción del **Documento Técnico PDF** (20% de la calificación).
- Diseño de diapositivas y ensayos para la **Presentación oral y demostración en vivo** (10% de la calificación).

## Arquitectura paralela

La grilla se divide en franjas de filas, una por proceso (`multiprocessing`). Todos leen el paso `t` y escriben en un búfer separado (doble búfer), eliminando condiciones de carrera entre celdas sin cerrojos en el bucle interno. Una `Barrier` sincroniza el intercambio de bordes y búferes al cierre de cada paso. Cada worker envía sus métricas por paso a una `Queue` acotada que agrega un proceso consumidor dedicado (Productor-Consumidor), produciendo exactamente los mismos resultados numéricos que la versión secuencial con la misma semilla.
