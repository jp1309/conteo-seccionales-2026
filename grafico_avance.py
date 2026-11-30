"""Gráfico de avance del conteo - Seccionales Ecuador 2026.

Lee avance.csv (dignidad,territorio,pct_actas,candidato,pct_validos)
y genera un PNG por cada dignidad+territorio en ./graficos/.
Uso: python grafico_avance.py
"""
import csv
import os
import re
import unicodedata
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
import matplotlib.transforms

AQUI = os.path.dirname(os.path.abspath(__file__))
DATOS = os.path.join(AQUI, "avance.csv")
SALIDA = os.path.join(AQUI, "graficos")

# Colores de partido (es.wikipedia, Plantilla:Color político); algunos oscurecidos
# para que el texto se lea sobre fondo blanco.
# Se usa el primer partido de la sigla (p. ej. "UP/PSE/TODOS" -> UP).
COLOR_PARTIDO = {
    "ADN": "#6E328A",     # morado
    "PSC": "#D4A900",     # amarillo (#FFD700 oscurecido)
    "UP": "#E8505B",      # Unidad Popular, rojo claro (#FF0000 suavizado)
    "PSE": "#9B0000",     # rojo socialista oscuro
    "MUPP": "#E0189F",    # Pachakutik (#FE2EC8 oscurecido)
    "PSP": "#006400",     # verde oscuro
    "AVANZA": "#2B3FD6",  # azul
    "CREO": "#1B5DA6",    # azul CREO
    "CD": "#FF4500",      # Centro Democrático, naranja
}
# Para movimientos sin color de referencia: tonos que no chocan con los anteriores
PALETA = ["#2a9d8f", "#8c6d3f", "#7f7f7f", "#9aa31a", "#5b7083",
          "#c26a3a", "#4f8a5b", "#a0522d", "#6b8e9e", "#b0a090"]


def slug(txt):
    txt = unicodedata.normalize("NFKD", txt).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", txt.lower()).strip("_")


