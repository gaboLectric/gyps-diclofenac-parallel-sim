"""Genera el Documento Técnico PDF del proyecto (Entregable 1 — 20%).

Lee las métricas reales de `results/` y fragmentos de `src/paralelo/`,
arma un documento HTML/CSS académico con diagramas SVG y gráficas embebidas,
y lo compila a `docs/Informe_Tecnico_Gyps_Paralelo.pdf` mediante Edge/Chrome headless.
"""

from __future__ import annotations

import argparse
import base64
import csv
import html
import re
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT / "results"
DOCS_DIR = ROOT / "docs"
ASSETS_DIR = DOCS_DIR / "assets"
MACHINES_DIR = DOCS_DIR / "resultados"
DEFAULT_PDF = DOCS_DIR / "Informe_Tecnico_Gyps_Paralelo.pdf"

# =============================================================================
# Configuración editable de portada (actualiza los códigos cuando estén listos)
# =============================================================================
PROJECT_TITLE = "Simulación Paralela del Impacto del Diclofenaco en Buitres Gyps"
COURSE_NAME = "Programación Paralela y Concurrente"
PROFESSOR_NAME = "Zeus Gutiérrez Cobián"
INSTITUTION_NAME = "Universidad de Guadalajara"
CENTER_NAME = "Centro Universitario de Ciencias Exactas e Ingenierías (CUCEI)"
DELIVERY_DATE = "4 de Diciembre de 2026"
MEMBERS: list[tuple[str, str, str]] = [
    ("Rogelio Valdez Cuevas", "219468684", "Modelo de 3 especies, motor paralelo, pruebas y benchmark"),
    ("Gabriel Isaí Alcaraz Suarez", "219417867", "Arquitectura inicial, modelo ecológico y versión secuencial"),
    ("Erick Saúl Padilla Franco", "219518302", "Documentación técnica, análisis y presentación oral"),
]

CLI_CAPTURE_TEXT = """$ python -m unittest discover -s tests -v
...
Ran 11 tests in 7.462s

OK

$ python -m src.secuencial.main --rows 150 --cols 150 --steps 100 --seed 42
[Secuencial] grilla=150x150 pasos=100 tiempo=9.5943s buitres=2745.6 (G.bengalensis=1231.6 G.indicus=940.7 G.tenuirostris=573.2)

$ python -m src.paralelo.main --rows 150 --cols 150 --steps 100 --seed 42 --workers 4
[Paralelo x4] grilla=150x150 pasos=100 tiempo=3.6179s buitres=2745.6 (G.bengalensis=1231.6 G.indicus=940.7 G.tenuirostris=573.2)

$ python -m src.paralelo.main --rows 150 --cols 150 --steps 100 --seed 42 --workers 8
[Paralelo x8] grilla=150x150 pasos=100 tiempo=3.6813s buitres=2745.6 (G.bengalensis=1231.6 G.indicus=940.7 G.tenuirostris=573.2)

$ python scripts/benchmark.py --rows 150 --cols 150 --steps 100 --runs 5
=== Entorno de ejecución ===
Sistema:        Windows-11-10.0.26100-SP0
Procesador:     Intel(R) Core(TM) i7-7700HQ CPU @ 2.80GHz
Núcleos:        4 físicos / 8 lógicos
Memoria RAM:    15.9 GB
Python:         3.14.5
Carga:          150x150, 100 pasos, seed=42, runs=5

Resultados guardados en ...\\results\\benchmark.csv
  secuencial   workers=1  t=7.363411s ± 0.583201s  S=1.00x  E=100.0%
  paralelo_1   workers=1  t=7.117530s ± 0.308641s  S=1.03x  E=103.5%
  paralelo_2   workers=2  t=3.854334s ± 0.108677s  S=1.91x  E=95.5%
  paralelo_4   workers=4  t=2.843005s ± 0.100252s  S=2.59x  E=64.8%
  paralelo_8   workers=8  t=3.380443s ± 0.164038s  S=2.18x  E=27.2%
Dinámica ecológica guardada en ...\\results\\population_dynamics.csv (sin_ban=2745.6, con_ban@20=276127.5)"""


CLI_CAPTURE_MAC_TEXT = """$ python -m unittest discover -s tests -v
...
Ran 11 tests in 1.321s

OK

$ python -m src.secuencial.main --rows 150 --cols 150 --steps 100 --seed 42
[Secuencial] grilla=150x150 pasos=100 tiempo=2.7670s buitres=2745.6 (G.bengalensis=1231.6 G.indicus=940.7 G.tenuirostris=573.2)

$ python -m src.paralelo.main --rows 150 --cols 150 --steps 100 --seed 42 --workers 4
[Paralelo x4] grilla=150x150 pasos=100 tiempo=0.9177s buitres=2745.6 (G.bengalensis=1231.6 G.indicus=940.7 G.tenuirostris=573.2)

$ python -m src.paralelo.main --rows 150 --cols 150 --steps 100 --seed 42 --workers 8
[Paralelo x8] grilla=150x150 pasos=100 tiempo=0.9268s buitres=2745.6 (G.bengalensis=1231.6 G.indicus=940.7 G.tenuirostris=573.2)

$ python scripts/benchmark.py --rows 150 --cols 150 --steps 100 --runs 5
=== Entorno de ejecución ===
Sistema:        macOS-27.2.1-arm64-arm-64bit-Mach-O
Procesador:     Apple M1
Núcleos:        8 físicos / 8 lógicos
Memoria RAM:    16.0 GB
Python:         3.14.8
Carga:          150x150, 100 pasos, seed=42, runs=5

  secuencial   workers=1  t=2.816198s ± 0.026728s  S=1.00x  E=100.0%
  paralelo_1   workers=1  t=2.910954s ± 0.019999s  S=0.97x  E=96.7%
  paralelo_2   workers=2  t=1.551880s ± 0.008796s  S=1.81x  E=90.7%
  paralelo_4   workers=4  t=0.939911s ± 0.024694s  S=3.00x  E=74.9%
  paralelo_8   workers=8  t=0.936751s ± 0.017537s  S=3.01x  E=37.6%"""


def _read_lines(rel_path: str, start: int, end: int) -> str:
    lines = (ROOT / rel_path).read_text(encoding="utf-8").splitlines()
    return "\n".join(lines[start - 1 : end])


_CONTROL = {"if", "elif", "else", "for", "while", "try", "except", "finally", "with", "return", "raise",
            "import", "from", "yield", "break", "continue", "pass", "assert"}
_KEYWORDS = {"def", "class", "lambda", "not", "and", "or", "in", "is", "as", "None", "True", "False",
             "global", "nonlocal", "del", "async", "await"}
_BUILTINS = {"len", "range", "sum", "min", "max", "print", "int", "float", "str", "list", "dict", "set",
             "tuple", "enumerate", "zip", "isinstance", "super", "open", "map", "sorted", "abs"}
_TOKEN = re.compile(
    r"(?P<com>\#[^\n]*)|(?P<str>[rbfRBF]{0,2}(?:\"\"\"[\s\S]*?\"\"\"|'\'\'[\s\S]*?\'\'\'|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'))"
    r"|(?P<num>\b\d[\d_]*\.?\d*(?:[eE][+-]?\d+)?\b)|(?P<id>[A-Za-z_]\w*)"
)


def highlight_python(code: str) -> str:
    """Colorea código Python con la paleta de VS Code Dark+ (sin dependencias)."""
    out: list[str] = []
    pos = 0
    prev_word = ""
    for m in _TOKEN.finditer(code):
        out.append(html.escape(code[pos:m.start()]))
        text, kind = m.group(), m.lastgroup
        esc = html.escape(text)
        if kind == "com":
            out.append(f'<span class="tk-com">{esc}</span>')
        elif kind == "str":
            out.append(f'<span class="tk-str">{esc}</span>')
        elif kind == "num":
            out.append(f'<span class="tk-num">{esc}</span>')
        else:
            after = code[m.end():m.end() + 1]
            if text in _CONTROL:
                out.append(f'<span class="tk-ctl">{esc}</span>')
            elif text in _KEYWORDS:
                out.append(f'<span class="tk-kw">{esc}</span>')
            elif prev_word == "class" or (text[:1].isupper() and after == "("):
                out.append(f'<span class="tk-cls">{esc}</span>')
            elif prev_word == "def" or after == "(" or text in _BUILTINS:
                out.append(f'<span class="tk-fn">{esc}</span>')
            elif text in ("self", "cls"):
                out.append(f'<span class="tk-kw">{esc}</span>')
            else:
                out.append(f'<span class="tk-var">{esc}</span>')
        prev_word = text
        pos = m.end()
    out.append(html.escape(code[pos:]))
    return "".join(out)


def _image_data_uri(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"No se encontró la imagen requerida: {path}")
    mime = "image/jpeg" if path.suffix.lower() in (".jpg", ".jpeg") else "image/png"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def _load_hardware_info(path: Path) -> dict[str, str]:
    info: dict[str, str] = {}
    if not path.exists():
        return info
    for line in path.read_text(encoding="utf-8").splitlines():
        if ":" in line and not line.startswith("==="):
            key, val = line.split(":", 1)
            info[key.strip()] = val.strip()
    return info


def _load_benchmark_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(f"No se encontró el archivo de benchmark: {path}")
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _load_ecology_endpoints(path: Path) -> tuple[dict[str, float], dict[str, float]]:
    if not path.exists():
        raise FileNotFoundError(f"No se encontró la dinámica ecológica: {path}")
    with path.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    first = {k: float(v) for k, v in rows[0].items()}
    last = {k: float(v) for k, v in rows[-1].items()}
    return first, last


