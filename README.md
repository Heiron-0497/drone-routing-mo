# Planificación multiobjetivo de rutas de drones en entornos urbanos

Práctica de **Diseño Avanzado de Algoritmos** (Actividad 2). Modela la planificación de entregas con drones como un problema de optimización combinatoria multiobjetivo sobre grafos dirigidos ponderados, minimizando simultáneamente:

1. **Distancia total** (f1)
2. **Riesgo acumulado** sobre zonas sensibles (f2)
3. **Número de paradas de recarga** (f3)

Respetando circuito Hamiltoniano sobre los destinos (inicio y fin en el hub central), autonomía de batería y evasión estricta de polígonos *no-fly* mediante test de intersección de segmentos y grafo de visibilidad.

## Estructura del repositorio

```text
drone-routing-mo/
├── common/             # Geometría 2D, grafo de visibilidad, Pareto y métricas (HV, diversidad)
├── exact_bb/           # Enfoque exacto: Backtracking / Branch-and-Bound multiobjetivo
├── geo_heuristic/      # Enfoque geométrico: visibilidad + construcción voraz multi-peso
├── metaheuristic/      # Enfoque metaheurístico: Simulated Annealing multiobjetivo
├── instances/          # Generador reproducible y datasets JSON (n10, n15, n20, n25)
├── experiments/        # Script de benchmarking (5 réplicas), CSVs y gráficas PNG
├── tests/              # Suite de pruebas unitarias e integración (pytest)
├── main.py             # Ejecutor unificado por línea de comandos
├── Makefile            # Automatización de ejecución, tests y experimentos
└── README.md
```

## Requisitos

- Python 3.11+ (probado en Python 3.15.3)
- Dependencias opcionales (solo para tests y gráficas; los algoritmos usan únicamente biblioteca estándar):

```bash
python -m venv .venv
# Windows (PowerShell): .\.venv\Scripts\Activate.ps1
# Linux/macOS:          source .venv/bin/activate
pip install pytest matplotlib
```

## Ejecución rápida

Con `make`:

```bash
make run INSTANCE=instances/n15.json
```

O directamente con Python:

```bash
python main.py --instance instances/n15.json --seed 42 --time-limit 10
```

## Tests y reproducibilidad de experimentos

```bash
# Ejecutar suite de pruebas (geometría, visibilidad, Pareto, instancias y algoritmos)
python -m pytest -v

# Regenerar las 4 instancias (semillas fijas 1010, 1015, 1020, 1025)
python -m instances.generate

# Lanzar campaña experimental completa (4 instancias x 3 algoritmos x 5 réplicas)
python -m experiments.run_benchmark
```

Los resultados en CSV y las gráficas (`tiempo_vs_n.png`, `hipervolumen.png`, `diversidad.png`, `pareto_n15.png` y `mapa_n15.png`) se guardan en `experiments/results/`.
