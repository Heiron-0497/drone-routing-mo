import argparse
import json
import time
import tracemalloc
from pathlib import Path

from common.graph import cargar_instancia
from common.metrics import (
    diversidad_frente,
    hipervolumen_3d,
    limites_globales,
    normalizar_frente,
)
from exact_bb.solver import resolver_branch_and_bound
from geo_heuristic.solver import resolver_geo_heuristica
from metaheuristic.solver import resolver_simulated_annealing


def medir_algoritmo(fn):
    tracemalloc.start()
    t0 = time.perf_counter()
    res = fn()
    tiempo = time.perf_counter() - t0
    _, pico_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return res, tiempo, pico_bytes / 1024.0


def main():
    parser = argparse.ArgumentParser(
        description="Planificación multiobjetivo de rutas de drones urbanos."
    )
    parser.add_argument(
        "--instance",
        default="instances/n15.json",
        help="Ruta al archivo JSON de la instancia.",
    )
    parser.add_argument(
        "--seed", type=int, default=42, help="Semilla para la metaheurística."
    )
    parser.add_argument(
        "--time-limit",
        type=float,
        default=10.0,
        help="Tiempo máximo en segundos para exact_bb.",
    )
    parser.add_argument(
        "--output",
        default="",
        help="Ruta opcional para guardar resultados en JSON.",
    )
    args = parser.parse_args()

    instancia = cargar_instancia(args.instance)
    print(
        f"Instancia: {instancia['name']} | Destinos: {len(instancia['deliveries'])} | "
        f"Estaciones: {len(instancia['chargers'])} | No-fly: {len(instancia['no_fly_polygons'])}"
    )

    frente_geo, t_geo, mem_geo = medir_algoritmo(
        lambda: resolver_geo_heuristica(instancia)
    )
    frente_sa, t_sa, mem_sa = medir_algoritmo(
        lambda: resolver_simulated_annealing(instancia, seed=args.seed)
    )
    (frente_bb, info_bb), t_bb, mem_bb = medir_algoritmo(
        lambda: resolver_branch_and_bound(
            instancia, time_limit=args.time_limit, devolver_info=True
        )
    )

    frentes = {
        "geo_heuristic": frente_geo,
        "metaheuristic": frente_sa,
        "exact_bb": frente_bb,
    }
    tiempos = {"geo_heuristic": t_geo, "metaheuristic": t_sa, "exact_bb": t_bb}
    memorias = {"geo_heuristic": mem_geo, "metaheuristic": mem_sa, "exact_bb": mem_bb}

    mins, maxs = limites_globales(frentes)

    print("\nResumen comparativo:")
    print(
        f"{'Algoritmo':<15} {'Tiempo(s)':>10} {'Mem(KB)':>10} "
        f"{'Frente':>7} {'HV':>9} {'Div':>9} {'Estado':>10}"
    )
    print("-" * 76)

    salida_json = {"instance": instancia["name"], "algorithms": {}}

    for nombre in ["geo_heuristic", "metaheuristic", "exact_bb"]:
        pts_norm = normalizar_frente(frentes[nombre], mins, maxs)
        hv = hipervolumen_3d(pts_norm)
        div = diversidad_frente(pts_norm)
        estado = info_bb["status"] if nombre == "exact_bb" else "ok"

        print(
            f"{nombre:<15} {tiempos[nombre]:>10.4f} {memorias[nombre]:>10.1f} "
            f"{len(frentes[nombre]):>7d} {hv:>9.4f} {div:>9.4f} {estado:>10}"
        )

        salida_json["algorithms"][nombre] = {
            "time_s": tiempos[nombre],
            "peak_memory_kb": memorias[nombre],
            "hypervolume": hv,
            "diversity": div,
            "status": estado,
            "pareto_front": frentes[nombre],
        }

    if args.output:
        Path(args.output).write_text(
            json.dumps(salida_json, indent=2), encoding="utf-8"
        )
        print(f"\nResultados guardados en {args.output}")


if __name__ == "__main__":
    main()
