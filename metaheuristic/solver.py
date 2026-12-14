import math
import random

from common.graph import validar_y_evaluar
from common.pareto import filtrar_pareto, insertar_en_frente
from geo_heuristic.solver import resolver_geo_heuristica

EPS = 1e-9


def _elegir_estacion(instancia, actual, objetivo, bateria, pesos, prohibidas):
    wd, wr, _ = pesos
    mejor_con_llegada = None
    mejor_score_llegada = float("inf")
    mejor_acercamiento = None
    mejor_dist_acerc = float("inf")

    bateria_max = instancia["battery_capacity"]
    margen_obj = instancia["min_safe_consumption"].get(objetivo, 0.0)

    for est in instancia["chargers"]:
        if est == actual or est in prohibidas:
            continue

        a_est = instancia["edges"].get(actual, {}).get(est)
        est_obj = instancia["edges"].get(est, {}).get(objetivo)
        if a_est is None or est_obj is None:
            continue
        if bateria + EPS < a_est["consumption"]:
            continue

        if bateria_max + EPS >= est_obj["consumption"] + margen_obj:
            score = (
                wd * (a_est["distance"] + est_obj["distance"])
                + wr * (a_est["risk"] + est_obj["risk"])
            )
            if score < mejor_score_llegada:
                mejor_score_llegada = score
                mejor_con_llegada = est
        else:
            if est_obj["distance"] < mejor_dist_acerc:
                mejor_dist_acerc = est_obj["distance"]
                mejor_acercamiento = est

    if mejor_con_llegada is not None:
        return mejor_con_llegada
    return mejor_acercamiento


def _decodificar_permutacion(instancia, orden_destinos, pesos):
    hub = instancia["hub_id"]
    bateria_max = instancia["battery_capacity"]
    ruta = [hub]
    actual = hub
    bateria = bateria_max
    dist_tot = 0.0
    riesgo_tot = 0.0
    recargas = 0

    for dest in orden_destinos:
        usadas_en_tramo = set()
        margen = instancia["min_safe_consumption"].get(dest, float("inf"))

        while True:
            arista = instancia["edges"].get(actual, {}).get(dest)
            if arista is not None and bateria + EPS >= arista["consumption"] + margen:
                break

            est = _elegir_estacion(
                instancia, actual, dest, bateria, pesos, usadas_en_tramo
            )
            if est is None:
                return None

            arista_est = instancia["edges"][actual][est]
            ruta.append(est)
            dist_tot += arista_est["distance"]
            riesgo_tot += arista_est["risk"]
            recargas += 1
            bateria = bateria_max
            actual = est
            usadas_en_tramo.add(est)

        arista = instancia["edges"][actual][dest]
        ruta.append(dest)
        dist_tot += arista["distance"]
        riesgo_tot += arista["risk"]
        bateria -= arista["consumption"]
        actual = dest

    usadas_vuelta = set()
    while True:
        arista_hub = instancia["edges"].get(actual, {}).get(hub)
        if arista_hub is not None and bateria + EPS >= arista_hub["consumption"]:
            break

        est = _elegir_estacion(instancia, actual, hub, bateria, pesos, usadas_vuelta)
        if est is None:
            return None

        arista_est = instancia["edges"][actual][est]
        ruta.append(est)
        dist_tot += arista_est["distance"]
        riesgo_tot += arista_est["risk"]
        recargas += 1
        bateria = bateria_max
        actual = est
        usadas_vuelta.add(est)

    arista_hub = instancia["edges"][actual][hub]
    ruta.append(hub)
    dist_tot += arista_hub["distance"]
    riesgo_tot += arista_hub["risk"]

    return {"route": ruta, "objectives": (dist_tot, riesgo_tot, recargas)}


def _generar_vecino(perm, rng):
    n = len(perm)
    if n < 2:
        return list(perm)

    nueva = list(perm)
    movimiento = rng.random()

    if movimiento < 0.55:
        i, j = sorted(rng.sample(range(n), 2))
        nueva[i : j + 1] = reversed(nueva[i : j + 1])
    elif movimiento < 0.80:
        i, j = rng.sample(range(n), 2)
        nueva[i], nueva[j] = nueva[j], nueva[i]
    else:
        i, j = rng.sample(range(n), 2)
        elem = nueva.pop(i)
        nueva.insert(j, elem)

    return nueva


def _energia(objetivos, pesos, escalas):
    return (
        pesos[0] * (objetivos[0] / escalas[0])
        + pesos[1] * (objetivos[1] / escalas[1])
        + pesos[2] * (objetivos[2] / escalas[2])
    )


def _extraer_orden_destinos(instancia, ruta):
    return [n for n in ruta if instancia["nodes"][n]["kind"] == "delivery"]


def resolver_simulated_annealing(
    instancia,
    seed=42,
    temp_inicial=0.20,
    temp_final=0.0005,
    alpha=0.9985,
):
    rng = random.Random(seed)
    destinos = list(instancia["deliveries"])
    frente = []

    # Semillas iniciales sacadas de la heurística geométrica para refinarlas
    base_geo = resolver_geo_heuristica(instancia)
    ordenes_base = [_extraer_orden_destinos(instancia, s["route"]) for s in base_geo]

    perfiles = [
        (1.0, 0.0, 0.0),
        (0.0, 1.0, 0.0),
        (0.2, 0.1, 0.7),
        (0.1, 0.2, 0.7),
        (0.5, 0.5, 0.0),
        (0.5, 0.2, 0.3),
        (0.2, 0.5, 0.3),
        (0.34, 0.33, 0.33),
    ]

    for idx, pesos in enumerate(perfiles):
        # Alternamos arranques refinando soluciones geométricas y arranques aleatorios
        if ordenes_base and idx % 2 == 0:
            perm_actual = list(ordenes_base[(idx // 2) % len(ordenes_base)])
        else:
            perm_actual = list(destinos)
            rng.shuffle(perm_actual)

        sol_actual = _decodificar_permutacion(instancia, perm_actual, pesos)
        if sol_actual is None:
            continue

        insertar_en_frente(frente, sol_actual)
        escalas = (
            max(sol_actual["objectives"][0], 1.0),
            max(sol_actual["objectives"][1], 1.0),
            max(float(sol_actual["objectives"][2]), 1.0),
        )
        e_actual = _energia(sol_actual["objectives"], pesos, escalas)
        temp = temp_inicial

        while temp > temp_final:
            perm_vecina = _generar_vecino(perm_actual, rng)
            sol_vecina = _decodificar_permutacion(instancia, perm_vecina, pesos)

            if sol_vecina is not None:
                entro_en_frente = insertar_en_frente(frente, sol_vecina)
                e_vecina = _energia(sol_vecina["objectives"], pesos, escalas)
                delta = e_vecina - e_actual

                if delta <= 0.0 or entro_en_frente:
                    aceptar = True
                else:
                    aceptar = rng.random() < math.exp(-delta / temp)

                if aceptar:
                    perm_actual = perm_vecina
                    sol_actual = sol_vecina
                    e_actual = e_vecina

            temp *= alpha

    validas = []
    for sol in filtrar_pareto(frente):
        objs = validar_y_evaluar(instancia, sol["route"], comprobar_geometria=True)
        validas.append({"route": sol["route"], "objectives": objs})

    return filtrar_pareto(validas)
