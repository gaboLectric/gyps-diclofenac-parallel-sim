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


## Modelo (resumen)

Grilla toroidal; cada celda guarda ganado, carroña limpia, carroña contaminada y las tres especies de buitres del género *Gyps* (*Gyps bengalensis*, *Gyps indicus* y *Gyps tenuirostris*), cada una con parámetros diferenciados (apetito, letalidad por diclofenaco, natalidad, capacidad de carga y dispersión). En cada paso:

1. Parte del ganado muere y se vuelve carroña (contaminada según `treatment_rate`).
2. Las tres especies compiten por la carroña disponible; mueren por gota visceral en proporción a la fracción contaminada y a su letalidad específica.
3. La carroña se degrada y cada especie crece logísticamente hasta su capacidad de carga.
4. Parte de cada población se reparte entre las 8 celdas vecinas.

Con `--ban-step N` se prohíbe el diclofenaco desde el paso N. Parámetros en `src/model.py`.
El paso `t+1` lee la grilla `t` y escribe otra (doble búfer), así `step_rows` se podrá repartir por franjas en la versión paralela.


## Lo ya realizado

- Estructura del repo y scripts de benchmark/gráficas (listos para leer secuencial y paralelo).
- Modelo ecológico de 3 especies y versión **secuencial** funcionando, con semilla reproducible y registro de mortalidad por diclofenaco.
- Pruebas: reproducibilidad con la misma semilla, la prohibición mejora las 3 especies, consistencia de totales y equivalencia secuencial-paralelo.
- Resultado de referencia (100x100, 100 pasos, `--seed 42`, ~4.1 s): sin prohibición quedan ~1,221.0 buitres (`G.bengalensis=548.7`, `G.indicus=416.9`, `G.tenuirostris=255.3`); con `--ban-step 20`, ~122,783.5 (`G.bengalensis=67590.0`, `G.indicus=36853.6`, `G.tenuirostris=18339.8`).

## Qué sigue

- Versión **paralela**: hoy `src/paralelo/main.py` solo llama a la secuencial. Falta repartir `step_rows` por franjas entre procesos.
- Medir secuencial vs. 1, 2, 4 y 8 procesos (speedup y eficiencia) y generar las gráficas.
- Documento PDF y presentación.

## Visión

La grilla se divide en franjas de filas, una por proceso (`multiprocessing`). Todos leen la grilla del paso `t` y escriben en otra (doble búfer), así no hay condiciones de carrera entre celdas. Una `Barrier` al final de cada paso evita que alguien avance antes de tiempo. Cada proceso manda métricas por paso a una `Queue` que consume un proceso aparte (productor-consumidor). El resultado paralelo debe ser idéntico al secuencial con la misma semilla; así se justifica el speedup medido.
