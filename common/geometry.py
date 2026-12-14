import math

EPS = 1e-9


def distancia(a, b):
    return math.hypot(b[0] - a[0], b[1] - a[1])


def producto_vectorial(o, a, b):
    # >0 giro antihorario, <0 giro horario, 0 colineales
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def punto_en_segmento(p, a, b):
    if abs(producto_vectorial(a, b, p)) > EPS:
        return False
    return (
        min(a[0], b[0]) - EPS <= p[0] <= max(a[0], b[0]) + EPS
        and min(a[1], b[1]) - EPS <= p[1] <= max(a[1], b[1]) + EPS
    )


def segmentos_intersectan(a, b, c, d):
    o1 = producto_vectorial(a, b, c)
    o2 = producto_vectorial(a, b, d)
    o3 = producto_vectorial(c, d, a)
    o4 = producto_vectorial(c, d, b)

    # Cruce normal
    if ((o1 > EPS and o2 < -EPS) or (o1 < -EPS and o2 > EPS)) and (
        (o3 > EPS and o4 < -EPS) or (o3 < -EPS and o4 > EPS)
    ):
        return True

    # Casos límite: colineales o extremo sobre el otro segmento
    if abs(o1) <= EPS and punto_en_segmento(c, a, b):
        return True
    if abs(o2) <= EPS and punto_en_segmento(d, a, b):
        return True
    if abs(o3) <= EPS and punto_en_segmento(a, c, d):
        return True
    if abs(o4) <= EPS and punto_en_segmento(b, c, d):
        return True

    return False


def punto_en_poligono(p, poligono):
    # Método de intersección con rayo horizontal hacia la derecha
    n = len(poligono)
    px, py = p
    dentro = False

    for i in range(n):
        a = poligono[i]
        b = poligono[(i + 1) % n]

        if punto_en_segmento(p, a, b):
            return True

        ax, ay = a
        bx, by = b
        if (ay > py) != (by > py):
            x_corte = ax + (py - ay) * (bx - ax) / (by - ay)
            if x_corte > px:
                dentro = not dentro

    return dentro


def segmento_cruza_poligono(a, b, poligono):
    if punto_en_poligono(a, poligono) or punto_en_poligono(b, poligono):
        return True

    n = len(poligono)
    for i in range(n):
        if segmentos_intersectan(a, b, poligono[i], poligono[(i + 1) % n]):
            return True

    # Comprobar punto medio por si el segmento atraviesa el interior
    medio = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
    return punto_en_poligono(medio, poligono)


def segmento_libre(a, b, zonas_no_fly):
    for poly in zonas_no_fly:
        if segmento_cruza_poligono(a, b, poly):
            return False
    return True


def puntos_rodeo_poligono(poligono, zonas_no_fly, margen=0.15):
    # Separa un poco cada vértice respecto al centro del polígono para rodearlo sin tocarlo
    cx = sum(p[0] for p in poligono) / len(poligono)
    cy = sum(p[1] for p in poligono) / len(poligono)
    puntos = []

    for vx, vy in poligono:
        dx = vx - cx
        dy = vy - cy
        norma = math.hypot(dx, dy)
        if norma > EPS:
            candidato = (vx + margen * dx / norma, vy + margen * dy / norma)
            if not any(punto_en_poligono(candidato, p) for p in zonas_no_fly):
                puntos.append(candidato)

    return puntos


def fraccion_en_zona(a, b, poligono, muestras=20):
    # Estima qué parte del segmento sobrevuela una zona de riesgo
    if distancia(a, b) <= EPS:
        return 1.0 if punto_en_poligono(a, poligono) else 0.0

    dentro = 0
    for i in range(muestras):
        t = (i + 0.5) / muestras
        px = a[0] + t * (b[0] - a[0])
        py = a[1] + t * (b[1] - a[1])
        if punto_en_poligono((px, py), poligono):
            dentro += 1
    return dentro / muestras
