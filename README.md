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
    ├── plot_results.py       # Genera tiempo_vs_procesos.png, speedup.png y dinamica_poblacional.png
    └── compare_machines.py   # Compara docs/resultados/*/benchmark.csv de cada equipo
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


## Estado

- Modelo de 3 especies de *Gyps* y versión secuencial, con semilla reproducible.
- Versión paralela con `multiprocessing`: franjas de filas en memoria compartida con doble búfer, `Barrier` por paso, `Lock` para la mortalidad global y una `Queue` hacia un proceso de telemetría.
- 11 pruebas, incluida la equivalencia numérica secuencial-paralelo con 1, 2, 4 y 8 procesos.
- Benchmark y gráficas con `build_and_run.sh` (resultados en `results/`, que no se versiona). Los resultados de referencia de cada equipo (i7-7700HQ en Windows y Apple M1 en macOS) están en `docs/resultados/` y la tabla comparativa en `docs/Informe_Tecnico_Gyps_Paralelo.pdf`.

## Pendiente

- Capturas de ejecución y datos finales de portada del PDF.
- Presentación oral y demostración en vivo.

## Arquitectura paralela

La grilla se divide en franjas de filas, una por proceso (`multiprocessing`). Todos leen el paso `t` y escriben en un búfer separado (doble búfer), eliminando condiciones de carrera entre celdas sin cerrojos en el bucle interno. Una `Barrier` sincroniza el intercambio de bordes y búferes al cierre de cada paso. Cada worker envía sus métricas por paso a una `Queue` acotada que agrega un proceso consumidor dedicado (Productor-Consumidor), produciendo exactamente los mismos resultados numéricos que la versión secuencial con la misma semilla.
