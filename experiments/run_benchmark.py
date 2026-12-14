import csv
import statistics
import time
import tracemalloc
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MplPolygon

from common.graph import cargar_instancia
from common.metrics import (
    diversidad_frente,
    hipervolumen_3d,
    limites_globales,
    normalizar_frente,
)
from exact_bb.solver import resolver_branch_and_bound
from geo_heuristic.solver import resolver_geo_heuristica
from metaheuristic.solver import resolver_simulated_annealing

INSTANCIAS = [10, 15, 20, 25]
SEMILLAS = [101, 102, 103, 104, 105]
TIME_LIMIT_BB = 5.0
ALGORITMOS = ["geo_heuristic", "metaheuristic", "exact_bb"]
ETIQUETAS = {
    "geo_heuristic": "Heurística geométrica",
    "metaheuristic": "Simulated Annealing",
    "exact_bb": "Branch & Bound (exacto)",
}
COLORES = {
    "geo_heuristic": "#2a9d8f",
    "metaheuristic": "#e76f51",
    "exact_bb": "#264653",
}


def medir(fn):
    tracemalloc.start()
    t0 = time.perf_counter()
    res = fn()
    dt = time.perf_counter() - t0
    _, pico = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return res, dt, pico / 1024.0


def media_y_std(valores):
    m = statistics.mean(valores)
    s = statistics.stdev(valores) if len(valores) > 1 else 0.0
    return m, s


def graficar_tiempo(resumen, out_dir):
    plt.figure(figsize=(7.5, 4.5))
    for alg in ALGORITMOS:
        xs = [r["n"] for r in resumen if r["algorithm"] == alg]
        ys = [r["time_mean"] for r in resumen if r["algorithm"] == alg]
        errs = [r["time_std"] for r in resumen if r["algorithm"] == alg]
        plt.errorbar(
            xs, ys, yerr=errs, marker="o", capsize=4, linewidth=2,
            color=COLORES[alg], label=ETIQUETAS[alg]
        )

    plt.axhline(
        TIME_LIMIT_BB, color="gray", linestyle="--", linewidth=1,
        label=f"Límite de tiempo B&B ({TIME_LIMIT_BB:.0f} s)"
    )
    plt.yscale("log")
    plt.xticks(INSTANCIAS)
    plt.xlabel("Número de destinos (N)")
    plt.ylabel("Tiempo medio de ejecución (s, escala log)")
    plt.title("Tiempo de ejecución vs. tamaño de instancia (N)")
    plt.grid(True, which="both", linestyle=":", alpha=0.6)
    plt.legend()
    plt.tight_layout()
    plt.savefig(out_dir / "tiempo_vs_n.png", dpi=200)
    plt.close()


def graficar_barras(resumen, metrica_mean, metrica_std, ylabel, titulo, archivo):
    plt.figure(figsize=(7.5, 4.5))
    ancho = 0.25
    posiciones = list(range(len(INSTANCIAS)))

    for idx, alg in enumerate(ALGORITMOS):
        vals = [r[metrica_mean] for r in resumen if r["algorithm"] == alg]
        errs = [r[metrica_std] for r in resumen if r["algorithm"] == alg]
        xs = [p + (idx - 1) * ancho for p in posiciones]
        plt.bar(
            xs, vals, width=ancho, yerr=errs, capsize=3,
            color=COLORES[alg], label=ETIQUETAS[alg]
        )

    plt.xticks(posiciones, [f"N={n}" for n in INSTANCIAS])
    plt.ylabel(ylabel)
    plt.title(titulo)
    plt.grid(True, axis="y", linestyle=":", alpha=0.6)
    plt.legend()
    plt.tight_layout()
    plt.savefig(archivo, dpi=200)
    plt.close()


def graficar_pareto_ejemplo(frentes, out_dir, nombre_inst):
    plt.figure(figsize=(7.5, 4.8))
    marcadores = {
        "geo_heuristic": "s",
        "metaheuristic": "o",
        "exact_bb": "^",
    }
    for alg in ALGORITMOS:
        sols = frentes[alg]
        if not sols:
            continue
        xs = [s["objectives"][0] for s in sols]
        ys = [s["objectives"][1] for s in sols]
        plt.scatter(
            xs, ys, s=65, marker=marcadores[alg],
            color=COLORES[alg], label=ETIQUETAS[alg], alpha=0.9
        )
        for s in sols:
            plt.annotate(
                f"r={s['objectives'][2]}",
                (s["objectives"][0], s["objectives"][1]),
                textcoords="offset points", xytext=(4, 4), fontsize=7.5
            )

    plt.xlabel("Distancia total (f1)")
    plt.ylabel("Riesgo acumulado (f2)")
    plt.title(f"Aproximación a la frontera de Pareto en {nombre_inst} (etiqueta: r = recargas)")
    plt.grid(True, linestyle=":", alpha=0.6)
    plt.legend()
    plt.tight_layout()
    plt.savefig(out_dir / f"pareto_{nombre_inst}.png", dpi=200)
    plt.close()