def leer():
    series = defaultdict(lambda: defaultdict(list))  # (dig, terr) -> cand -> [(x, y)]
    with open(DATOS, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            clave = (r["dignidad"].strip(), r["territorio"].strip())
            series[clave][r["candidato"].strip()].append(
                (float(r["pct_actas"]), float(r["pct_validos"])))
    return series


def leer_siglas():
    ruta = os.path.join(AQUI, "partidos.csv")
    if not os.path.exists(ruta):
        return {}
    with open(ruta, encoding="utf-8") as f:
        return {(r["dignidad"], r["territorio"], r["candidato"]): r["sigla"]
                for r in csv.DictReader(f)}


SIGLAS = {}

# Nombre corto para mostrar (sin segundo apellido). Solo afecta las etiquetas.
CORTOS = {
    "Paolo José Carpio Arévalo": "Paolo José Carpio",
    "Galo Almeida Garzón": "Galo Almeida",
    "Diana Mera Quito": "Diana Mera",
    "Marcelo Cabrera Palacios": "Marcelo Cabrera",
    "Andrés Roche Pesantes": "Andrés Roche",
    "Mónica Luzárraga Salazar": "Mónica Luzárraga",
    "Fiorella Icaza Saman": "Fiorella Icaza",
    "Sofía Espín Reyes": "Sofía Espín",
    "César Pérez Roca": "César Pérez",
    "Juan Carlos González Alcívar": "Juan Carlos González",
    "Tito Vélez Palma": "Tito Vélez",
    "Francisco Bravo Macías": "Francisco Bravo",
    "Jaime Estrada Bonilla": "Jaime Estrada",
    "Fernando Pico Arteaga": "Fernando Pico",
    "Jorge Cevallos Macías": "Jorge Cevallos",
    "Lenin Manotoa Santana": "Lenin Manotoa",
}


def graficar(dignidad, territorio, cands):
    for c in cands:
        cands[c].sort()
    # ordenar candidatos por su último valor
    orden = sorted(cands, key=lambda c: cands[c][-1][1], reverse=True)

    fig, ax = plt.subplots(figsize=(12, 6), dpi=150)
    xmax_dato = max(p[0] for c in cands for p in cands[c])
    ymax_dato = max(p[1] for c in cands for p in cands[c])

    etiquetas = []
    # color fijo por candidato: según su posición en el primer corte
    xmin = min(p[0] for c in cands for p in cands[c])
    primer = sorted(cands, key=lambda c: next((y for x, y in cands[c] if x == xmin), -1),
                    reverse=True)
    color, libres, usados = {}, iter(PALETA * 2), set()
    for c in primer:
        s = SIGLAS.get((dignidad, territorio, c)) or ""
        col = COLOR_PARTIDO.get(s.split("/")[0])
        if not col or col in usados:  # sin color propio, o ya lo usa otro en esta contienda
            col = next(libres)
        color[c] = col
        usados.add(col)
    for c in orden:
        xs, ys = zip(*cands[c])
        col = color[c]
        ax.plot(xs, ys, color=col, lw=2.4, marker="o", ms=4.5, zorder=3)
        s = SIGLAS.get((dignidad, territorio, c))
        corto = CORTOS.get(c, c)
        nombre = f"{corto} ({s})" if s else corto
        etiquetas.append([ys[-1], f"{nombre}  {ys[-1]:.2f}%".replace(".", ","), col, xs[-1], ys[-1]])

    # separar etiquetas que se solapan
    ytop = min(100, ymax_dato * 1.15 + 2)
    sep = ytop * 0.037
    etiquetas.sort(key=lambda e: e[0], reverse=True)
    for k in range(1, len(etiquetas)):
        if etiquetas[k - 1][0] - etiquetas[k][0] < sep:
            etiquetas[k][0] = etiquetas[k - 1][0] - sep
    # si se salen por abajo, empujar hacia arriba desde el piso
    piso = sep * 0.4
    if etiquetas and etiquetas[-1][0] < piso:
        etiquetas[-1][0] = piso
        for k in range(len(etiquetas) - 2, -1, -1):
            if etiquetas[k][0] - etiquetas[k + 1][0] < sep:
                etiquetas[k][0] = etiquetas[k + 1][0] + sep
    trans = matplotlib.transforms.blended_transform_factory(ax.transAxes, ax.transData)
    for y, txt, col, x, yreal in etiquetas:
        ax.text(1.015, y, txt, transform=trans, va="center", fontsize=10,
                fontweight="bold", color=col, clip_on=False)

    # eje X se ajusta al avance: siguiente tope "redondo" por encima del dato
    topes = [0.25, 0.5, 1, 2, 5, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
    xtope = next(t for t in topes if t >= xmax_dato * 1.1 or t == 100)
    ax.set_xlim(0, xtope)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(
        lambda v, _: f"{v:g}".replace(".", ",")))
    ax.set_ylim(0, ytop)
    ax.set_xlabel("% de actas contabilizadas", fontsize=10, color="#444")
    ax.set_ylabel("% de votos válidos", fontsize=10, color="#444")
    ax.grid(axis="y", color="#e5e5e5", lw=0.8)
    ax.axvline(xmax_dato, color="#bbbbbb", lw=0.8, ls="--", zorder=1)
    ax.text(xmax_dato, ax.get_ylim()[1], f" {xmax_dato:.2f}% actas ".replace(".", ","),
            fontsize=8.5, color="#777", va="top", ha="right" if xmax_dato > 0.6 * xtope else "left")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#999")
    ax.tick_params(colors="#555", labelsize=9)
    plt.subplots_adjust(left=0.07, right=0.67, top=0.86, bottom=0.16)

    fig.text(0.06, 0.95, f"{dignidad} de {territorio}: avance del conteo",
             fontsize=15, fontweight="bold", color="#222")
    fig.text(0.06, 0.905, "Porcentaje de votos válidos por candidato según avance de actas",
             fontsize=10.5, color="#555")
    nota = ("Fuente: CNE Ecuador, resultados preliminares (portal CNE y Primicias). Elecciones seccionales 2026.")
    if dignidad == "Alcaldía":
        nota += ("\nDesde las 20:10, % de actas del cantón estimado con los votos emitidos, "
                 "calibrado con el % oficial del CNE (30-nov 11:10).")
    fig.text(0.06, 0.008, nota,
             fontsize=8, color="#888")

    os.makedirs(SALIDA, exist_ok=True)
    ruta = os.path.join(SALIDA, f"{slug(dignidad)}_{slug(territorio)}.png")
    # guardar en un temporal y reemplazar: evita fallos si OneDrive o un visor
    # tiene el PNG abierto en ese momento
    tmp = ruta + ".tmp.png"
    fig.savefig(tmp, facecolor="white")
    plt.close(fig)
    import time
    for intento in range(5):
        try:
            os.replace(tmp, ruta)
            return ruta
        except OSError:
            time.sleep(2)
    return f"NO SE PUDO REEMPLAZAR (archivo bloqueado): {ruta}"


if __name__ == "__main__":
    SIGLAS.update(leer_siglas())
    for (dig, terr), cands in leer().items():
        try:
            print(graficar(dig, terr, cands))
        except Exception as e:  # un gráfico con problema no frena a los demás
            print(f"ERROR {dig} {terr}: {e}")