def _find_headless_browser() -> Path:
    candidates = [
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
        Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    for exe in ("msedge", "chrome", "google-chrome", "chromium"):
        found = shutil.which(exe)
        if found:
            return Path(found)
    raise RuntimeError("No se encontró Microsoft Edge ni Google Chrome para compilar el PDF.")


def _architecture_svg() -> str:
    return """
<svg viewBox="0 0 760 385" width="100%" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Diagrama de Arquitectura Concurrente">
  <defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#334155"/>
    </marker>
    <marker id="arrow-teal" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#0F766E"/>
    </marker>
    <marker id="arrow-amber" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#B45309"/>
    </marker>
  </defs>

  <!-- Fondo -->
  <rect x="2" y="2" width="756" height="381" rx="10" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1.2"/>

  <!-- Coordinador -->
  <rect x="24" y="18" width="712" height="58" rx="8" fill="#1B365D"/>
  <text x="380" y="42" text-anchor="middle" fill="#FFFFFF" font-size="13" font-weight="700" font-family="Times New Roman, Liberation Serif, Times, serif">
    Proceso Coordinador (src/paralelo/main.py — contexto spawn)
  </text>
  <text x="380" y="61" text-anchor="middle" fill="#CBD5E1" font-size="10.5" font-family="Times New Roman, Liberation Serif, Times, serif">
    Inicializa grilla (seed) · Particiona filas [r0, r1) · Crea SharedMemory, Barrier, Queue, Lock/Value · Recolecta SimResult y hace unlink()
  </text>

  <!-- Memoria Compartida -->
  <rect x="24" y="96" width="215" height="196" rx="8" fill="#EFF6FF" stroke="#2563EB" stroke-width="1.5"/>
  <text x="131" y="117" text-anchor="middle" fill="#1E3A8A" font-size="12" font-weight="700" font-family="Times New Roman, Liberation Serif, Times, serif">
    Memoria Compartida
  </text>
  <text x="131" y="132" text-anchor="middle" fill="#3B82F6" font-size="9.5" font-family="Times New Roman, Liberation Serif, Times, serif">
    SharedGridBuffers (float64)
  </text>

  <rect x="38" y="144" width="187" height="34" rx="5" fill="#FFFFFF" stroke="#93C5FD"/>
  <text x="131" y="159" text-anchor="middle" fill="#1E293B" font-size="10.5" font-weight="600" font-family="Times New Roman, Liberation Serif, Times, serif">Capa Ganado (cattle)</text>
  <text x="131" y="172" text-anchor="middle" fill="#64748B" font-size="9" font-family="Times New Roman, Liberation Serif, Times, serif">Solo lectura durante T pasos</text>

  <rect x="38" y="186" width="187" height="44" rx="5" fill="#DBEAFE" stroke="#60A5FA"/>
  <text x="131" y="204" text-anchor="middle" fill="#1E3A8A" font-size="10.5" font-weight="700" font-family="Times New Roman, Liberation Serif, Times, serif">Búfer A (Lectura / Paso t)</text>
  <text x="131" y="219" text-anchor="middle" fill="#1E40AF" font-size="9" font-family="Times New Roman, Liberation Serif, Times, serif">3 especies Gyps + C + D</text>

  <rect x="38" y="238" width="187" height="44" rx="5" fill="#E0F2FE" stroke="#0284C7"/>
  <text x="131" y="256" text-anchor="middle" fill="#0C4A6E" font-size="10.5" font-weight="700" font-family="Times New Roman, Liberation Serif, Times, serif">Búfer B (Escritura / Halos)</text>
  <text x="131" y="271" text-anchor="middle" fill="#0369A1" font-size="9" font-family="Times New Roman, Liberation Serif, Times, serif">Intercambio O(1) tras Barrier</text>

  <!-- Workers Pool -->
  <rect x="268" y="96" width="234" height="196" rx="8" fill="#FFFFFF" stroke="#475569" stroke-width="1.4"/>
  <text x="385" y="117" text-anchor="middle" fill="#0F172A" font-size="12" font-weight="700" font-family="Times New Roman, Liberation Serif, Times, serif">
    Pool de Workers (Descomposición)
  </text>

  <rect x="282" y="128" width="150" height="32" rx="5" fill="#F1F5F9" stroke="#64748B"/>
  <text x="357" y="143" text-anchor="middle" fill="#0F172A" font-size="10" font-weight="600" font-family="Times New Roman, Liberation Serif, Times, serif">Worker 0: Franja [0, r1)</text>
  <text x="357" y="155" text-anchor="middle" fill="#475569" font-size="8.5" font-family="Times New Roman, Liberation Serif, Times, serif">Doble búfer local + halos</text>

  <rect x="282" y="166" width="150" height="32" rx="5" fill="#F1F5F9" stroke="#64748B"/>
  <text x="357" y="181" text-anchor="middle" fill="#0F172A" font-size="10" font-weight="600" font-family="Times New Roman, Liberation Serif, Times, serif">Worker 1: Franja [r1, r2)</text>
  <text x="357" y="193" text-anchor="middle" fill="#475569" font-size="8.5" font-family="Times New Roman, Liberation Serif, Times, serif">Ejecuta step_rows() sin GIL</text>

  <text x="357" y="211" text-anchor="middle" fill="#64748B" font-size="11" font-weight="700" font-family="Times New Roman, Liberation Serif, Times, serif">. . .</text>

  <rect x="282" y="218" width="150" height="32" rx="5" fill="#F1F5F9" stroke="#64748B"/>
  <text x="357" y="233" text-anchor="middle" fill="#0F172A" font-size="10" font-weight="600" font-family="Times New Roman, Liberation Serif, Times, serif">Worker P-1: Franja [rk, N)</text>
  <text x="357" y="245" text-anchor="middle" fill="#475569" font-size="8.5" font-family="Times New Roman, Liberation Serif, Times, serif">Publica filas borde r0, r1-1</text>

  <!-- Barrera Vertical -->
  <rect x="444" y="128" width="44" height="122" rx="6" fill="#FEF3C7" stroke="#D97706" stroke-width="1.5"/>
  <text x="466" y="176" text-anchor="middle" fill="#92400E" font-size="10" font-weight="700" font-family="Times New Roman, Liberation Serif, Times, serif">Barrier</text>
  <text x="466" y="191" text-anchor="middle" fill="#B45309" font-size="8.5" font-family="Times New Roman, Liberation Serif, Times, serif">(P)</text>
  <text x="466" y="208" text-anchor="middle" fill="#92400E" font-size="8" font-family="Times New Roman, Liberation Serif, Times, serif">Paso t</text>

  <!-- Lock + Value -->
  <rect x="278" y="257" width="214" height="27" rx="5" fill="#FFF7ED" stroke="#EA580C"/>
  <text x="385" y="274" text-anchor="middle" fill="#9A3412" font-size="8.8" font-weight="600" font-family="Times New Roman, Liberation Serif, Times, serif">
    deaths_lock + Value('d') · Suma mortalidad final
  </text>

  <!-- Productor-Consumidor -->
  <rect x="530" y="96" width="206" height="196" rx="8" fill="#ECFDF5" stroke="#0F766E" stroke-width="1.5"/>
  <text x="633" y="117" text-anchor="middle" fill="#065F46" font-size="12" font-weight="700" font-family="Times New Roman, Liberation Serif, Times, serif">
    Pipeline Telemetría
  </text>
  <text x="633" y="132" text-anchor="middle" fill="#0F766E" font-size="9.5" font-family="Times New Roman, Liberation Serif, Times, serif">
    Patrón Productor-Consumidor
  </text>

  <rect x="544" y="144" width="178" height="44" rx="5" fill="#FFFFFF" stroke="#14B8A6"/>
  <text x="633" y="162" text-anchor="middle" fill="#0F172A" font-size="10.5" font-weight="700" font-family="Times New Roman, Liberation Serif, Times, serif">telemetry_queue</text>
  <text x="633" y="177" text-anchor="middle" fill="#0F766E" font-size="9" font-family="Times New Roman, Liberation Serif, Times, serif">Cola acotada · StepTelemetry</text>

  <rect x="544" y="204" width="178" height="44" rx="5" fill="#CCFBF1" stroke="#0D9488"/>
  <text x="633" y="222" text-anchor="middle" fill="#134E4A" font-size="10.5" font-weight="700" font-family="Times New Roman, Liberation Serif, Times, serif">Proceso Consumidor</text>
  <text x="633" y="237" text-anchor="middle" fill="#0F766E" font-size="9" font-family="Times New Roman, Liberation Serif, Times, serif">Ordena por paso y worker_id</text>

  <rect x="544" y="257" width="178" height="27" rx="5" fill="#FFFFFF" stroke="#0D9488"/>
  <text x="633" y="274" text-anchor="middle" fill="#0F172A" font-size="9.5" font-weight="600" font-family="Times New Roman, Liberation Serif, Times, serif">
    result_queue + CSV opcional
  </text>

  <!-- Pie explicativo -->
  <rect x="24" y="310" width="712" height="54" rx="7" fill="#F1F5F9" stroke="#CBD5E1"/>
  <text x="380" y="331" text-anchor="middle" fill="#1E293B" font-size="10.5" font-weight="600" font-family="Times New Roman, Liberation Serif, Times, serif">
    Control de Errores y Fugas: abort_event + barrier.abort() evitan interbloqueos si un proceso falla;
  </text>
  <text x="380" y="349" text-anchor="middle" fill="#475569" font-size="10" font-family="Times New Roman, Liberation Serif, Times, serif">
    cada worker libera explícitamente sus memoryview (.release()) antes de close(), y el padre hace unlink() tras join().
  </text>

  <!-- Flechas -->
  <line x1="239" y1="192" x2="280" y2="192" stroke="#334155" stroke-width="1.6" marker-end="url(#arrow)" marker-start="url(#arrow)"/>
  <line x1="432" y1="144" x2="442" y2="144" stroke="#B45309" stroke-width="1.4" marker-end="url(#arrow-amber)"/>
  <line x1="432" y1="182" x2="442" y2="182" stroke="#B45309" stroke-width="1.4" marker-end="url(#arrow-amber)"/>
  <line x1="432" y1="234" x2="442" y2="234" stroke="#B45309" stroke-width="1.4" marker-end="url(#arrow-amber)"/>
  <line x1="488" y1="166" x2="542" y2="166" stroke="#0F766E" stroke-width="1.6" marker-end="url(#arrow-teal)"/>
  <line x1="633" y1="188" x2="633" y2="202" stroke="#0F766E" stroke-width="1.6" marker-end="url(#arrow-teal)"/>
  <line x1="633" y1="248" x2="633" y2="255" stroke="#0F766E" stroke-width="1.4" marker-end="url(#arrow-teal)"/>
  <line x1="131" y1="76" x2="131" y2="94" stroke="#334155" stroke-width="1.5" marker-end="url(#arrow)"/>
  <line x1="385" y1="76" x2="385" y2="94" stroke="#334155" stroke-width="1.5" marker-end="url(#arrow)"/>
  <line x1="633" y1="76" x2="633" y2="94" stroke="#0F766E" stroke-width="1.5" marker-end="url(#arrow-teal)"/>
</svg>
"""


def _flow_svg() -> str:
    return """
<svg viewBox="0 0 760 400" width="100%" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Diagrama de Flujo Concurrente">
  <defs>
    <marker id="arr-b" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#1E293B"/>
    </marker>
    <marker id="arr-g" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#0F766E"/>
    </marker>
  </defs>

  <rect x="2" y="2" width="756" height="396" rx="10" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1.2"/>

  <!-- Cabeceras de carriles -->
  <rect x="20" y="16" width="145" height="34" rx="6" fill="#1B365D"/>
  <text x="92" y="37" text-anchor="middle" fill="#FFFFFF" font-size="11" font-weight="700" font-family="Times New Roman, Liberation Serif, Times, serif">Coordinador</text>

  <rect x="200" y="16" width="155" height="34" rx="6" fill="#334155"/>
  <text x="277" y="37" text-anchor="middle" fill="#FFFFFF" font-size="11" font-weight="700" font-family="Times New Roman, Liberation Serif, Times, serif">Worker k ([r0, r1))</text>

  <rect x="390" y="16" width="155" height="34" rx="6" fill="#334155"/>
  <text x="467" y="37" text-anchor="middle" fill="#FFFFFF" font-size="11" font-weight="700" font-family="Times New Roman, Liberation Serif, Times, serif">Worker k+1 ([r1, r2))</text>

  <rect x="580" y="16" width="160" height="34" rx="6" fill="#0F766E"/>
  <text x="660" y="37" text-anchor="middle" fill="#FFFFFF" font-size="11" font-weight="700" font-family="Times New Roman, Liberation Serif, Times, serif">Consumidor Telemetría</text>

  <!-- Líneas de vida -->
  <line x1="92" y1="50" x2="92" y2="380" stroke="#94A3B8" stroke-dasharray="4,4"/>
  <line x1="277" y1="50" x2="277" y2="380" stroke="#94A3B8" stroke-dasharray="4,4"/>
  <line x1="467" y1="50" x2="467" y2="380" stroke="#94A3B8" stroke-dasharray="4,4"/>
  <line x1="660" y1="50" x2="660" y2="380" stroke="#5EEAD4" stroke-dasharray="4,4"/>

  <!-- Fase 1: Spawn y attach -->
  <rect x="24" y="64" width="136" height="30" rx="5" fill="#DBEAFE" stroke="#2563EB"/>
  <text x="92" y="83" text-anchor="middle" fill="#1E3A8A" font-size="9.5" font-weight="600" font-family="Times New Roman, Liberation Serif, Times, serif">SharedMemory + spawn()</text>
  <line x1="160" y1="79" x2="274" y2="79" stroke="#1E293B" stroke-width="1.3" marker-end="url(#arr-b)"/>
  <line x1="160" y1="79" x2="464" y2="79" stroke="#1E293B" stroke-width="1.3" marker-end="url(#arr-b)"/>
  <line x1="160" y1="79" x2="657" y2="79" stroke="#0F766E" stroke-width="1.3" marker-end="url(#arr-g)"/>

  <!-- Bucle t -->
  <rect x="184" y="102" width="560" height="176" rx="8" fill="none" stroke="#64748B" stroke-dasharray="5,3" stroke-width="1.2"/>
  <text x="194" y="117" fill="#334155" font-size="9.5" font-weight="700" font-family="Times New Roman, Liberation Serif, Times, serif">Para cada paso t = 0 .. T - 1:</text>

  <!-- Cómputo paralelo -->
  <rect x="205" y="125" width="144" height="32" rx="5" fill="#FFFFFF" stroke="#475569"/>
  <text x="277" y="139" text-anchor="middle" fill="#0F172A" font-size="9.5" font-weight="600" font-family="Times New Roman, Liberation Serif, Times, serif">1. step_rows() local</text>
  <text x="277" y="151" text-anchor="middle" fill="#64748B" font-size="8.5" font-family="Times New Roman, Liberation Serif, Times, serif">+ copia bordes a new_shm</text>

  <rect x="395" y="125" width="144" height="32" rx="5" fill="#FFFFFF" stroke="#475569"/>
  <text x="467" y="139" text-anchor="middle" fill="#0F172A" font-size="9.5" font-weight="600" font-family="Times New Roman, Liberation Serif, Times, serif">1. step_rows() local</text>
  <text x="467" y="151" text-anchor="middle" fill="#64748B" font-size="8.5" font-family="Times New Roman, Liberation Serif, Times, serif">+ copia bordes a new_shm</text>

  <!-- Barrera -->
  <rect x="198" y="167" width="350" height="26" rx="5" fill="#FEF3C7" stroke="#D97706" stroke-width="1.4"/>
  <text x="373" y="184" text-anchor="middle" fill="#92400E" font-size="10" font-weight="700" font-family="Times New Roman, Liberation Serif, Times, serif">
    2. barrier.wait() — Sincronización obligatoria al final del paso t
  </text>

  <!-- Swap + halos -->
  <rect x="205" y="203" width="144" height="30" rx="5" fill="#E0F2FE" stroke="#0284C7"/>
  <text x="277" y="222" text-anchor="middle" fill="#0C4A6E" font-size="9" font-weight="600" font-family="Times New Roman, Liberation Serif, Times, serif">3. Swap búfer + lee halos</text>

  <rect x="395" y="203" width="144" height="30" rx="5" fill="#E0F2FE" stroke="#0284C7"/>
  <text x="467" y="222" text-anchor="middle" fill="#0C4A6E" font-size="9" font-weight="600" font-family="Times New Roman, Liberation Serif, Times, serif">3. Swap búfer + lee halos</text>

  <!-- Telemetría a Queue -->
  <line x1="349" y1="252" x2="582" y2="252" stroke="#0F766E" stroke-width="1.4" marker-end="url(#arr-g)"/>
  <line x1="539" y1="262" x2="582" y2="262" stroke="#0F766E" stroke-width="1.4" marker-end="url(#arr-g)"/>
  <text x="425" y="248" text-anchor="middle" fill="#0F766E" font-size="8.5" font-weight="600" font-family="Times New Roman, Liberation Serif, Times, serif">4. telemetry_queue.put(StepTelemetry)</text>

  <rect x="585" y="236" width="150" height="34" rx="5" fill="#CCFBF1" stroke="#0D9488"/>
  <text x="660" y="251" text-anchor="middle" fill="#134E4A" font-size="9" font-weight="600" font-family="Times New Roman, Liberation Serif, Times, serif">Agrupa por paso t</text>
  <text x="660" y="263" text-anchor="middle" fill="#0F766E" font-size="8.5" font-family="Times New Roman, Liberation Serif, Times, serif">y escribe CSV (opcional)</text>

  <!-- Cierre y consolidación -->
  <rect x="205" y="292" width="334" height="26" rx="5" fill="#FFF7ED" stroke="#EA580C"/>
  <text x="372" y="309" text-anchor="middle" fill="#9A3412" font-size="9.5" font-weight="600" font-family="Times New Roman, Liberation Serif, Times, serif">
    5. with deaths_lock: shared_total_deaths.value += local_deaths
  </text>

  <line x1="277" y1="318" x2="158" y2="335" stroke="#1E293B" stroke-width="1.3" marker-end="url(#arr-b)"/>
  <line x1="467" y1="318" x2="158" y2="335" stroke="#1E293B" stroke-width="1.3" marker-end="url(#arr-b)"/>

  <rect x="24" y="330" width="136" height="44" rx="5" fill="#DBEAFE" stroke="#2563EB"/>
  <text x="92" y="346" text-anchor="middle" fill="#1E3A8A" font-size="9" font-weight="600" font-family="Times New Roman, Liberation Serif, Times, serif">workers.join() → put(None)</text>
  <text x="92" y="360" text-anchor="middle" fill="#1E3A8A" font-size="8.5" font-family="Times New Roman, Liberation Serif, Times, serif">get(summary) → unlink()</text>

  <line x1="160" y1="344" x2="582" y2="344" stroke="#0F766E" stroke-width="1.3" marker-end="url(#arr-g)"/>
  <line x1="585" y1="362" x2="163" y2="362" stroke="#0F766E" stroke-width="1.3" marker-end="url(#arr-g)"/>

  <rect x="585" y="332" width="150" height="38" rx="5" fill="#ECFDF5" stroke="#0F766E"/>
  <text x="660" y="348" text-anchor="middle" fill="#065F46" font-size="9" font-weight="600" font-family="Times New Roman, Liberation Serif, Times, serif">Recibe None → envía</text>
  <text x="660" y="361" text-anchor="middle" fill="#0F766E" font-size="8.5" font-family="Times New Roman, Liberation Serif, Times, serif">TelemetrySummary</text>
</svg>
"""


def build_html() -> str:
    # Resultados por máquina: docs/resultados/<máquina>/ (la ecología es idéntica en ambas)
    hw_win = _load_hardware_info(MACHINES_DIR / "windows-i7" / "hardware_info.txt")
    hw_mac = _load_hardware_info(MACHINES_DIR / "macos-m1" / "hardware_info.txt")
    bench_win = _load_benchmark_rows(MACHINES_DIR / "windows-i7" / "benchmark.csv")
    bench_mac = _load_benchmark_rows(MACHINES_DIR / "macos-m1" / "benchmark.csv")
    eco_start, eco_end = _load_ecology_endpoints(RESULTS_DIR / "population_dynamics.csv")

    img_cover_bg = _image_data_uri(ASSETS_DIR / "portada_fondo.jpeg")
    img_cover_escudo = _image_data_uri(ASSETS_DIR / "escudo_udg.png")
    img_cover_leon = _image_data_uri(ASSETS_DIR / "leon.png")
    img_compare = _image_data_uri(MACHINES_DIR / "comparacion_maquinas.png")
    img_ecology = _image_data_uri(RESULTS_DIR / "dinamica_poblacional.png")

    snippet_main = highlight_python(_read_lines("src/paralelo/main.py", 58, 126))
    snippet_worker = highlight_python(_read_lines("src/paralelo/worker.py", 65, 113))
    snippet_telemetry = highlight_python(_read_lines("src/paralelo/telemetry.py", 75, 125))
    cli_capture = html.escape(CLI_CAPTURE_TEXT)
    cli_capture_mac = html.escape(CLI_CAPTURE_MAC_TEXT)

    # Cálculos dinámicos exactos desde benchmark.csv de cada máquina
    def amdahl(rows: list[dict[str, str]]) -> tuple[dict[str, dict[str, str]], float, float]:
        by_mode = {r["modo"]: r for r in rows}
        s4 = float(by_mode["paralelo_4"]["speedup"])
        gamma = ((1.0 / s4) - 0.25) / 0.75
        return by_mode, gamma, (1.0 / gamma if gamma > 0 else 0.0)

    mode_win, gamma_win, smax_win = amdahl(bench_win)
    mode_mac, gamma_mac, smax_mac = amdahl(bench_mac)
    t_seq_win = float(mode_win["secuencial"]["tiempo_promedio_s"])
    t_seq_mac = float(mode_mac["secuencial"]["tiempo_promedio_s"])
    s_win = {n: float(mode_win[f"paralelo_{n}"]["speedup"]) for n in (1, 2, 4, 8)}
    s_mac = {n: float(mode_mac[f"paralelo_{n}"]["speedup"]) for n in (1, 2, 4, 8)}
    e_mac = {n: float(mode_mac[f"paralelo_{n}"]["eficiencia_pct"]) for n in (1, 2, 4, 8)}
    t_mac = {n: float(mode_mac[f"paralelo_{n}"]["tiempo_promedio_s"]) for n in (1, 2, 4, 8)}

    members_rows_html = "\n".join(
        f"""
    <tr>
      <td colspan="3"><strong>Nombre:</strong> {html.escape(name)}</td>
      <td><strong>Código:</strong> {html.escape(code)}</td>
    </tr>"""
        for name, code, _role in MEMBERS
    )

    def bench_table(rows: list[dict[str, str]]) -> str:
        return "\n".join(
            f"""
        <tr>
          <td class="mono">{html.escape(r['modo'])}</td>
          <td class="num">{html.escape(r['workers'])}</td>
          <td class="num">{float(r['tiempo_promedio_s']):.4f}</td>
          <td class="num">{float(r['desv_std_s']):.4f}</td>
          <td class="num"><strong>{float(r['speedup']):.2f}x</strong></td>
          <td class="num">{float(r['eficiencia_pct']):.1f}%</td>
        </tr>"""
            for r in rows
        )

    bench_table_win_html = bench_table(bench_win)
    bench_table_mac_html = bench_table(bench_mac)

    collapse_pct = (1.0 - eco_end["sin_ban_total"] / eco_start["sin_ban_total"]) * 100.0
    recovery_ratio = eco_end["con_ban_total"] / eco_end["sin_ban_total"]

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<title>{html.escape(PROJECT_TITLE)}</title>
<style>
  @page {{
    size: letter;
    margin: 2.0cm 2.0cm 2.1cm 2.0cm;
    @top-left {{
      content: "Simulación Paralela — Buitres Gyps y Diclofenaco";
      font-family: "Times New Roman", "Liberation Serif", Times, serif;
      font-size: 8pt;
      color: #64748B;
      border-bottom: 0.5pt solid #CBD5E1;
      padding-bottom: 4pt;
    }}
    @top-right {{
      content: "CUCEI · Programación Paralela y Concurrente";
      font-family: "Times New Roman", "Liberation Serif", Times, serif;
      font-size: 8pt;
      color: #64748B;
      border-bottom: 0.5pt solid #CBD5E1;
      padding-bottom: 4pt;
    }}
    @bottom-center {{
      content: "Página " counter(page) " de " counter(pages);
      font-family: "Times New Roman", "Liberation Serif", Times, serif;
      font-size: 8.5pt;
      color: #475569;
    }}
  }}

  @page :first {{
    margin: 0;
    @top-left {{ content: none; }}
    @top-right {{ content: none; }}
    @bottom-center {{ content: none; }}
  }}

  * {{
    box-sizing: border-box;
  }}

  body {{
    font-family: "Times New Roman", "Liberation Serif", Times, serif;
    font-size: 11pt;
    line-height: 1.5;
    color: #1E293B;
    margin: 0;
    padding: 0;
  }}

  /* Portada (mismo formato que las prácticas) */
  .cover-page {{
    height: 11in;
    width: 8.5in;
    padding: 0.55in 0.9in 0.4in 0.9in;
    background-size: 100% 100%;
    background-repeat: no-repeat;
    font-family: "Times New Roman", "Liberation Serif", Times, serif;
    color: #000;
    text-align: center;
    page-break-after: always;
  }}

  .cover-page .uni {{
    font-size: 27pt;
    font-variant: small-caps;
    font-weight: 700;
    border-bottom: 3pt solid #000;
    padding-bottom: 6pt;
    margin: 0 0 8pt 0;
  }}

  .cover-page .cucei {{
    font-size: 11pt;
    font-weight: 700;
    text-transform: uppercase;
    margin: 0 0 8pt 0;
  }}

  .cover-page .dept {{
    font-size: 13pt;
    margin: 0 0 14pt 0;
  }}

  .cover-page .escudo {{
    width: 2.4in;
    display: block;
    margin: 0 auto 6pt auto;
  }}

  .cover-page .carrera {{
    font-size: 16pt;
    margin: 0 0 14pt 0;
  }}

  .cover-table {{
    width: 100%;
    border-collapse: collapse;
    text-align: left;
    font-size: 10.5pt;
    margin: 0;
  }}

  .cover-table td {{
    border: 1px solid #000;
    padding: 4pt 6pt;
    vertical-align: top;
    background: transparent;
  }}

  .cover-page .leon {{
    width: 1.2in;
    display: block;
    margin: 14pt auto 0 auto;
  }}

  /* Encabezados y cuerpo */
  h1 {{
    font-size: 15pt;
    color: #1B365D;
    border-bottom: 1.8pt solid #1B365D;
    padding-bottom: 4pt;
    margin: 18pt 0 10pt 0;
    break-after: avoid;
  }}

  h1.first-section {{
    margin-top: 0;
  }}

  h2 {{
    font-size: 12pt;
    color: #0F766E;
    margin: 13pt 0 6pt 0;
    break-after: avoid;
  }}

  h3 {{
    font-size: 10.6pt;
    color: #334155;
    margin: 10pt 0 4pt 0;
    break-after: avoid;
  }}

  p {{
    margin: 0 0 8pt 0;
    text-align: justify;
  }}

  ul, ol {{
    margin: 4pt 0 10pt 0;
    padding-left: 18pt;
  }}

  li {{
    margin-bottom: 4pt;
    text-align: justify;
  }}

  .callout {{
    background: #F1F5F9;
    border-left: 3.5pt solid #1B365D;
    padding: 9pt 12pt;
    margin: 10pt 0 12pt 0;
    border-radius: 0 5pt 5pt 0;
    break-inside: avoid;
  }}

  .callout-teal {{
    background: #ECFDF5;
    border-left-color: #0F766E;
  }}

  .formula-box {{
    background: #F8FAFC;
    border: 1px solid #CBD5E1;
    border-radius: 5pt;
    padding: 8pt 12pt;
    margin: 8pt 0 10pt 0;
    text-align: center;
    font-family: "Cambria Math", "Times New Roman", Georgia, serif;
    font-size: 10.8pt;
    break-inside: avoid;
  }}

  /* Tablas */
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 8pt 0 12pt 0;
    font-size: 9.2pt;
    break-inside: avoid;
  }}

  th {{
    background: #1B365D;
    color: #FFFFFF;
    text-align: left;
    padding: 6pt 8pt;
    font-weight: 700;
  }}

  td {{
    border-bottom: 0.75pt solid #CBD5E1;
    padding: 5.5pt 8pt;
    vertical-align: top;
  }}

  tr:nth-child(even) td {{
    background: #F8FAFC;
  }}

  td.num, th.num {{
    text-align: right;
  }}

  .mono {{
    font-family: "Consolas", "Menlo", "Courier New", monospace;
    font-size: 8.8pt;
  }}

  code {{
    font-family: "Consolas", "Menlo", "Courier New", monospace;
    font-size: 8.8pt;
    background: #F1F5F9;
    padding: 1pt 3.5pt;
    border-radius: 3pt;
    color: #0F172A;
  }}

  /* Código y terminal */
  .code-block {{
    background: #1E1E1E;
    color: #D4D4D4;
    border: 1px solid #3C3C3C;
    border-radius: 4pt;
    padding: 6pt 9pt;
    margin: 5pt 0 10pt 0;
    font-family: "Consolas", "Menlo", "Courier New", monospace;
    font-size: 7.1pt;
    line-height: 1.24;
    white-space: pre-wrap;
    word-break: break-word;
    break-inside: avoid;
  }}

  .keep-with-next {{
    break-after: avoid;
  }}

  .code-caption {{
    font-size: 8.8pt;
    font-weight: 700;
    color: #334155;
    margin: 8pt 0 2pt 0;
    break-after: avoid;
  }}

  .terminal {{
    background: #1E1E1E;
    color: #CCCCCC;
    border-radius: 6pt;
    overflow: hidden;
    margin: 8pt 0 12pt 0;
    border: 1px solid #3C3C3C;
    break-inside: avoid;
  }}

  .terminal-bar {{
    background: #252526;
    color: #CCCCCC;
    font-family: "Consolas", "Menlo", monospace;
    font-size: 8.2pt;
    padding: 4pt 10pt;
    border-bottom: 1px solid #3C3C3C;
  }}

  .terminal pre {{
    margin: 0;
    padding: 8pt 10pt;
    font-family: "Consolas", "Menlo", "Courier New", monospace;
    font-size: 7.4pt;
    line-height: 1.35;
    white-space: pre-wrap;
    word-break: break-word;
  }}

  .tk-kw {{ color: #569CD6; }}
  .tk-ctl {{ color: #C586C0; }}
  .tk-str {{ color: #CE9178; }}
  .tk-com {{ color: #6A9955; }}
  .tk-num {{ color: #B5CEA8; }}
  .tk-fn {{ color: #DCDCAA; }}
  .tk-cls {{ color: #4EC9B0; }}
  .tk-var {{ color: #9CDCFE; }}

  /* Figuras */
  figure {{
    margin: 10pt 0 14pt 0;
    text-align: center;
    break-inside: avoid;
  }}

  figure img {{
    max-width: 96%;
    height: auto;
    border: 0.75pt solid #E2E8F0;
    border-radius: 4pt;
  }}

  .fig-narrow img {{
    max-width: 82%;
  }}

  figcaption {{
    font-size: 8.8pt;
    color: #475569;
    margin-top: 4pt;
    font-style: italic;
  }}

  /* Referencias APA */
  .apa-ref {{
    padding-left: 1.27cm;
    text-indent: -1.27cm;
    margin-bottom: 8pt;
    text-align: left;
    font-size: 9.8pt;
    line-height: 1.48;
  }}

  .page-break {{
    page-break-before: always;
  }}
</style>
</head>
<body>

<!-- ==================== PORTADA ==================== -->
<section class="cover-page" style="background-image:url('{img_cover_bg}')">
  <div class="uni">Universidad de Guadalajara</div>
  <div class="cucei">{html.escape(CENTER_NAME.split(" (")[0])}</div>
  <div class="dept">Departamento de Innovación Basada en la Información y el Conocimiento</div>
  <img class="escudo" src="{img_cover_escudo}" alt="Escudo de la Universidad de Guadalajara">
  <div class="carrera">Ingeniería en Computación</div>

  <table class="cover-table">
    {members_rows_html}
    <tr>
      <td colspan="2"><strong>Nombre de la clase:</strong> P. P. y Concurrente</td>
      <td colspan="2"><strong>Nombre del profesor:</strong> Mtro. Zeus Cobián</td>
    </tr>
    <tr>
      <td colspan="3"><strong>Atributos de la competencia:</strong><br>Diseñar, implementar y probar algoritmos paralelos y concurrentes</td>
      <td><strong>Actividad:</strong><br>Proyecto Final</td>
    </tr>
    <tr>
      <td colspan="4"><strong>Proyecto:</strong> {html.escape(PROJECT_TITLE)}</td>
    </tr>
    <tr>
      <td colspan="4"><strong>Fecha:</strong> {html.escape(DELIVERY_DATE)}</td>
    </tr>
  </table>

  <img class="leon" src="{img_cover_leon}" alt="Logo">
</section>

<!-- ==================== 1. INTRODUCCIÓN ==================== -->
<h1 class="first-section">1. Introducción</h1>

<h2>1.1 Contexto Ecológico del Problema</h2>
<p>
  Durante la década de 1990 y principios de los años 2000, las poblaciones de aves carroñeras del género
  <em>Gyps</em> en el subcontinente indio (India, Pakistán y Nepal) experimentaron uno de los colapsos
  faunísticos más rápidos documentados en tiempos modernos, con caídas superiores al 95&nbsp;%–99&nbsp;%
  (Prakash et al., 2003). Las tres especies residentes más afectadas —el buitre dorsiblanco bengalí
  (<em>Gyps bengalensis</em>), el buitre indio (<em>Gyps indicus</em>) y el buitre picofino
  (<em>Gyps tenuirostris</em>)— quedaron catalogadas en peligro crítico de extinción.
</p>
<p>
  Investigaciones toxicológicas confirmaron que la causa primaria fue el uso veterinario masivo de
  <strong>diclofenaco</strong>, un antiinflamatorio no esteroideo (AINE) administrado al ganado vacuno
  (Oaks et al., 2004). Al morir el ganado tratado, los restos del fármaco persisten en los tejidos de la
  carroña; cuando los buitres se alimentan de cadáveres contaminados, sufren una falla renal aguda
  acompañada de gota visceral letal en menos de 48 horas. Estudios posteriores demostraron que una tasa
  pequeña de cadáveres contaminados basta para precipitar el colapso poblacional, mientras que la
  prohibición regulatoria del diclofenaco y su sustitución por <strong>meloxicam</strong> (AINE inocuo
  para las rapaces) permite revertir la tendencia hacia la extinción (Green et al., 2004; Swan et al., 2006).
</p>

<h2>1.2 Justificación Computacional del Paralelismo</h2>
<p>
  Un modelo puramente agregado mediante ecuaciones diferenciales globales omite la heterogeneidad espacial
  del ganado, la persistencia local de carroña contaminada y la dispersión geográfica entre territorios
  adyacentes. Por ello, se discretizó el entorno en una <strong>grilla espacial toroidal de <em>N</em> &times; <em>M</em></strong>
  celdas simulada durante <em>T</em> pasos temporales. Para la carga experimental base de este trabajo
  (<code>150 &times; 150 = 22,500</code> celdas, <code>100</code> pasos y <code>3</code> especies con
  vecindad de Moore de 8 celdas), se ejecutan <code>2.25 &times; 10^6</code> evaluaciones completas de celda
  (<code>6.75 &times; 10^6</code> actualizaciones poblacionales por especie), además de la agregación de
  telemetría en cada instante <em>t</em>.
</p>
<p>
  En una ejecución secuencial pura en Python, esta carga supera los <strong>7.3 segundos</strong> por corrida
  (y escala linealmente con grillas mayores o barridos paramétricos de políticas sanitarias). Debido a que la
  actualización de cada celda en el paso <em>t</em> + 1 depende únicamente del estado congelado en el paso
  <em>t</em>, el dominio espacial es altamente paralelo mediante <strong>descomposición por franjas</strong>
  con sincronización por barreras y recolección concurrente de métricas.
</p>

<h2>1.3 Objetivos</h2>
<div class="callout callout-teal">
  <strong>Objetivo General:</strong> Desarrollar, validar y evaluar un simulador espacial paralelo en Python
  3.14 capaz de modelar la dinámica poblacional conjunta de <em>G. bengalensis</em>, <em>G. indicus</em> y
  <em>G. tenuirostris</em> ante la exposición al diclofenaco veterinario, midiendo su aceleración
  (<em>Speedup</em>) y eficiencia al escalar sobre 1, 2, 4 y 8 procesos frente a la línea base secuencial.
</div>
<p class="keep-with-next"><strong>Objetivos Específicos Medibles:</strong></p>
<ul>
  <li>
    Implementar un modelo ecológico multiespecie sobre una grilla toroidal con técnica de
    <strong>doble búfer</strong>, garantizando reproducibilidad determinista por semilla y equivalencia
    numérica exacta (error &lt; <code>10^-5</code>) entre las versiones secuencial y paralela.
  </li>
  <li>
    Combinar al menos dos paradigmas formales de programación paralela y concurrente:
    <strong>Descomposición de Dominio</strong> en memoria compartida sincronizada mediante
    <code>multiprocessing.Barrier</code> y un pipeline <strong>Productor-Consumidor</strong> mediante
    <code>multiprocessing.Queue</code>, además de exclusión mutua con <code>Lock</code>.
  </li>
  <li>
    Ejecutar un estudio experimental reproducible con 1, 2, 4 y 8 procesos (5 repeticiones por punto) que
    demuestre reducción sustancial de tiempo (<em>Speedup</em> &gt; 2.5x en 4 núcleos físicos) y contraste
    la evolución ecológica sin regulación frente a la prohibición del diclofenaco.
  </li>
</ul>

<!-- ==================== 2. MARCO TÉCNICO ==================== -->
<h1>2. Marco Técnico</h1>

<h2>2.1 Concurrencia vs. Paralelismo en la Solución</h2>
<p>
  Siguiendo la distinción clásica en sistemas concurrentes (Herlihy &amp; Shavit, 2012; Pacheco, 2011), el
  <strong>paralelismo</strong> ocurre cuando múltiples unidades de procesamiento ejecutan instrucciones de
  cómputo físicamente al mismo tiempo sobre distintos núcleos de CPU, mientras que la
  <strong>concurrencia</strong> se refiere a la composición estructural de tareas independientes que cooperan
  y se coordinan sobre recursos compartidos sin comprometer la consistencia de los datos.
</p>
<p>
  En este proyecto ambos conceptos trabajan de forma complementaria:
</p>
<ul>
  <li>
    <strong>Paralelismo de datos (CPU-bound):</strong> <em>P</em> procesos <em>workers</em> calculan
    simultáneamente la transición ecológica de subconjuntos disjuntos de filas en distintos núcleos físicos.
  </li>
  <li>
    <strong>Concurrencia estructural (pipeline):</strong> mientras los <em>workers</em> avanzan al siguiente
    paso temporal, un proceso consumidor dedicado drena de manera asíncrona una cola concurrente acotada
    para ensamblar series históricas y persistir resultados en disco sin frenar el cálculo espacial.
  </li>
</ul>

<h2>2.2 Descomposición de Dominio, Doble Búfer y Barreras</h2>
<p>
  La grilla de dimensiones <em>N</em> &times; <em>M</em> se particiona horizontalmente en <em>P</em> franjas
  contiguas <code>[r0, r1)</code>. Cada celda posee una vecindad toroidal de Moore (8 celdas vecinas). Para
  evitar que un proceso lea valores ya sobrescritos del paso <em>t</em> + 1 por un proceso vecino
  (dependencia de flujo / condición de carrera), se emplea <strong>doble búfer</strong>: durante el paso
  <em>t</em>, todos los <em>workers</em> leen exclusivamente del búfer de lectura y escriben únicamente en su
  franja propia del búfer de escritura.
</p>
<p>
  Una <strong>barrera de sincronización</strong> (<code>Barrier(P)</code>) fuerza que ningún proceso cruce al
  paso <em>t</em> + 1 antes de que los <em>P</em> procesos hayan concluido el paso <em>t</em> y publicado sus
  dos filas frontera (<em>halos</em>). Superada la barrera, los punteros de ambos búferes se intercambian en
  tiempo constante <em>O</em>(1).
</p>

<h2>2.3 Elusión del Global Interpreter Lock (GIL) en Python</h2>
<div class="callout">
  <strong>Limitación crítica de <code>threading</code> en CPython:</strong> El intérprete estándar CPython
  protege el conteo de referencias y las estructuras internas mediante el <em>Global Interpreter Lock</em>
  (GIL), un cerrojo global que permite ejecutar código bytecode de Python en un solo hilo a la vez por
  proceso (Python Software Foundation, 2026). Para tareas intensivas en CPU como la evaluación de autómatas
  celulares, usar <code>threading</code> serializa la ejecución y añade contención por el GIL, anulando
  cualquier <em>Speedup</em>.
</div>
<p>
  Para lograr paralelismo real multinúcleo en Python 3.14 sin depender de extensiones externas en C, la
  arquitectura emplea el módulo <code>multiprocessing</code> con método de arranque <code>spawn</code> (el
  estándar seguro en Windows). Cada <em>worker</em> se ejecuta en un proceso independiente del sistema
  operativo con su propio intérprete CPython y su propio GIL, distribuyéndose entre los núcleos físicos de
  la CPU. Para evitar la serialización repetida de la grilla completa en cada iteración mediante <code>pickle</code>,
  los estados compartidos residen en un bloque contiguo de <code>multiprocessing.shared_memory.SharedMemory</code>
  y los procesos intercambian únicamente las filas frontera tras cada barrera.
</p>

<!-- ==================== 3. DISEÑO DEL SISTEMA ==================== -->
<h1>3. Diseño del Sistema</h1>

<h2>3.1 Modelo Ecológico Multiespecie (Autómata Celular Toroidal)</h2>
<p>
  Cada celda <code>(i, j)</code> mantiene una población fija de ganado bovino (<code>cattle</code>), biomasa
  de carroña limpia (<code>C</code>), biomasa de carroña contaminada con diclofenaco (<code>D</code>) y la
  densidad poblacional de las tres especies de buitres <em>Gyps</em>. En cada paso <em>t</em> se ejecutan
  cuatro reglas locales deterministas por celda (Tabla 1):
</p>
<ol>
  <li><strong>Mortalidad bovina:</strong> muere una fracción <code>CATTLE_DEATH_RATE = 0.01</code> del ganado; el porcentaje <code>treated</code> (<code>0.10</code> antes de la prohibición, <code>0.0</code> cuando <code>t &ge; diclofenac_ban_step</code>) ingresa a <code>D</code> y el resto a <code>C</code>.</li>
  <li><strong>Competencia e ingesta:</strong> las tres especies demandan carroña en conjunto según su apetito individual; la fracción contaminada ingerida es <code>dirty_share = D / (C + D)</code>.</li>
  <li><strong>Mortalidad por gota visceral y degradación:</strong> cada especie pierde <code>v &middot; lethality &middot; dirty_share</code> individuos y la carroña restante decae a tasa <code>CARRION_DECAY = 0.10</code>.</li>
  <li><strong>Crecimiento logístico y dispersión toroidal:</strong> los sobrevivientes crecen logísticamente hasta su capacidad de carga <code>K</code> y una fracción <code>dispersion</code> se reparte uniformemente entre los 8 vecinos toroidales.</li>
</ol>

<table>
  <thead>
    <tr>
      <th>Especie</th>
      <th>Nombre común</th>
      <th class="num">Inicial [mín, máx]</th>
      <th class="num">Apetito</th>
      <th class="num">Letalidad</th>
      <th class="num">Natalidad</th>
      <th class="num">Cap. Carga (K)</th>
      <th class="num">Dispersión</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><em>Gyps bengalensis</em></td>
      <td>Buitre dorsiblanco bengalí</td>
      <td class="num">[4.0, 12.0]</td>
      <td class="num">0.45</td>
      <td class="num">0.85</td>
      <td class="num">0.025</td>
      <td class="num">12.0</td>
      <td class="num">0.25</td>
    </tr>
    <tr>
      <td><em>Gyps indicus</em></td>
      <td>Buitre indio</td>
      <td class="num">[2.0, 7.0]</td>
      <td class="num">0.50</td>
      <td class="num">0.72</td>
      <td class="num">0.020</td>
      <td class="num">7.0</td>
      <td class="num">0.18</td>
    </tr>
    <tr>
      <td><em>Gyps tenuirostris</em></td>
      <td>Buitre picofino</td>
      <td class="num">[1.0, 4.0]</td>
      <td class="num">0.50</td>
      <td class="num">0.65</td>
      <td class="num">0.015</td>
      <td class="num">4.0</td>
      <td class="num">0.15</td>
    </tr>
  </tbody>
</table>

<h2>3.2 Diagrama de Arquitectura y Flujo Concurrente</h2>
<p>
  La Figura 1 ilustra los componentes estructurales del motor paralelo y su comunicación a través de memoria
  compartida y primitivas de sincronización. La Figura 2 detalla la secuencia temporal concurrente desde el
  lanzamiento de los procesos hijos hasta la liberación segura de recursos.
</p>

<figure>
  {_architecture_svg()}
  <figcaption>Figura 1. Arquitectura general del sistema paralelo: Descomposición de Dominio sobre SharedMemory, sincronización por Barrier, exclusión mutua y pipeline Productor-Consumidor.</figcaption>
</figure>

<figure>
  {_flow_svg()}
  <figcaption>Figura 2. Diagrama de secuencia concurrente por paso temporal t y protocolo ordenado de cierre.</figcaption>
</figure>

<h2>3.3 Estructuras de Datos</h2>
<table>
  <thead>
    <tr>
      <th>Estructura / Módulo</th>
      <th>Tipo</th>
      <th>Campos clave y función en la arquitectura</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td class="mono">SimConfig / SpeciesParams</td>
      <td>Dataclass inmutable</td>
      <td>Dimensiones (<code>rows, cols</code>), pasos, semilla, <code>diclofenac_ban_step</code>, tasa de tratamiento y parámetros ecológicos por especie.</td>
    </tr>
    <tr>
      <td class="mono">SharedGridSpec / SharedGridBuffers</td>
      <td>Memoria compartida</td>
      <td>Nombre del segmento <code>SharedMemory</code> y vistas <code>float64</code> (<code>cattle</code> + doble búfer <code>buf_a</code>/<code>buf_b</code> para <code>STATE_KEYS</code>).</td>
    </tr>
    <tr>
      <td class="mono">StepTelemetry</td>
      <td>Mensaje en Queue</td>
      <td><code>step, worker_id, species_counts, contaminated_carcasses, diclofenac_deaths</code> emitido por cada franja al cierre del paso.</td>
    </tr>
    <tr>
      <td class="mono">TelemetrySummary / SimResult</td>
      <td>Consolidado final</td>
      <td>Series históricas por paso y por especie, totales finales, tiempo medido y mortalidad acumulada por gota visceral.</td>
    </tr>
  </tbody>
</table>

<h2>3.4 Estrategia Formal Anti-Race Condition y Anti-Deadlock</h2>
<ul>
  <li>
    <strong>Cero condiciones de carrera espaciales:</strong> durante la fase de cálculo, <code>local_old</code>
    es estrictamente de solo lectura y cada <em>worker</em> escribe únicamente en filas disjuntas
    <code>[r0, r1)</code> de <code>local_new</code>. Al publicar los bordes en <code>new_shm</code>, los
    conjuntos <code>border_rows</code> de distintos <em>workers</em> son mutuamente excluyentes.
  </li>
  <li>
    <strong>Exclusión mutua sin cerrojos anidados:</strong> dentro del bucle espacial no se adquiere ningún
    <code>Lock</code>. La actualización de la variable compartida <code>shared_total_deaths</code> protegida por
    <code>deaths_lock</code> ocurre una sola vez por <em>worker</em> al concluir los <em>T</em> pasos,
    eliminando contención y cualquier posibilidad de interbloqueo circular por jerarquía de cerrojos.
  </li>
  <li>
    <strong>Prevención de bloqueos en barrera, cola y memoria compartida:</strong> cualquier excepción en un
    <em>worker</em> o en el consumidor activa <code>abort_event.set()</code> y <code>barrier.abort()</code>,
    despertando inmediatamente a los procesos pares con <code>BrokenBarrierError</code>. Las operaciones
    <code>telemetry_queue.put(..., timeout=0.5)</code> verifican <code>abort_event</code> para evitar bloqueos
    si la cola acotada se llena. Asimismo, el coordinador lee <code>result_queue.get()</code>
    <strong>antes</strong> de ejecutar <code>consumer.join()</code> (previniendo el deadlock del hilo
    alimentador de <code>Queue</code>) y cada proceso invoca <code>.release()</code> sobre todas las vistas
    <code>memoryview</code> antes de cerrar <code>SharedMemory</code> en Windows.
  </li>
</ul>

<!-- ==================== 4. IMPLEMENTACIÓN ==================== -->
<h1>4. Implementación</h1>

<h2>4.1 Selección Tecnológica y Estructura del Código</h2>
<p>
  Se seleccionó <strong>Python 3.14.5</strong> utilizando exclusivamente la librería estándar para el núcleo
  de simulación y benchmarks (<code>multiprocessing</code>, <code>array</code>, <code>csv</code>,
  <code>unittest</code>) y <code>matplotlib</code> únicamente como dependencia opcional de graficación.
  Esta elección garantiza portabilidad inmediata entre Windows y Linux mediante los scripts
  <code>build_and_run.bat</code> y <code>build_and_run.sh</code>, además de permitir reutilizar exactamente la
  misma función de transición <code>src.model.step_rows()</code> tanto en la versión secuencial como en cada
  <em>worker</em> paralelo.
</p>
<p>
  Una optimización crítica descubierta durante el diseño fue evitar la indexación celda por celda sobre objetos
  <code>memoryview</code> en Python puro (que resultó ~2.2 veces más lenta que operar sobre listas nativas).
  Por ello, cada <em>worker</em> mantiene su franja en estructuras <code>list[list[float]]</code> e
  intercambia únicamente las 2 filas frontera (<em>halos</em>) a través de <code>SharedMemory</code> en cada
  barrera, logrando velocidad nativa en <code>step_rows()</code> con comunicación mínima entre procesos.
</p>

<h2>4.2 Fragmentos Clave de Implementación</h2>

<div class="code-caption">Fragmento 1. Coordinador paralelo, barrera y cierre seguro de colas (<code>src/paralelo/main.py</code>)</div>
<div class="code-block">{snippet_main}</div>

<div class="code-caption">Fragmento 2. Bucle del worker: intercambio de halos, barrera, telemetría y Lock final (<code>src/paralelo/worker.py</code>)</div>
<div class="code-block">{snippet_worker}</div>

<div class="code-caption">Fragmento 3. Consumidor de telemetría con suma determinista por paso y worker_id (<code>src/paralelo/telemetry.py</code>)</div>
<div class="code-block">{snippet_telemetry}</div>

<h2>4.3 Verificación en Consola (Pruebas y Ejecución Real)</h2>
<p>
  Las 11 pruebas automatizadas en <code>tests/test_equivalence.py</code> validaron reproducibilidad por
  semilla, beneficio de la prohibición en las tres especies, filas no divisibles (<code>25 &times; 19</code>),
  <code>workers &gt; rows</code>, <code>steps = 0</code>, exportación CSV y equivalencia numérica exacta para
  1, 2, 4 y 8 procesos.
</p>

<div class="terminal">
  <div class="terminal-bar">Windows PowerShell</div>
  <pre>{cli_capture}</pre>
</div>

<div class="terminal">
  <div class="terminal-bar">macOS Terminal (Apple M1)</div>
  <pre>{cli_capture_mac}</pre>
</div>

<!-- ==================== 5. EVALUACIÓN DEL DESEMPEÑO ==================== -->
<h1>5. Evaluación del Desempeño</h1>

<h2>5.1 Hardware de Pruebas y Metodología Experimental</h2>
<p>
  Las mediciones se realizaron en <strong>dos equipos</strong> con la misma carga y la misma semilla, para
  comparar cómo escala el mismo programa en arquitecturas distintas:
</p>
<table>
  <thead>
    <tr><th>Equipo</th><th>Procesador</th><th>Núcleos</th><th>RAM</th><th>Sistema</th><th>Python</th></tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>A</strong></td>
      <td>{html.escape(hw_win.get('Procesador', ''))}</td>
      <td>{html.escape(hw_win.get('Núcleos', ''))}</td>
      <td>{html.escape(hw_win.get('Memoria RAM', ''))}</td>
      <td class="mono">{html.escape(hw_win.get('Sistema', ''))}</td>
      <td class="mono">{html.escape(hw_win.get('Python', ''))}</td>
    </tr>
    <tr>
      <td><strong>B</strong></td>
      <td>{html.escape(hw_mac.get('Procesador', ''))}</td>
      <td>{html.escape(hw_mac.get('Núcleos', ''))} (4 de rendimiento + 4 de eficiencia)</td>
      <td>{html.escape(hw_mac.get('Memoria RAM', ''))}</td>
      <td class="mono">{html.escape(hw_mac.get('Sistema', ''))}</td>
      <td class="mono">{html.escape(hw_mac.get('Python', ''))}</td>
    </tr>
  </tbody>
</table>
<p>
  Se utilizó la grilla de <code>150 &times; 150</code> celdas durante <code>100</code> pasos con semilla fija
  <code>seed=42</code>, un calentamiento previo (<em>warmup</em>) de 1 paso y el promedio de
  <strong>5 corridas</strong> independientes por configuración (secuencial puro y paralelo con 1, 2, 4 y 8
  procesos). En ambos equipos el resultado ecológico es idéntico (misma población final), lo que confirma que
  el modelo es determinista y portable.
</p>

<div class="formula-box">
  <span style="white-space:nowrap;">Speedup: &nbsp; <em>S</em>(<em>N</em>) = <em>T</em><sub>sec</sub> / <em>T</em><sub><em>N</em></sub></span>
  &nbsp;&nbsp;&nbsp;|&nbsp;&nbsp;&nbsp;
  <span style="white-space:nowrap;">Eficiencia: &nbsp; <em>E</em>(<em>N</em>) = <em>S</em>(<em>N</em>) / <em>N</em></span>
  &nbsp;&nbsp;&nbsp;|&nbsp;&nbsp;&nbsp;
  <span style="white-space:nowrap;">Ley de Amdahl: &nbsp; <em>S</em>(<em>N</em>) &le; 1 / [ &gamma; + (1 &minus; &gamma;) / <em>N</em> ]</span>
</div>

<h2>5.2 Resultados Cuantitativos de Rendimiento y Gráficas</h2>
<h3>Equipo A — {html.escape(hw_win.get('Procesador', ''))}</h3>
<table>
  <thead>
    <tr>
      <th>Configuración</th>
      <th class="num">Procesos (N)</th>
      <th class="num">Tiempo Promedio (s)</th>
      <th class="num">Desv. Est. &sigma; (s)</th>
      <th class="num">Speedup S(N)</th>
      <th class="num">Eficiencia E(N)</th>
    </tr>
  </thead>
  <tbody>
    {bench_table_win_html}
  </tbody>
</table>

<h3>Equipo B — {html.escape(hw_mac.get('Procesador', ''))}</h3>
<table>
  <thead>
    <tr>
      <th>Configuración</th>
      <th class="num">Procesos (N)</th>
      <th class="num">Tiempo Promedio (s)</th>
      <th class="num">Desv. Est. &sigma; (s)</th>
      <th class="num">Speedup S(N)</th>
      <th class="num">Eficiencia E(N)</th>
    </tr>
  </thead>
  <tbody>
    {bench_table_mac_html}
  </tbody>
</table>

<figure>
  <img src="{img_compare}" alt="Comparación de tiempo y speedup entre equipos">
  <figcaption>Figura 3. Tiempo promedio (± desviación estándar, izquierda) y speedup frente al ideal lineal (derecha) en ambos equipos. Bases secuenciales: A = {t_seq_win:.2f} s, B = {t_seq_mac:.2f} s.</figcaption>
</figure>

<h2>5.3 Dinámica Poblacional Ecológica (Sin Regulación vs. Prohibición)</h2>
<p>
  Al ejecutar la simulación durante 100 pasos desde una población inicial conjunta de
  <strong>{eco_start['sin_ban_total']:,.1f}</strong> individuos, mantener el diclofenaco sin restricciones
  provoca un colapso del <strong>{collapse_pct:.2f}&nbsp;%</strong> (quedando apenas
  <strong>{eco_end['sin_ban_total']:,.1f}</strong> aves). Al introducir la prohibición en el paso 20 y
  sustituirlo por meloxicam, las tres especies detienen la caída y alcanzan
  <strong>{eco_end['con_ban_total']:,.1f}</strong> individuos al paso 100
  (<strong>{recovery_ratio:.1f} veces</strong> más población sobreviviente).
</p>

<table>
  <thead>
    <tr>
      <th>Especie</th>
      <th class="num">Población Inicial (t=0)</th>
      <th class="num">Final Sin Prohibición</th>
      <th class="num">Final Con Prohibición (paso 20)</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><em>Gyps bengalensis</em></td>
      <td class="num">{eco_start['sin_ban_V_bengalensis']:,.1f}</td>
      <td class="num">{eco_end['sin_ban_V_bengalensis']:,.1f}</td>
      <td class="num">{eco_end['con_ban_V_bengalensis']:,.1f}</td>
    </tr>
    <tr>
      <td><em>Gyps indicus</em></td>
      <td class="num">{eco_start['sin_ban_V_indicus']:,.1f}</td>
      <td class="num">{eco_end['sin_ban_V_indicus']:,.1f}</td>
      <td class="num">{eco_end['con_ban_V_indicus']:,.1f}</td>
    </tr>
    <tr>
      <td><em>Gyps tenuirostris</em></td>
      <td class="num">{eco_start['sin_ban_V_tenuirostris']:,.1f}</td>
      <td class="num">{eco_end['sin_ban_V_tenuirostris']:,.1f}</td>
      <td class="num">{eco_end['con_ban_V_tenuirostris']:,.1f}</td>
    </tr>
    <tr>
      <td><strong>Total del género <em>Gyps</em></strong></td>
      <td class="num"><strong>{eco_start['sin_ban_total']:,.1f}</strong></td>
      <td class="num"><strong>{eco_end['sin_ban_total']:,.1f}</strong></td>
      <td class="num"><strong>{eco_end['con_ban_total']:,.1f}</strong></td>
    </tr>
  </tbody>
</table>

<figure>
  <img src="{img_ecology}" alt="Curva de dinámica poblacional ecológica">
  <figcaption>Figura 4. Evolución temporal total (izquierda) y por especie (derecha) comparando el escenario con diclofenaco activo frente a su prohibición en el paso 20.</figcaption>
</figure>

<h2>5.4 Análisis Crítico mediante la Ley de Amdahl y Hardware</h2>
<ul>
  <li>
    <strong>Fracción secuencial efectiva (&gamma;):</strong> con el speedup de 4 procesos
    (<em>S</em>(4) = <strong>{s_win[4]:.2f}x</strong> en A y <strong>{s_mac[4]:.2f}x</strong> en B) la Ley de
    Amdahl (Amdahl, 1967) da &gamma; &approx; <strong>{gamma_win * 100:.1f}&nbsp;%</strong> en A y
    <strong>{gamma_mac * 100:.1f}&nbsp;%</strong> en B, es decir, una cota de
    <em>S</em><sub>m&aacute;x</sub> &approx; <strong>{smax_win:.2f}x</strong> y <strong>{smax_mac:.2f}x</strong>.
    Esa fracción agrupa la creación de procesos con <code>spawn</code> (en Windows ~0.38&nbsp;s con 1&ndash;4
    procesos y ~0.58&nbsp;s con 8), la copia inicial a memoria compartida, las 100 esperas en
    <code>Barrier</code> y la agregación de telemetría. En B pesa más porque el cómputo es más corto
    ({t_seq_mac:.2f}&nbsp;s secuencial), así que el costo fijo es una parte mayor del total.
  </li>
  <li>
    <strong>Escalado en 1 y 2 procesos:</strong> con 1 proceso paralelo se obtuvo <em>S</em>(1) =
    <strong>{s_win[1]:.2f}x</strong> en A y <strong>{s_mac[1]:.2f}x</strong> en B (la sobrecarga de coordinación
    queda dentro de la desviación estándar o es menor al 5&nbsp;%). Con 2 procesos se alcanzó
    <em>S</em>(2) = <strong>{s_win[2]:.2f}x</strong> en A y <strong>{s_mac[2]:.2f}x</strong> en B, con
    eficiencias de 95.5&nbsp;% y {e_mac[2]:.1f}&nbsp;%.
  </li>
  <li>
    <strong>De 4 a 8 procesos en el equipo A:</strong> el máximo ocurre con 4 procesos (2.84&nbsp;s,
    <em>S</em> = {s_win[4]:.2f}x) y baja con 8 (3.38&nbsp;s, <em>S</em> = {s_win[8]:.2f}x, eficiencia
    27.2&nbsp;%). El Intel Core i7-7700HQ tiene <strong>4 núcleos físicos</strong> y 8 hilos lógicos por
    <em>Hyper-Threading</em>: al duplicar los <em>workers</em> no se añaden unidades de cómputo completas, sino
    que compiten por las mismas canalizaciones y cachés, mientras el costo de <code>spawn</code> y la barrera de
    8 participantes aumentan.
  </li>
  <li>
    <strong>De 4 a 8 procesos en el equipo B:</strong> el tiempo se queda igual
    ({t_mac[4]:.2f}&nbsp;s con 4 y {t_mac[8]:.2f}&nbsp;s con 8, <em>S</em> = {s_mac[4]:.2f}x contra {s_mac[8]:.2f}x) y la
    eficiencia cae a {e_mac[8]:.1f}&nbsp;%. El M1 tiene 8 núcleos físicos, pero 4 son de rendimiento y 4 de
    eficiencia: el reparto en franjas iguales hace que la barrera espere al proceso más lento, de modo que los
    núcleos de eficiencia no suman aceleración. A diferencia de A, aquí 8 procesos no empeoran el tiempo.
  </li>
  <li>
    <strong>Comparación entre equipos:</strong> B es ~{t_seq_win / t_seq_mac:.1f} veces más rápido en
    secuencial ({t_seq_mac:.2f}&nbsp;s contra {t_seq_win:.2f}&nbsp;s) y alcanza más speedup con 4 procesos
    ({s_mac[4]:.2f}x contra {s_win[4]:.2f}x). En ambos equipos pasar de 4 a 8 procesos no mejora el
    tiempo, y 4 coincide con el número de núcleos "fuertes" de cada uno.
  </li>
</ul>

<!-- ==================== 6. CONCLUSIONES ==================== -->
<h1>6. Conclusiones</h1>
<p>
  El proyecto cumplió con los requisitos técnicos, ecológicos y experimentales del curso. Se eludió el GIL de
  CPython y se obtuvo aceleración real: hasta <strong>{s_win[4]:.2f}x</strong> en el equipo A (de
  {t_seq_win:.2f}&nbsp;s a 2.84&nbsp;s) y hasta <strong>{s_mac[4]:.2f}x</strong> en el equipo B (de
  {t_seq_mac:.2f}&nbsp;s a {t_mac[4]:.2f}&nbsp;s), combinando descomposición de dominio sobre memoria
  compartida, intercambio mínimo de halos tras una barrera y un pipeline Productor-Consumidor, con exactamente
  los mismos resultados numéricos que el modelo secuencial en las 11 pruebas automatizadas y en ambos equipos.
</p>
<p>
  En el plano de ingeniería de software, la medición empírica permitió identificar que el acceso directo por
  celda a objetos <code>memoryview</code> introducía sobrecarga interpretativa frente a listas nativas, lo
  que motivó una arquitectura híbrida (cómputo en buffers locales + sincronización de bordes en
  <code>SharedMemory</code>). Asimismo, el retroceso al escalar de 4 a 8 procesos confirmó experimentalmente
  los límites impuestos por la Ley de Amdahl y por el uso de hilos lógicos SMT/<em>Hyper-Threading</em> en
  cargas intensivas de CPU.
</p>
<p class="keep-with-next"><strong>Trabajo Futuro:</strong></p>
<ul>
  <li>
    <strong>Aceleración del núcleo numérico:</strong> compilar <code>step_rows()</code> con
    <strong>Cython</strong> o <strong>Numba</strong> (o portarlo a kernels masivamente paralelos en
    <strong>CUDA / OpenCL</strong>) para simular grillas continentales de <code>1000 &times; 1000</code>
    durante 3,650 días (10 años ecológicos).
  </li>
  <li>
    <strong>Balanceo dinámico de carga:</strong> incorporar esquemas de reparto adaptativo o
    <em>work-stealing</em> para escenarios donde ciertas regiones vacías de la grilla puedan omitirse.
  </li>
  <li>
    <strong>Paralelismo distribuido:</strong> extender el intercambio de halos mediante <strong>MPI</strong>
    (<code>mpi4py</code>) para ejecutar en clústeres multinodo más allá de la memoria compartida local.
  </li>
</ul>

<!-- ==================== 7. REFERENCIAS ==================== -->
<h1>7. Referencias</h1>

<p class="apa-ref">
  Amdahl, G. M. (1967). Validity of the single processor approach to achieving large scale computing capabilities.
  <em>Proceedings of the April 18–20, 1967, Spring Joint Computer Conference (AFIPS '67)</em>, 483–485.
  https://doi.org/10.1145/1465482.1465560
</p>

<p class="apa-ref">
  Green, R. E., Newton, I., Shultz, S., Cunningham, A. A., Gilbert, M., Pain, D. J., &amp; Prakash, V. (2004).
  Diclofenac poisoning as a cause of vulture population declines across the Indian subcontinent.
  <em>Journal of Applied Ecology</em>, <em>41</em>(5), 793–800.
  https://doi.org/10.1111/j.0021-8901.2004.00954.x
</p>

<p class="apa-ref">
  Herlihy, M., &amp; Shavit, N. (2012). <em>The art of multiprocessor programming</em> (ed. rev.).
  Morgan Kaufmann.
</p>

<p class="apa-ref">
  Oaks, J. L., Gilbert, M., Virani, M. Z., Watson, R. T., Meteyer, C. U., Rideout, B. A., Shivaprasad, H. L.,
  Ahmed, S., Chaudhry, M. J. I., Arshad, M., Mahmood, S., Ali, A., &amp; Khan, A. A. (2004). Diclofenac
  residues as the cause of vulture population decline in Pakistan. <em>Nature</em>, <em>427</em>(6975),
  630–633. https://doi.org/10.1038/nature02317
</p>

<p class="apa-ref">
  Pacheco, P. S. (2011). <em>An introduction to parallel programming</em>. Morgan Kaufmann.
</p>

<p class="apa-ref">
  Prakash, V., Pain, D. J., Cunningham, A. A., Donald, P. F., Prakash, N., Verma, A., Gargi, R., Sivakumar, S.,
  &amp; Rahmani, A. R. (2003). Catastrophic collapse of Indian white-backed <em>Gyps bengalensis</em> and
  long-billed <em>Gyps indicus</em> vulture populations. <em>Biological Conservation</em>, <em>109</em>(3),
  381–390. https://doi.org/10.1016/S0006-3207(02)00164-7
</p>

<p class="apa-ref">
  Python Software Foundation. (2026). <em>multiprocessing — Process-based parallelism &amp; shared_memory</em>.
  Documentación oficial de Python 3.14. https://docs.python.org/3/library/multiprocessing.html
</p>

<p class="apa-ref">
  Swan, G., Naidoo, V., Cuthbert, R., Green, R. E., Pain, D. J., Swarup, D., Prakash, V., Taggart, M.,
  Bekker, L., Das, D., Diekmann, J., Diekmann, M., Killian, E., Meharg, A., Patra, R. C., Saini, M., &amp;
  Wolter, K. (2006). Removing the threat of diclofenac to critically endangered Asian vultures.
  <em>PLoS Biology</em>, <em>4</em>(3), e66. https://doi.org/10.1371/journal.pbio.0040066
</p>

</body>
</html>
"""


def compile_pdf(output_pdf: Path, keep_html: bool = False) -> Path:
    output_pdf.parent.mkdir(parents=True, exist_ok=True)
    html_path = output_pdf.with_suffix(".html")
    html_path.write_text(build_html(), encoding="utf-8")

    browser = _find_headless_browser()
    cmd = [
        str(browser),
        "--headless=new",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--print-to-pdf={output_pdf.resolve()}",
        html_path.resolve().as_uri(),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0 or not output_pdf.exists() or output_pdf.stat().st_size == 0:
        raise RuntimeError(
            f"Error al compilar PDF con {browser.name} (código {proc.returncode}): "
            f"{proc.stderr or proc.stdout}"
        )

    if not keep_html and html_path.exists():
        html_path.unlink()
    return output_pdf


def main() -> None:
    parser = argparse.ArgumentParser(description="Genera el Documento Técnico PDF del proyecto.")
    parser.add_argument("--output", type=Path, default=DEFAULT_PDF)
    parser.add_argument("--keep-html", action="store_true")
    args = parser.parse_args()

    pdf_path = compile_pdf(args.output, keep_html=args.keep_html)
    print(f"PDF generado en {pdf_path} ({pdf_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
