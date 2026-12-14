import json
import random
from pathlib import Path

from common.geometry import distancia, punto_en_poligono, segmento_cruza_poligono
from common.graph import cargar_instancia


NO_FLY_BASE = [
    [(20.0, 62.0), (35.0, 62.0), (38.0, 76.0), (22.0, 78.0)],
    [(64.0, 58.0), (80.0, 60.0), (78.0, 76.0), (62.0, 74.0)],
    [(24.0, 22.0), (40.0, 20.0), (38.0, 36.0), (22.0, 34.0)],
    [(62.0, 24.0), (78.0, 22.0), (80.0, 38.0), (64.0, 36.0)],
]

RISK_ZONES_BASE = [
    {
        "name": "hospital_norte",
        "polygon": [(42.0, 60.0), (58.0, 60.0), (58.0, 82.0), (42.0, 82.0)],
        "multiplier": 1.8,
    },
    {
        "name": "colegio_oeste",
        "polygon": [(14.0, 42.0), (36.0, 42.0), (36.0, 56.0), (14.0, 56.0)],
        "multiplier": 1.5,
    },
    {
        "name": "centro_sur",
        "polygon": [(44.0, 16.0), (60.0, 16.0), (60.0, 38.0), (44.0, 38.0)],
        "multiplier": 2.0,
    },
]

CHARGERS_BASE = [
    (15.0, 84.0),
    (85.0, 84.0),
    (15.0, 14.0),
    (85.0, 14.0),
]


def punto_valido(p, existentes, no_fly, margen_poly=2.0, sep_min=5.0):
    # No puede caer dentro ni demasiado pegado a una zona no-fly
    for poly in no_fly:
        if punto_en_poligono(p, poly):
            return False
        for dx, dy in [
            (margen_poly, 0),
            (-margen_poly, 0),
            (0, margen_poly),
            (0, -margen_poly),
        ]:
            if segmento_cruza_poligono(p, (p[0] + dx, p[1] + dy), poly):
                return False

    # Separación mínima respecto a otros nodos
    for otro in existentes:
        if distancia(p, otro) < sep_min:
            return False
    return True


def generar_instancia(num_destinos, seed):
    rng = random.Random(seed)
    nodos = [{"id": 0, "x": 50.0, "y": 50.0, "kind": "hub"}]
    existentes = [(50.0, 50.0)]

    # Añadir estaciones de recarga
    nid = 1
    for cx, cy in CHARGERS_BASE:
        nodos.append({"id": nid, "x": cx, "y": cy, "kind": "charger"})
        existentes.append((cx, cy))
        nid += 1

    # Generar N destinos aleatorios fuera de las zonas no-fly
    destinos_creados = 0
    intentos = 0
    while destinos_creados < num_destinos:
        intentos += 1
        if intentos > 10000:
            raise RuntimeError("No se pudieron colocar los destinos con las restricciones.")
        x = round(rng.uniform(6.0, 94.0), 2)
        y = round(rng.uniform(6.0, 94.0), 2)
        if punto_valido((x, y), existentes, NO_FLY_BASE):
            nodos.append({"id": nid, "x": x, "y": y, "kind": "delivery"})
            existentes.append((x, y))
            nid += 1
            destinos_creados += 1

    return {
        "name": f"city_n{num_destinos}",
        "seed": seed,
        "map_size": [100.0, 100.0],
        "battery_capacity": 140.0,
        "base_risk_rate": 0.1,
        "consumption_rate": 1.0,
        "nodes": nodos,
        "no_fly_polygons": NO_FLY_BASE,
        "risk_zones": RISK_ZONES_BASE,
    }


def main():
    carpeta = Path(__file__).resolve().parent
    for n in [10, 15, 20, 25]:
        seed = 1000 + n
        datos = generar_instancia(n, seed)
        salida = carpeta / f"n{n}.json"
        salida.write_text(json.dumps(datos, indent=2), encoding="utf-8")

        # Validación rápida al vuelo
        inst = cargar_instancia(salida)
        max_seguro = max(inst["min_safe_consumption"][d] for d in inst["deliveries"])
        directas = sum(
            1
            for u in inst["edges"]
            for e in inst["edges"][u].values()
            if e["direct"]
        )
        totales = sum(len(inst["edges"][u]) for u in inst["edges"])
        desvios = totales - directas
        print(
            f"[OK] {salida.name}: N={n}, chargers={len(inst['chargers'])}, "
            f"no_fly={len(inst['no_fly_polygons'])}, max_a_recarga={max_seguro:.1f}/{inst['battery_capacity']}, "
            f"aristas_desviadas={desvios}/{totales}"
        )


if __name__ == "__main__":
    main()
