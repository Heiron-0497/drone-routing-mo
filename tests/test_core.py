import pytest

from common.geometry import (
    punto_en_poligono,
    segmento_cruza_poligono,
    segmento_libre,
    segmentos_intersectan,
)
from common.metrics import diversidad_frente, hipervolumen_2d, hipervolumen_3d
from common.pareto import domina, filtrar_pareto
from common.visibility import construir_aristas_visibilidad


def test_interseccion_segmentos():
    assert segmentos_intersectan((0, 0), (4, 4), (0, 4), (4, 0)) is True
    assert segmentos_intersectan((0, 0), (1, 1), (2, 0), (3, 1)) is False
    assert segmentos_intersectan((0, 0), (4, 0), (0, 1), (4, 1)) is False
    # Casos límite colineales y extremo tocando
    assert segmentos_intersectan((0, 0), (4, 0), (2, 0), (2, 3)) is True
    assert segmentos_intersectan((0, 0), (4, 0), (2, 0), (6, 0)) is True
    assert segmentos_intersectan((0, 0), (2, 0), (3, 0), (5, 0)) is False


def test_punto_en_poligono():
    cuadrado = [(0, 0), (4, 0), (4, 4), (0, 4)]
    assert punto_en_poligono((2, 2), cuadrado) is True
    assert punto_en_poligono((0, 2), cuadrado) is True
    assert punto_en_poligono((5, 2), cuadrado) is False

    # Polígono cóncavo en forma de L
    forma_l = [(0, 0), (4, 0), (4, 1), (1, 1), (1, 4), (0, 4)]
    assert punto_en_poligono((0.5, 3), forma_l) is True
    assert punto_en_poligono((3, 3), forma_l) is False


def test_rodeo_no_fly_visibilidad():
    obstaculo = [(4.0, 2.0), (6.0, 2.0), (6.0, 8.0), (4.0, 8.0)]
    assert segmento_cruza_poligono((0, 5), (10, 5), obstaculo) is True

    aristas = construir_aristas_visibilidad(
        {0: (0.0, 5.0), 1: (10.0, 5.0)}, [obstaculo], []
    )
    e = aristas[0][1]
    assert e["direct"] is False
    assert e["distance"] > 10.0
    for i in range(len(e["waypoints"]) - 1):
        assert segmento_libre(e["waypoints"][i], e["waypoints"][i + 1], [obstaculo])


def test_pareto_y_dominancia():
    assert domina((4, 4, 1), (4, 5, 1)) is True
    assert domina((4, 5, 1), (5, 2, 1)) is False
    assert domina((4, 4, 1), (4, 4, 1)) is False

    sols = [
        {"route": [0, 1, 0], "objectives": (4.0, 5.0, 1)},
        {"route": [0, 2, 0], "objectives": (5.0, 2.0, 1)},
        {"route": [0, 3, 0], "objectives": (3.0, 6.0, 1)},
        {"route": [0, 4, 0], "objectives": (4.0, 4.0, 1)},
        {"route": [0, 5, 0], "objectives": (2.0, 7.0, 1)},
    ]
    frente = filtrar_pareto(sols)
    assert len(frente) == 4


def test_metricas_hipervolumen_y_diversidad():
    assert hipervolumen_2d([(0.2, 0.8), (0.5, 0.3)], (1.0, 1.0)) == pytest.approx(0.41)
    assert hipervolumen_3d(
        [(0.2, 0.8, 0.0), (0.5, 0.3, 0.5)], (1.0, 1.0, 1.0)
    ) == pytest.approx(0.285)
    assert diversidad_frente([(0, 0, 0), (1, 0, 0)]) == pytest.approx(1.0)
    assert diversidad_frente([(0, 0, 0)]) == 0.0
