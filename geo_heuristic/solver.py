from common.graph import validar_y_evaluar
from common.pareto import filtrar_pareto


def _maximos_aristas(instancia):
    max_d = 1e-9
    max_r = 1e-9
    max_c = 1e-9
    for u, vecinos in instancia["edges"].items():
        for v, arista in vecinos.items():
            if u == v:
                continue
            if arista["distance"] > max_d:
                max_d = arista["distance"]
            if arista["risk"] > max_r:
                max_r = arista["risk"]
            if arista["consumption"] > max_c:
                max_c = arista["consumption"]
    return max_d, max_r, max_c


def _puntuacion(arista, pesos, maximos):
    wd, wr, wc = pesos
    md, mr, mc = maximos
    nd = arista["distance"] / md
    nr = arista["risk"] / mr
    nc = arista["consumption"] / mc
    return wd * nd + wr * nr + wc * nc


def _mejor_estacion(instancia, actual, bateria, pesos, maximos, eps=1e-9):
    mejor_id = None
    mejor_score = float("inf")
    for est in instancia["chargers"]:
        arista = instancia["edges"].get(actual, {}).get(est)
        if arista is None:
            continue
        if bateria + eps >= arista["consumption"]:
            score = _puntuacion(arista, pesos, maximos)
            if score < mejor_score:
                mejor_score = score
                mejor_id = est
    return mejor_id


def _construir_ruta_voraz(instancia, pesos, maximos, eps=1e-9):
    hub = instancia["hub_id"]
    pendientes = set(instancia["deliveries"])
    ruta = [hub]
    actual = hub
    bateria = instancia["battery_capacity"]
    seguridad = 10000

    while pendientes:
        seguridad -= 1
        if seguridad <= 0:
            return None

        # Destinos alcanzables manteniendo margen para ir después a recarga o hub
        candidatos = []
        for dest in pendientes:
            arista = instancia["edges"].get(actual, {}).get(dest)
            if arista is None:
                continue
            consumo = arista["consumption"]
            margen_tras_llegar = instancia["min_safe_consumption"].get(dest, float("inf"))
            if bateria + eps >= consumo + margen_tras_llegar:
                candidatos.append((_puntuacion(arista, pesos, maximos), dest, arista))

        if candidatos:
            candidatos.sort(key=lambda item: item[0])
            _, siguiente, arista = candidatos[0]
            ruta.append(siguiente)
            bateria -= arista["consumption"]
            actual = siguiente
            pendientes.remove(siguiente)
        else:
            # Desviar a una estación de recarga para poder seguir
            est = _mejor_estacion(instancia, actual, bateria, pesos, maximos, eps)
            if est is None:
                return None
            arista_est = instancia["edges"][actual][est]
            ruta.append(est)
            bateria = instancia["battery_capacity"]
            actual = est

    # Regreso al hub: si no alcanza directo, pasar por estación
    arista_hub = instancia["edges"].get(actual, {}).get(hub)
    if arista_hub is None or bateria + eps < arista_hub["consumption"]:
        est = _mejor_estacion(instancia, actual, bateria, pesos, maximos, eps)
        if est is None:
            return None
        ruta.append(est)
        actual = est
        arista_hub = instancia["edges"].get(actual, {}).get(hub)
        if arista_hub is None or instancia["battery_capacity"] + eps < arista_hub["consumption"]:
            return None

    ruta.append(hub)
    return ruta


def _rejilla_pesos():
    pesos = []
    pasos = [0.0, 0.25, 0.5, 0.75, 1.0]
    for wd in pasos:
        for wr in pasos:
            for wc in pasos:
                if wd == 0.0 and wr == 0.0 and wc == 0.0:
                    continue
                total = wd + wr + wc
                pesos.append((wd / total, wr / total, wc / total))
    return pesos


def resolver_geo_heuristica(instancia):
    maximos = _maximos_aristas(instancia)
    candidatas = []

    for pesos in _rejilla_pesos():
        ruta = _construir_ruta_voraz(instancia, pesos, maximos)
        if ruta is None:
            continue
        try:
            objs = validar_y_evaluar(instancia, ruta, comprobar_geometria=True)
        except ValueError:
            continue
        candidatas.append({"route": ruta, "objectives": objs})

    return filtrar_pareto(candidatas)
