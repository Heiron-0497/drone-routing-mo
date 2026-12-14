def domina(a, b, eps=1e-9):
    # Minimización: a domina a b si es <= en todo y < en al menos uno
    mejor_en_alguno = False
    for x, y in zip(a, b):
        if x > y + eps:
            return False
        if x < y - eps:
            mejor_en_alguno = True
    return mejor_en_alguno


def domina_o_igual(a, b, eps=1e-9):
    return all(x <= y + eps for x, y in zip(a, b))


def _clave(obj):
    return (round(obj[0], 6), round(obj[1], 6), int(obj[2]))


def filtrar_pareto(soluciones):
    # Cada solución es un dict: {"route": [...], "objectives": (dist, risk, recharges)}
    unicas = {}
    for s in soluciones:
        k = _clave(s["objectives"])
        if k not in unicas:
            unicas[k] = s

    lista = list(unicas.values())
    frente = []
    for i, a in enumerate(lista):
        dominada = False
        for j, b in enumerate(lista):
            if i != j and domina(b["objectives"], a["objectives"]):
                dominada = True
                break
        if not dominada:
            frente.append(a)

    frente.sort(key=lambda s: (s["objectives"][2], s["objectives"][0], s["objectives"][1]))
    return frente


def insertar_en_frente(frente, nueva):
    k_nueva = _clave(nueva["objectives"])
    for s in frente:
        if _clave(s["objectives"]) == k_nueva:
            return False
        if domina(s["objectives"], nueva["objectives"]):
            return False

    frente[:] = [s for s in frente if not domina(nueva["objectives"], s["objectives"])]
    frente.append(nueva)
    return True
