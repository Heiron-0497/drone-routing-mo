import json

from common.graph import cargar_instancia, validar_y_evaluar
from common.pareto import domina
from exact_bb.solver import resolver_branch_and_bound
from geo_heuristic.solver import resolver_geo_heuristica
from metaheuristic.solver import resolver_simulated_annealing


def _comprobar_frente(inst, frente):
    assert len(frente) >= 1
    for sol in frente:
        objs = validar_y_evaluar(inst, sol["route"], comprobar_geometria=True)
        assert objs[0] == sol["objectives"][0]
        assert objs[1] == sol["objectives"][1]
        assert objs[2] == sol["objectives"][2]

    for i, a in enumerate(frente):
        for j, b in enumerate(frente):
            if i != j:
                assert domina(a["objectives"], b["objectives"]) is False


def test_geo_heuristica_en_instancias():
    for n in [10, 15, 20, 25]:
        inst = cargar_instancia(f"instances/n{n}.json")
        frente = resolver_geo_heuristica(inst)
        _comprobar_frente(inst, frente)


def test_simulated_annealing_en_instancias():
    for n in [10, 15]:
        inst = cargar_instancia(f"instances/n{n}.json")
        frente = resolver_simulated_annealing(inst, seed=42)
        _comprobar_frente(inst, frente)


def test_simulated_annealing_reproducible():
    inst = cargar_instancia("instances/n10.json")
    f1 = resolver_simulated_annealing(inst, seed=123)
    f2 = resolver_simulated_annealing(inst, seed=123)
    assert [s["objectives"] for s in f1] == [s["objectives"] for s in f2]


def test_exact_bb_optimo_en_instancia_pequena(tmp_path):
    # Instancia pequeña (N=4) para verificar que exact_bb termina en estado optimal
    datos = {
        "name": "mini_n4",
        "battery_capacity": 120.0,
        "base_risk_rate": 0.1,
        "consumption_rate": 1.0,
        "nodes": [
            {"id": 0, "x": 50.0, "y": 50.0, "kind": "hub"},
            {"id": 1, "x": 20.0, "y": 20.0, "kind": "charger"},
            {"id": 2, "x": 30.0, "y": 60.0, "kind": "delivery"},
            {"id": 3, "x": 70.0, "y": 65.0, "kind": "delivery"},
            {"id": 4, "x": 70.0, "y": 30.0, "kind": "delivery"},
            {"id": 5, "x": 30.0, "y": 25.0, "kind": "delivery"},
        ],
        "no_fly_polygons": [
            [(45.0, 25.0), (55.0, 25.0), (55.0, 35.0), (45.0, 35.0)]
        ],
        "risk_zones": [
            {
                "name": "centro",
                "polygon": [(40.0, 55.0), (60.0, 55.0), (60.0, 70.0), (40.0, 70.0)],
                "multiplier": 2.0,
            }
        ],
    }
    ruta_json = tmp_path / "mini.json"
    ruta_json.write_text(json.dumps(datos), encoding="utf-8")

    inst = cargar_instancia(ruta_json)
    frente_bb, info = resolver_branch_and_bound(inst, time_limit=5.0, devolver_info=True)
    frente_geo = resolver_geo_heuristica(inst)

    assert info["status"] == "optimal"
    _comprobar_frente(inst, frente_bb)

    # Ninguna solución heurística puede dominar a una solución óptima de exact_bb
    for sg in frente_geo:
        for sb in frente_bb:
            assert domina(sg["objectives"], sb["objectives"]) is False


def test_exact_bb_con_timeout_en_n10():
    inst = cargar_instancia("instances/n10.json")
    frente, info = resolver_branch_and_bound(inst, time_limit=1.0, devolver_info=True)
    assert info["status"] in ("optimal", "timeout")
    _comprobar_frente(inst, frente)