def graficar_mapa_ejemplo(instancia, ruta, out_dir, nombre_inst):
    fig, ax = plt.subplots(figsize=(6.5, 6.5))

    for poly in instancia["no_fly_polygons"]:
        ax.add_patch(
            MplPolygon(poly, closed=True, facecolor="#d62828", alpha=0.35, edgecolor="#9d0208", linewidth=1.5)
        )
    for zona in instancia["risk_zones"]:
        ax.add_patch(
            MplPolygon(zona["polygon"], closed=True, facecolor="#f4a261", alpha=0.25, edgecolor="#e76f51", linestyle="--")
        )

    # Dibujar trayectoria usando los waypoints del grafo de visibilidad
    for i in range(len(ruta) - 1):
        pts = instancia["edges"][ruta[i]][ruta[i + 1]]["waypoints"]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        ax.plot(xs, ys, color="#1d3557", linewidth=1.8, alpha=0.85)

    # Pintar nodos por tipo
    hub = instancia["nodes"][instancia["hub_id"]]
    ax.scatter([hub["x"]], [hub["y"]], c="black", marker="*", s=180, zorder=5, label="Hub")

    cx = [instancia["nodes"][c]["x"] for c in instancia["chargers"]]
    cy = [instancia["nodes"][c]["y"] for c in instancia["chargers"]]
    ax.scatter(cx, cy, c="#2a9d8f", marker="s", s=70, zorder=5, label="Estación recarga")

    dx = [instancia["nodes"][d]["x"] for d in instancia["deliveries"]]
    dy = [instancia["nodes"][d]["y"] for d in instancia["deliveries"]]
    ax.scatter(dx, dy, c="#457b9d", marker="o", s=50, zorder=5, label="Destino")

    # Leyenda manual para polígonos
    ax.plot([], [], color="#d62828", linewidth=6, alpha=0.4, label="Zona no-fly")
    ax.plot([], [], color="#f4a261", linewidth=6, alpha=0.35, label="Zona riesgo sensible")

    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.set_xlabel("X")
    ax.set_ylabel("Y")
    ax.set_title(f"Ejemplo de ruta factible en {nombre_inst} (Simulated Annealing)")
    ax.grid(True, linestyle=":", alpha=0.5)
    ax.legend(loc="upper right", fontsize=8)
    plt.tight_layout()
    plt.savefig(out_dir / f"mapa_{nombre_inst}.png", dpi=200)
    plt.close()


