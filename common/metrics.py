import math


def limites_globales(frentes_por_algoritmo):
    todos = []
    for frente in frentes_por_algoritmo.values():
        for s in frente:
            todos.append(s["objectives"])

    if not todos:
        return (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)

    mins = tuple(min(o[i] for o in todos) for i in range(3))
    maxs = tuple(max(o[i] for o in todos) for i in range(3))
    return mins, maxs


def normalizar_frente(frente, mins, maxs):
    puntos = []
    for s in frente:
        p = []
        for i in range(3):
            rango = maxs[i] - mins[i]
            if rango <= 1e-12:
                p.append(0.0)
            else:
                p.append((s["objectives"][i] - mins[i]) / rango)
        puntos.append(tuple(p))
    return puntos


def hipervolumen_2d(puntos, ref):
    rx, ry = ref
    validos = sorted([(x, y) for x, y in puntos if x < rx and y < ry])
    if not validos:
        return 0.0

    # Nos quedamos solo con los puntos no dominados en 2D
    no_dom = []
    mejor_y = ry
    for x, y in validos:
        if y < mejor_y:
            no_dom.append((x, y))
            mejor_y = y

    area = 0.0
    for i, (x, y) in enumerate(no_dom):
        x_sig = no_dom[i + 1][0] if i + 1 < len(no_dom) else rx
        area += (x_sig - x) * (ry - y)
    return area


def hipervolumen_3d(puntos, ref=(1.1, 1.1, 1.1)):
    # Como el tercer objetivo (recargas) es discreto, integramos por capas en Z
    rx, ry, rz = ref
    validos = [(x, y, z) for x, y, z in puntos if x < rx and y < ry and z < rz]
    if not validos:
        return 0.0

    niveles_z = sorted({p[2] for p in validos})
    volumen = 0.0

    for i, z in enumerate(niveles_z):
        z_sig = niveles_z[i + 1] if i + 1 < len(niveles_z) else rz
        activos_2d = [(x, y) for x, y, pz in validos if pz <= z]
        volumen += (z_sig - z) * hipervolumen_2d(activos_2d, (rx, ry))

    return volumen


def diversidad_frente(puntos):
    # Distancia euclídea media entre todos los pares de soluciones del frente
    n = len(puntos)
    if n < 2:
        return 0.0

    suma = 0.0
    pares = 0
    for i in range(n):
        for j in range(i + 1, n):
            suma += math.dist(puntos[i], puntos[j])
            pares += 1
    return suma / pares
