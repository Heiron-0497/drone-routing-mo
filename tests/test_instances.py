from pathlib import Path

from common.geometry import punto_en_poligono
from common.graph import cargar_instancia


def test_cuatro_instancias_validas():
    for n in [10, 15, 20, 25]:
        ruta = Path("instances") / f"n{n}.json"
        assert ruta.exists(), f"Falta {ruta}"

        inst = cargar_instancia(ruta)
        assert len(inst["deliveries"]) == n
        assert len(inst["no_fly_polygons"]) >= 3
        assert len(inst["chargers"]) >= 1

        # Ningún nodo dentro de una zona no-fly
        for nodo in inst["nodes"].values():
            p = (nodo["x"], nodo["y"])
            for poly in inst["no_fly_polygons"]:
                assert punto_en_poligono(p, poly) is False

        # Todos los destinos deben ser alcanzables ida y vuelta desde algún punto seguro
        for d in inst["deliveries"]:
            assert inst["min_safe_consumption"][d] * 2.0 < inst["battery_capacity"]