def main():
    out_dir = Path("experiments") / "results"
    out_dir.mkdir(parents=True, exist_ok=True)

    filas_brutas = []
    resumen = []

    for n in INSTANCIAS:
        inst = cargar_instancia(f"instances/n{n}.json")
        print(f"\n=== Ejecutando N={n} (5 réplicas por algoritmo) ===")

        ejecuciones = {alg: [] for alg in ALGORITMOS}

        for rep, seed in enumerate(SEMILLAS, start=1):
            fg, tg, mg = medir(lambda: resolver_geo_heuristica(inst))
            ejecuciones["geo_heuristic"].append(
                {"rep": rep, "seed": seed, "front": fg, "time": tg, "mem": mg, "status": "ok"}
            )

            fs, ts, ms = medir(lambda: resolver_simulated_annealing(inst, seed=seed))
            ejecuciones["metaheuristic"].append(
                {"rep": rep, "seed": seed, "front": fs, "time": ts, "mem": ms, "status": "ok"}
            )

            (fb, info_bb), tb, mb = medir(
                lambda: resolver_branch_and_bound(
                    inst, time_limit=TIME_LIMIT_BB, devolver_info=True
                )
            )
            ejecuciones["exact_bb"].append(
                {
                    "rep": rep,
                    "seed": seed,
                    "front": fb,
                    "time": tb,
                    "mem": mb,
                    "status": info_bb["status"],
                }
            )
            print(
                f"  Réplica {rep}/5 -> geo={tg:.3f}s | sa={ts:.3f}s | bb={tb:.3f}s ({info_bb['status']})"
            )

        # Límites globales sobre todas las réplicas y técnicas de esta instancia N
        todos_frentes = {}
        for alg in ALGORITMOS:
            for item in ejecuciones[alg]:
                todos_frentes[f"{alg}_{item['rep']}"] = item["front"]
        mins, maxs = limites_globales(todos_frentes)

        for alg in ALGORITMOS:
            tiempos, memorias, hvs, divs, tam_frentes = [], [], [], [], []
            estados = []

            for item in ejecuciones[alg]:
                pts_norm = normalizar_frente(item["front"], mins, maxs)
                hv = hipervolumen_3d(pts_norm)
                div = diversidad_frente(pts_norm)

                tiempos.append(item["time"])
                memorias.append(item["mem"])
                hvs.append(hv)
                divs.append(div)
                tam_frentes.append(len(item["front"]))
                estados.append(item["status"])

                filas_brutas.append(
                    {
                        "n": n,
                        "algorithm": alg,
                        "replica": item["rep"],
                        "seed": item["seed"],
                        "time_s": round(item["time"], 6),
                        "peak_mem_kb": round(item["mem"], 2),
                        "front_size": len(item["front"]),
                        "hypervolume": round(hv, 6),
                        "diversity": round(div, 6),
                        "status": item["status"],
                    }
                )

            t_m, t_s = media_y_std(tiempos)
            m_m, m_s = media_y_std(memorias)
            hv_m, hv_s = media_y_std(hvs)
            d_m, d_s = media_y_std(divs)
            f_m, _ = media_y_std(tam_frentes)

            resumen.append(
                {
                    "n": n,
                    "algorithm": alg,
                    "time_mean": t_m,
                    "time_std": t_s,
                    "mem_mean": m_m,
                    "mem_std": m_s,
                    "hv_mean": hv_m,
                    "hv_std": hv_s,
                    "div_mean": d_m,
                    "div_std": d_s,
                    "front_mean": f_m,
                    "status": estados[0],
                }
            )

        # Guardar figuras ilustrativas para N=15 (réplica 1)
        if n == 15:
            frentes_rep1 = {alg: ejecuciones[alg][0]["front"] for alg in ALGORITMOS}
            graficar_pareto_ejemplo(frentes_rep1, out_dir, "n15")
            mejor_sa = min(frentes_rep1["metaheuristic"], key=lambda s: s["objectives"][0])
            graficar_mapa_ejemplo(inst, mejor_sa["route"], out_dir, "n15")

    # Exportar CSV detallado y CSV resumen
    with (out_dir / "raw_results.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(filas_brutas[0].keys()))
        writer.writeheader()
        writer.writerows(filas_brutas)

    with (out_dir / "summary.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(resumen[0].keys()))
        writer.writeheader()
        writer.writerows(resumen)

    # Generar las 3 gráficas obligatorias
    graficar_tiempo(resumen, out_dir)
    graficar_barras(
        resumen, "hv_mean", "hv_std",
        "Hipervolumen dominado (normalizado)",
        "Hipervolumen dominado por técnica y tamaño N",
        out_dir / "hipervolumen.png",
    )
    graficar_barras(
        resumen, "div_mean", "div_std",
        "Distancia media entre soluciones (normalizada)",
        "Diversidad de la frontera de Pareto por técnica",
        out_dir / "diversidad.png",
    )

    print("\n=== TABLA RESUMEN FINAL ===")
    print(
        f"{'N':>3} {'Algoritmo':<15} {'Tiempo(s)':>16} {'Mem(KB)':>12} "
        f"{'HV':>15} {'Div':>15} {'Frente':>7} {'Estado':>8}"
    )
    print("-" * 98)
    for r in resumen:
        print(
            f"{r['n']:>3d} {r['algorithm']:<15} "
            f"{r['time_mean']:>7.3f}±{r['time_std']:<7.3f} "
            f"{r['mem_mean']:>12.1f} "
            f"{r['hv_mean']:>7.4f}±{r['hv_std']:<6.4f} "
            f"{r['div_mean']:>7.4f}±{r['div_std']:<6.4f} "
            f"{r['front_mean']:>7.1f} {r['status']:>8}"
        )
    print(f"\nCSVs y gráficas guardados en {out_dir}")


if __name__ == "__main__":
    main()
