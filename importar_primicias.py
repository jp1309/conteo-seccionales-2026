"""Descarga el JSON de resultados que usa Primicias (fuente: CNE) y agrega
un corte nuevo a avance.csv para cada contienda que ya se sigue.

Uso: python importar_primicias.py      (luego corre grafico_avance.py solo)

Nota: para alcaldías, el % de actas que publica Primicias es el de la
dignidad de alcaldes de TODA la provincia, no solo del cantón.
"""
import csv
import difflib
import gzip
import io
import json
import os
import subprocess
import sys
import unicodedata
import urllib.request

URL = ("https://satelite-media-bucket.s3.us-east-1.amazonaws.com/Atlas/prod/"
       "elecciones/seccionales-2026/resultados_seccionales.json")
# La fuente no trae el % de actas por cantón (solo el provincial). Para las
# alcaldías se ESTIMA: votos emitidos / (electores del cantón x participación).
# Electores tomados del portal del CNE. Agregar aquí cada cantón nuevo.
ELECTORES = {
    "QUITO": 2068051,
    "GUAYAQUIL": 2023366,
    "CUENCA": 448610,
    "AMBATO": 297650,
    "MANTA": 218494,  # El Diario con datos del CNE (jul-2026)
}
# Siglas de 3 letras por organización (clave = nombre normalizado de la fuente).
# Las oficiales se respetan (ADN, PSC, PSP, PSE, PID...); el resto son abreviaturas propias.
SIGLAS = {
    "MOVIMIENTO ACCION DEMOCRATICA NACIONAL, ADN": "ADN",
    "PARTIDO SOCIAL CRISTIANO": "PSC",
    "PSC - MADERA DE GUERRERO": "PSC",
    "PARTIDO SOCIEDAD PATRIOTICA 21 DE ENERO": "PSP",
    "PARTIDO SOCIALISTA ECUATORIANO": "PSE",
    "MOVIMIENTO DE UNIDAD PLURINACIONAL PACHAKUTIK": "PAK",
    "PARTIDO AVANZA": "AVA",
    "MOVIMIENTO CREO, CREANDO OPORTUNIDADES": "CRE",
    'MOVIMIENTO PUEBLO IGUALDAD DEMOCRACIA "PID"': "PID",
    "MOVIMIENTO IMPARABLES": "IMP",
    "MOVIMIENTO FUTURO": "FUT",
    "MOVIMIENTO CENTRO DEMOCRATICO": "MCD",
    "MOVIMIENTO IGUALDAD": "IGU",
    "MOVIMIENTO NUEVA GENERACION": "MNG",
    "LA PROVINCIA EN MARCHA": "LPM",
    "UNIDOS POR EL AGUA": "UPA",
    "ALIANZA CIUDADANA": "ACI",
    "DESPIERTA, UNIDAD POR LA PATRIA": "DUP",
    "MANO FIRME": "MFI",
    "UNIDOS PARA PROGRESAR": "UPP",
    "MOVIMIENTO DECIDE, DECISION, CAPACIDAD I DEMOCRACIA": "DEC",
    "ABC": "ABC",
    "MOVIMIENTO CIVICO POR AMBATO Y TUNGURAHUA": "MCA",
    "UNIDAD PLURINACIONAL POR EL FUTURO": "UPF",
    "FUERZA DEMOCRATICA SOLIDARIA": "FDS",
    "MOVIMIENTO TIEMPO DE CAMBIO": "MTC",
    "EN EQUIDAD": "EQU",
    "CUENCANOS COMO VOS": "CCV",
    "POR EL RESCATE DE LA CIUDAD": "PRC",
    "POR EL COMUN": "PEC",
    "MOVIMIENTO CAMINANTES": "CAM",
    "MOVIMIENTO MEJOR CIUDAD": "MMC",
    "SOMOS MANABAS": "SMA",
    "POR LA RAZON": "PLR",
}
PARTIDOS = None  # se define abajo (ruta de partidos.csv)

