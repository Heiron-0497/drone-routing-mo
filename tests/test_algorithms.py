from common.graph import cargar_instancia, validar_y_evaluar
from common.pareto import domina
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
