import heapq
import math

from common.geometry import (
    distancia,
    fraccion_en_zona,
    puntos_rodeo_poligono,
    segmento_libre,
)


def coste_tramo(a, b, zonas_riesgo, riesgo_base, consumo_por_unidad):
    d = distancia(a, b)
    extra = 0.0
    for zona in zonas_riesgo:
        prop = fraccion_en_zona(a, b, zona["polygon"])
        if prop > 0:
            extra += prop * zona["multiplier"]
    riesgo = d * (riesgo_base + extra)
    consumo = d * consumo_por_unidad
    return d, riesgo, consumo


def construir_aristas_visibilidad(
    coords_nodos, zonas_no_fly, zonas_riesgo, riesgo_base=0.1, consumo_rate=1.0
):
    # Lista de todos los puntos: nodos del problema + esquinas para rodear polígonos
    ids_nodos = sorted(coords_nodos.keys())
    puntos = [coords_nodos[nid] for nid in ids_nodos]
    id_a_idx = {nid: i for i, nid in enumerate(ids_nodos)}

    for poly in zonas_no_fly:
        puntos.extend(puntos_rodeo_poligono(poly, zonas_no_fly))

    total = len(puntos)
    grafo_vis = [[] for _ in range(total)]

    for i in range(total):
        for j in range(i + 1, total):
            if segmento_libre(puntos[i], puntos[j], zonas_no_fly):
                d = distancia(puntos[i], puntos[j])
                grafo_vis[i].append((j, d))
                grafo_vis[j].append((i, d))

    # Dijkstra desde cada nodo del mapa para tener siempre el camino factible más corto
    aristas = {nid: {} for nid in ids_nodos}

    for u in ids_nodos:
        origen = id_a_idx[u]
        dist = [math.inf] * total
        padre = [-1] * total
        dist[origen] = 0.0
        cola = [(0.0, origen)]

        while cola:
            d_act, act = heapq.heappop(cola)
            if d_act > dist[act]:
                continue
            for vec, peso in grafo_vis[act]:
                nd = d_act + peso
                if nd < dist[vec]:
                    dist[vec] = nd
                    padre[vec] = act
                    heapq.heappush(cola, (nd, vec))

        for v in ids_nodos:
            if u == v:
                continue
            destino = id_a_idx[v]
            if math.isinf(dist[destino]):
                continue

            camino = []
            cur = destino
            while cur != -1:
                camino.append(puntos[cur])
                cur = padre[cur]
            camino.reverse()

            d_tot = 0.0
            r_tot = 0.0
            c_tot = 0.0
            for k in range(len(camino) - 1):
                sd, sr, sc = coste_tramo(
                    camino[k], camino[k + 1], zonas_riesgo, riesgo_base, consumo_rate
                )
                d_tot += sd
                r_tot += sr
                c_tot += sc

            aristas[u][v] = {
                "distance": d_tot,
                "risk": r_tot,
                "consumption": c_tot,
                "waypoints": camino,
                "direct": len(camino) == 2,
            }

    return aristas