# Siglas oficiales tal como las publica el CNE (resultados2027.cne.gob.ec, 30-nov).
# Tienen prioridad sobre SIGLAS. "SIN SIGLAS" se muestra como número de lista.
SIGLAS_CNE = {
    # Prefectura Pichincha / Alcaldía Quito
    "ALEXANDRO TONELLO": "UP/PSE/TODOS", "PABEL MUNOZ": "UP/PSE/TODOS",
    "GIOVANNA UBIDIA": "ADN", "HAROLD BURBANO": "ADN", "JORGE PINTO": "PSP",
    "BERNARDO JIJON": "PSP", "ALONSO MORENO": "PID", "CESAR DIAZ": "PID",
    "GEMA ORMAZA": "PSC", "LINDA ROMERO": "PSC", "CARLA CEVALLOS": "AVANZA",
    "JORGE YUNDA": "AVANZA", "GUILLERMO CHURUCHUMBI": "MUPP", "WILMER MORALES": "FUTURO",
    "PAUL DESAMBLANC": "FUTURO", "MISHELLE CALVACHE": "CREO", "CARLA LARREA": "CREO",
    "JUAN ZAPATA": "I", "WILSON MERINO": "I", "GALO ALMEIDA GARZON": "CD",
    # Prefectura Guayas / Alcaldía Guayaquil
    "ANDRES GUSCHMER": "ADN", "CYNTHIA VITERI": "ADN", "SOFIA ESPIN REYES": "PSE",
    "FIORELLA ICAZA SAMAN": "PSE", "JUAN CARLOS GONZALEZ ALCIVAR": "PSC",
    "ANDRES ROCHE PESANTES": "PSC/M.M.G", "CESAR PEREZ ROCA": "UP/MUPP",
    "MONICA LUZARRAGA SALAZAR": "UP/MUPP", "RENAN BORBUA": "PSP", "ANTONIO GARCIA": "PSP",
    "HECTOR CALI": "PID/ID/FUTURO", "PEDRO MEDINA": "PID/ID/FUTURO",
    "ANTONIO ORBE": "AVANZA", "HECTOR BALDEON": "AVANZA",
    "GERALDINE WEBER": "CREO", "SUSANA SANTISTEVAN": "CREO",
    # Prefectura Azuay / Alcaldía Cuenca
    "PAOLO JOSE CARPIO AREVALO": "ADN", "JUAN CARLOS VEGA": "ADN",
    "CONSUELO ORELLANA": "MR/PSE/CD", "JUAN CRISTOBAL LLORET": "MR/PSE/CD",
    "SEBASTIAN CEVALLOS": "UP/ID/FUTURO", "YAKU PEREZ": "UP/ID/FUTURO",
    "DAVID LOPEZ": "Lista 82", "PABLO WEBSTER": "Lista 100", "PEDRO PALACIOS": "Lista 100",
    "ANGEL VICENTE CARTUCHE": "MUPP", "DIANA MERA QUITO": "MUPP",
    "GUSTAVO SANCHEZ": "AVANZA", "LEONARDO MORALES": "AVANZA",
    "GABRIELA OCHOA": "PSC", "JUAN PABLO RIQUETTI": "PSP",
    "PAUL CARRASCO": "Lista 62/RENACE", "MARCELO CABRERA PALACIOS": "Lista 82/CREO",
    # Prefectura Tungurahua / Alcaldía Ambato
    "ALEJANDRO LARA": "ADN", "LISETTE NARANJO": "ADN", "JAIME ASTUDILLO": "MCAT",
    "LUIS AMOROSO": "MCAT", "AMABLE CHALUIS": "MUPP/FUTURO", "DIANA CAIZA": "MUPP",
    "TELMO PUNINA": "PID", "VALERIA SALAZAR": "PID", "DANILO ORTIZ": "CD/PSC/M.S.M.",
    "JAVIER ALTAMIRANO": "CD/PSC/M.S.M.", "FERNANDO GAVILANES": "CREO",
    "JUAN CARLOS LOPEZ": "CREO", "DAVID MARTINEZ": "Lista 61", "MARIO ROBAYO": "Lista 61",
    "LENIN MANOTOA SANTANA": "PSE", "CRISTIAN ZUNIGA": "AVANZA",
    # Prefectura Manabí / Alcaldía Manta
    "MARCOS ZAMBRANO": "ADN", "HERNAN SALCEDO": "ADN", "AGUSTIN CASANOVA": "CAMINANTES/PSC",
    "TITO VELEZ PALMA": "DECIDE", "FRANCISCO BRAVO MACIAS": "PSP/CREO", "SARA SABANDO": "MUPP",
    "CARLOS INDACOCHEA": "PID", "JAIME ESTRADA BONILLA": "MIPM/NR", "JOSUE SUAREZ": "C62",
    "BOSCO VERA": "UP/PSE", "MARCIANA VALDIVIESO": "Lista 107",
    "FERNANDO PICO ARTEAGA": "CD/AVANZA/MIM/SM", "JORGE CEVALLOS MACIAS": "FUTURO/PID",
}

