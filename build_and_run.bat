@echo off
setlocal

echo === 1/4 Pruebas de equivalencia y modelo ===
python -m unittest discover -s tests -v
if errorlevel 1 exit /b %errorlevel%

echo.
echo === 2/4 Demo comparativa: Secuencial vs Paralelo (8 procesos) ===
python -m src.secuencial.main --rows 150 --cols 150 --steps 100 --seed 42
if errorlevel 1 exit /b %errorlevel%
python -m src.paralelo.main --rows 150 --cols 150 --steps 100 --seed 42 --workers 8
if errorlevel 1 exit /b %errorlevel%

echo.
echo === 3/4 Benchmark completo (1, 2, 4 y 8 procesos) ===
python scripts/benchmark.py --rows 150 --cols 150 --steps 100 --runs 3
if errorlevel 1 exit /b %errorlevel%

echo.
echo === 4/4 Generacion de graficas ===
python scripts/plot_results.py
if errorlevel 1 exit /b %errorlevel%

echo.
echo Flujo completado exitosamente. Resultados en results\
