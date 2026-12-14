import math
import time

from common.graph import validar_y_evaluar
from common.pareto import domina_o_igual, filtrar_pareto, insertar_en_frente
from geo_heuristic.solver import resolver_geo_heuristica

EPS = 1e-9


def _precalcular_cotas(instancia):
    min_d = {}
    min_r = {}
    min_c = {}

    for u, vecinos in instancia["edges"].items():
        if not vecinos:
            min_d[u] = 0.0
            min_r[u] = 0.0
            min_c[u] = 0.0
        else:
            min_d[u] = min(e["distance"] for e in vecinos.values())
            min_r[u] = min(e["risk"] for e in vecinos.values())
            min_c[u] = min(e["consumption"] for e in vecinos.values())

    return min_d, min_r, min_c


def _esta_podado(frente, cota):
    # Si alguna solución ya encontrada es igual o mejor en los 3 objetivos, podamos
    for sol in frente:
        if domina_o_igual(sol["objectives"], cota):
            return True
    return False


def resolver_branch_and_bound(
    instancia, time_limit=10.0, usar_warm_start=True, devolver_info=False
):
    hub = instancia["hub_id"]
    destinos = instancia["deliveries"]
    estaciones = instancia["chargers"]
    bateria_max = instancia["battery_capacity"]
    aristas = instancia["edges"]
    min_seguro = instancia["min_safe_consumption"]
    nodos = instancia["nodes"]

    min_d, min_r, min_c = _precalcular_cotas(instancia)

    # Ordenar vecinos por distancia para encontrar buenas soluciones antes y podar más
    destinos_ordenados = {
        u: sorted(
            [d for d in destinos if d != u and d in aristas.get(u, {})],
            key=lambda v: aristas[u][v]["distance"],
        )
        for u in nodos
    }
    estaciones_ordenadas = {
        u: sorted(
            [c for c in estaciones if c != u and c in aristas.get(u, {})],
            key=lambda v: aristas[u][v]["distance"],
        )
        for u in nodos
    }

    # Inicializamos el frente con la heurística geométrica (warm-start)
    frente = list(resolver_geo_heuristica(instancia)) if usar_warm_start else []

    inicio = time.perf_counter()
    stats = {
        "status": "optimal",
        "nodes_explored": 0,
        "nodes_pruned": 0,
        "elapsed": 0.0,
    }
    timeout = False

    ruta = [hub]
    visitados = set()

    def backtrack(actual, bateria, dist, riesgo, recargas, sum_d, sum_r, sum_c):
        nonlocal timeout
        if timeout:
            return

        stats["nodes_explored"] += 1
        if (stats["nodes_explored"] & 511) == 0:
            if time.perf_counter() - inicio >= time_limit:
                timeout = True
                stats["status"] = "timeout"
                return

        # Caso base: ya hemos visitado todos los destinos, toca volver al hub
        if len(visitados) == len(destinos):
            arista_hub = aristas.get(actual, {}).get(hub)
            if arista_hub is not None and bateria + EPS >= arista_hub["consumption"]:
                sol = {
                    "route": ruta + [hub],
                    "objectives": (
                        dist + arista_hub["distance"],
                        riesgo + arista_hub["risk"],
                        recargas,
                    ),
                }
                insertar_en_frente(frente, sol)

            # Si no llegamos directo al hub, probamos volver pasando por una estación
            if arista_hub is None or bateria + EPS < arista_hub["consumption"]:
                for est in estaciones_ordenadas[actual]:
                    a_est = aristas[actual][est]
                    est_hub = aristas.get(est, {}).get(hub)
                    if est_hub is None:
                        continue
                    if (
                        bateria + EPS >= a_est["consumption"]
                        and bateria_max + EPS >= est_hub["consumption"]
                    ):
                        sol = {
                            "route": ruta + [est, hub],
                            "objectives": (
                                dist + a_est["distance"] + est_hub["distance"],
                                riesgo + a_est["risk"] + est_hub["risk"],
                                recargas + 1,
                            ),
                        }
                        insertar_en_frente(frente, sol)
            return

        # Cota inferior vectorial admisible: (distancia, riesgo, recargas)
        lb_d = dist + min_d[actual] + sum_d
        lb_r = riesgo + min_r[actual] + sum_r
        lb_c = min_c[actual] + sum_c
        deficit = lb_c - bateria
        rec_extra = (
            math.ceil((deficit - EPS) / bateria_max) if deficit > EPS else 0
        )
        lb_rec = recargas + rec_extra

        if _esta_podado(frente, (lb_d, lb_r, lb_rec)):
            stats["nodes_pruned"] += 1
            return

        # Rama 1: intentar ir a cada destino aún no visitado
        for dest in destinos_ordenados[actual]:
            if dest in visitados:
                continue
            arista = aristas[actual][dest]
            nueva_bat = bateria - arista["consumption"]
            if nueva_bat + EPS < min_seguro[dest]:
                continue

            visitados.add(dest)
            ruta.append(dest)
            backtrack(
                dest,
                nueva_bat,
                dist + arista["distance"],
                riesgo + arista["risk"],
                recargas,
                sum_d - min_d[dest],
                sum_r - min_r[dest],
                sum_c - min_c[dest],
            )
            ruta.pop()
            visitados.remove(dest)
            if timeout:
                return

        # Rama 2: pasar por una estación de recarga (solo si salimos de un destino)
        if nodos[actual]["kind"] == "delivery" and bateria < bateria_max - EPS:
            for est in estaciones_ordenadas[actual]:
                arista = aristas[actual][est]
                if bateria + EPS < arista["consumption"]:
                    continue

                ruta.append(est)
                backtrack(
                    est,
                    bateria_max,
                    dist + arista["distance"],
                    riesgo + arista["risk"],
                    recargas + 1,
                    sum_d,
                    sum_r,
                    sum_c,
                )
                ruta.pop()
                if timeout:
                    return

    sum_d_ini = sum(min_d[d] for d in destinos)
    sum_r_ini = sum(min_r[d] for d in destinos)
    sum_c_ini = sum(min_c[d] for d in destinos)

    backtrack(hub, bateria_max, 0.0, 0.0, 0, sum_d_ini, sum_r_ini, sum_c_ini)
    stats["elapsed"] = time.perf_counter() - inicio

    validas = []
    for sol in filtrar_pareto(frente):
        objs = validar_y_evaluar(instancia, sol["route"], comprobar_geometria=True)
        validas.append({"route": sol["route"], "objectives": objs})

    frente_final = filtrar_pareto(validas)
    if devolver_info:
        return frente_final, stats
    return frente_final