# Contiendas a seguir aunque todavía no tengan filas en avance.csv
SEGUIR = [("Prefectura", "Manabí"), ("Alcaldía", "Manta")]
PARTICIPACION = 0.80  # supuesto general (CNE informó participación superior al 80 %)
# Calibrada por cantón para que la estimación coincida con el % oficial de actas
# publicado en resultados2027.cne.gob.ec (corte 30-nov 11:10).
PARTICIPACION_CANTON = {
    "QUITO": 0.80 * 97.55 / 99.51,
    "GUAYAQUIL": 0.80 * 93.30 / 97.96,
    "CUENCA": 0.80 * 96.65 / 99.63,
    "AMBATO": 0.80 * 99.63 / 99.66,
    "MANTA": 0.80 * 96.88 / 98.75,
}

AQUI = os.path.dirname(os.path.abspath(__file__))
DATOS = os.path.join(AQUI, "avance.csv")
PARTIDOS = os.path.join(AQUI, "partidos.csv")


def sigla(org):
    n = norm(org)
    if n in SIGLAS:
        return SIGLAS[n]
    # la fuente a veces trae caracteres dañados (Ó -> �): comparar aproximado
    cerca = difflib.get_close_matches(n, list(SIGLAS), n=1, cutoff=0.85)
    return SIGLAS[cerca[0]] if cerca else "".join(w[0] for w in n.split() if len(w) > 2)[:3]


def norm(t):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
    return " ".join(t.upper().split())


def descargar():
    # evita copias en caché: parámetro único + cabeceras no-cache
    import time
    req = urllib.request.Request(f"{URL}?_t={int(time.time())}",
                                 headers={"Cache-Control": "no-cache", "Pragma": "no-cache"})
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return json.loads(raw.decode("utf-8", "replace"))


def escribir_estado(corte):
    """estado.json para la página web: último corte y resumen por contienda."""
    import re
    sys.path.insert(0, AQUI)
    from grafico_avance import CORTOS
    filas = list(csv.DictReader(open(DATOS, encoding="utf-8")))
    sig = {(r["dignidad"], r["territorio"], r["candidato"]): r["sigla"]
           for r in csv.DictReader(open(PARTIDOS, encoding="utf-8"))} if os.path.exists(PARTIDOS) else {}
    ult = {}
    for r in filas:
        k = (r["dignidad"], r["territorio"])
        x = float(r["pct_actas"])
        if k not in ult or x > ult[k][0]:
            ult[k] = (x, [])
        if x == ult[k][0]:
            ult[k][1].append((float(r["pct_validos"]), r["candidato"]))
    contiendas = []
    for (dig, terr), (x, cands) in ult.items():
        cands.sort(reverse=True)
        archivo = re.sub(r"[^a-z0-9]+", "_", norm(f"{dig} {terr}").lower()).strip("_")
        contiendas.append({
            "dignidad": dig, "territorio": terr, "pct_actas": x,
            "estimado": dig == "Alcaldía",
            "imagen": f"graficos/{archivo}.png",
            "candidatos": [{"nombre": CORTOS.get(n, n), "sigla": sig.get((dig, terr, n), ""), "pct": p}
                           for p, n in cands],
        })
    contiendas.sort(key=lambda c: (c["dignidad"] != "Prefectura", c["territorio"]))
    with open(os.path.join(AQUI, "estado.json"), "w", encoding="utf-8") as f:
        json.dump({"corte": corte, "contiendas": contiendas}, f, ensure_ascii=False, indent=1)


