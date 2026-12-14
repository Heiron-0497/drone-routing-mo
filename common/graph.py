import json
import math
from pathlib import Path

from common.geometry import EPS, segmento_libre
from common.visibility import construir_aristas_visibilidad


def cargar_instancia(ruta_json):
    datos = json.loads(Path(ruta_json).read_text(encoding="utf-8"))

    nodos = {}
    hub_id = None
    destinos = []
    estaciones = []

    for item in datos["nodes"]:
        nid = int(item["id"])
        nodo = {
            "id": nid,
            "x": float(item["x"]),
            "y": float(item["y"]),
            "kind": item["kind"],
        }
        nodos[nid] = nodo
        if nodo["kind"] == "hub":
            hub_id = nid
        elif nodo["kind"] == "delivery":
            destinos.append(nid)
        elif nodo["kind"] == "charger":
            estaciones.append(nid)

    if hub_id is None:
        raise ValueError("La instancia no tiene nodo hub.")

    no_fly = [
        [(float(p[0]), float(p[1])) for p in poly]
        for poly in datos.get("no_fly_polygons", [])
    ]
    zonas_riesgo = [
        {
            "name": z.get("name", f"zona_{i}"),
            "polygon": [(float(p[0]), float(p[1])) for p in z["polygon"]],
            "multiplier": float(z["multiplier"]),
        }
        for i, z in enumerate(datos.get("risk_zones", []))
    ]

    riesgo_base = float(datos.get("base_risk_rate", 0.1))
    consumo_rate = float(datos.get("consumption_rate", 1.0))
    bateria_max = float(datos["battery_capacity"])

    coords = {nid: (n["x"], n["y"]) for nid, n in nodos.items()}
    aristas = construir_aristas_visibilidad(
        coords, no_fly, zonas_riesgo, riesgo_base, consumo_rate
    )

    # Consumo mínimo desde cada nodo hasta el hub o la estación más cercana
    puntos_seguros = [hub_id] + estaciones
    min_a_seguro = {}
    for nid in nodos:
        if nid in puntos_seguros:
            min_a_seguro[nid] = 0.0
        else:
            costes = [
                aristas[nid][t]["consumption"]
                for t in puntos_seguros
                if t in aristas[nid]
            ]
            min_a_seguro[nid] = min(costes) if costes else math.inf

    return {
        "name": datos.get("name", Path(ruta_json).stem),
        "nodes": nodos,
        "hub_id": hub_id,
        "deliveries": sorted(destinos),
        "chargers": sorted(estaciones),
        "battery_capacity": bateria_max,
        "base_risk_rate": riesgo_base,
        "consumption_rate": consumo_rate,
        "no_fly_polygons": no_fly,
        "risk_zones": zonas_riesgo,
        "edges": aristas,
        "min_safe_consumption": min_a_seguro,
    }


def validar_y_evaluar(instancia, ruta, comprobar_geometria=True):
    hub = instancia["hub_id"]
    if len(ruta) < 2 or ruta[0] != hub or ruta[-1] != hub:
        raise ValueError("La ruta debe empezar y terminar en el hub.")

    visitados = set()
    bateria = instancia["battery_capacity"]
    dist_total = 0.0
    riesgo_total = 0.0
    recargas = 0

    for i in range(len(ruta) - 1):
        u = ruta[i]
        v = ruta[i + 1]

        if i > 0 and u == hub:
            raise ValueError("El hub no puede ser un punto intermedio.")

        arista = instancia["edges"].get(u, {}).get(v)
        if arista is None:
            raise ValueError(f"No hay camino entre {u} y {v}.")

        if comprobar_geometria:
            pts = arista["waypoints"]
            for k in range(len(pts) - 1):
                if not segmento_libre(pts[k], pts[k + 1], instancia["no_fly_polygons"]):
                    raise ValueError(f"El tramo {u}->{v} cruza una zona no-fly.")

        if bateria + EPS < arista["consumption"]:
            raise ValueError(f"Sin batería en el tramo {u}->{v}.")

        bateria -= arista["consumption"]
        dist_total += arista["distance"]
        riesgo_total += arista["risk"]

        tipo_v = instancia["nodes"][v]["kind"]
        if tipo_v == "delivery":
            if v in visitados:
                raise ValueError(f"Destino {v} repetido.")
            visitados.add(v)
        elif tipo_v == "charger":
            recargas += 1
            bateria = instancia["battery_capacity"]

    if visitados != set(instancia["deliveries"]):
        raise ValueError("No se han visitado todos los destinos.")

    return (dist_total, riesgo_total, recargas)