def main():
    filas = list(csv.DictReader(open(DATOS, encoding="utf-8")))
    # contiendas seguidas, nombres ya usados y último % de actas
    nombres, ultimo = {}, {}
    for r in filas:
        k = (r["dignidad"], r["territorio"])
        nombres.setdefault(k, {})[norm(r["candidato"])] = r["candidato"]
        ultimo[k] = max(ultimo.get(k, -1), float(r["pct_actas"]))
    for k in SEGUIR:
        nombres.setdefault(k, {})
        ultimo.setdefault(k, -1)

    d = descargar()
    fuente = {}
    for p in d["prefecturas"]["provincias"]:
        fuente[("Prefectura", norm(p["provincia"]))] = p
    for p in d["alcaldias"]["provincias"]:
        for c in p["cantones"]:
            fuente[("Alcaldía", norm(c["canton"]))] = c

    nuevas, partidos = [], []
    for (dig, terr), mapa in nombres.items():
        reg = fuente.get((dig, norm(terr)))
        if not reg:
            print(f"  (sin datos) {dig} {terr}")
            continue
        for c in reg["candidatos"]:
            n = norm(c["nombre"])
            cerca = difflib.get_close_matches(n, list(mapa), n=1, cutoff=0.8)
            nom = mapa.get(n) or (mapa[cerca[0]] if cerca else c["nombre"].title())
            s = SIGLAS_CNE.get(norm(nom)) or SIGLAS_CNE.get(n) or sigla(c["organizacion"])
            partidos.append([dig, terr, nom, s])
        pct = round(float(reg["actas"]["pct"]), 2)
        if dig == "Alcaldía":
            e = ELECTORES.get(norm(terr))
            if e:
                emitidos = reg["votos_validos"] + reg["votos_blancos"] + reg["votos_nulos"]
                part = PARTICIPACION_CANTON.get(norm(terr), PARTICIPACION)
                pct = min(100.0, round(emitidos / (e * part) * 100, 2))
            else:
                print(f"  ! {terr}: sin electores en ELECTORES, uso % provincial")
        if pct <= ultimo[(dig, terr)]:
            print(f"  sin cambio  {dig} {terr}: {pct}% actas")
            continue
        tot = sum(c["votos"] for c in reg["candidatos"]) or 1
        for c in reg["candidatos"]:
            n = norm(c["nombre"])
            # tolera caracteres dañados en la fuente (p. ej. Ñ -> �)
            cerca = difflib.get_close_matches(n, list(mapa), n=1, cutoff=0.8)
            nom = mapa.get(n) or (mapa[cerca[0]] if cerca else c["nombre"].title())
            nuevas.append([dig, terr, pct, nom, round(c["votos"] / tot * 100, 2)])
        print(f"  NUEVO       {dig} {terr}: {pct}% actas")

    with open(PARTIDOS, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["dignidad", "territorio", "candidato", "sigla"])
        w.writerows(partidos)
    if nuevas:
        with open(DATOS, "a", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows(nuevas)
    escribir_estado(d.get("actualizacion"))
    if nuevas or "--graficar" in sys.argv:
        subprocess.run([sys.executable, os.path.join(AQUI, "grafico_avance.py")])
    print("Corte de la fuente:", d.get("actualizacion"))
    if nuevas and "--publicar" in sys.argv:
        publicar(d.get("actualizacion"))


def publicar(corte):
    """Sube datos y gráficos al repo de GitHub (la página se actualiza sola)."""
    g = lambda *a: subprocess.run(["git", "-C", AQUI, *a], capture_output=True, text=True)
    g("add", "-A")
    if not g("status", "--porcelain").stdout.strip():
        print("  publicar: sin cambios")
        return
    g("commit", "-q", "-m", f"Corte {corte}")
    r = g("push", "-q", "origin", "main")
    print("  publicado en GitHub" if r.returncode == 0 else f"  ERROR al publicar: {r.stderr.strip()[:200]}")


if __name__ == "__main__":
    main()
