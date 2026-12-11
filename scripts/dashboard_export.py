#!/usr/bin/env python3
"""Genera los archivos de datos del dashboard de pronósticos (próxima jornada de cada liga).

Escribe en --out:
    partidos.json    un renglón por partido: 1X2 (modelo y ajustado por noticias), tres
                     escenarios, goles totales y estadísticas esperadas por equipo
    marcadores.json  los seis marcadores exactos más probables de cada partido
    mercados.json    todas las selecciones de cada partido (1X2, doble oportunidad, goles,
                     ambos marcan, 1er tiempo, córners, faltas, amarillas, tiros a puerta) con
                     probabilidad, frecuencia de la liga, cuota justa y la recomendada
    fiabilidad.json  RPS del modelo, la línea base y el mercado por liga (de
                     futbol_data/<LIGA>_backtest.json, que escribe backtest.py --json)

Requiere haber corrido antes: fetch_data.py --league ... --fixtures

Ajustes por noticias (opcional, --ajustes): JSON con una lista de
    {"liga": "SP1", "local": "Barcelona", "visitante": "Real Madrid",
     "delta": [2, 0, -2], "nota": "Madrid sin Vinícius (sancionado)..."}
con los nombres de equipo de football-data y `delta` en puntos porcentuales
(local, empate, visitante). Una entrada con delta [0, 0, 0] solo añade la nota.
Campos de trazabilidad (desde el 2-nov-2026): "fuente" (medio o URL), "publicado" (fecha y hora
ISO de la noticia) y "estado": "confirmada", "probable", "duda" o "rumor". Las entradas antiguas sin
estado se toman como confirmadas (así se pedían).
Desde el 3-dic-2026 el delta sale de "bajas" con las reglas de noticias.py (confirmada completo, probable
la mitad, duda y rumor 0); con cuotas se registra en sombra para medir si ayuda.

Ejemplo:
    python scripts/dashboard_export.py --league MEX SP1 E0 --ajustes ajustes.json --out dash_out
"""
import argparse
import json
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from fd_common import DATA_DIR, league_name, load_league, p_over_mercado, played
from models import implied_probs, score_matrix_from
from predict import predict_match
from stat_models import MODEL_VERSION, MatchModel, a_sin_cuotas, calibrar, w_market, xi_for
import contexto as C
import europa
import compromisos
import importancia as IMP
import jugadores as J
import recalibracion as RECAL
import noticias as NOT
import eliminatorias as ELIM
import confianza as CONF
import perfil_partido as PERF

LABEL = {"MEX": "Liga MX", "SP1": "LaLiga", "E0": "Premier League", "I1": "Serie A", "D1": "Bundesliga",
         "F1": "Ligue 1", "N1": "Eredivisie", "P1": "Primeira Liga", "UCL": "Champions League", "UEL": "Europa League", "UECL": "Conference League", "USA": "MLS",
         "SAU": "Saudi Pro League", "BRA": "Brasileirão", "ARG": "Liga Profesional Argentina", "CDR": "Copa del Rey", "CRB": "Carabao Cup", "CIT": "Copa Italia", "FAC": "FA Cup", "SCC": "Copa de Escocia", "E1": "Championship", "E2": "League One", "E3": "League Two",
         "UNL": "Liga de Naciones UEFA", "CNL": "Liga de Naciones Concacaf",
         "T1": "Superliga de Turquía", "AUT": "Bundesliga de Austria", "G1": "Superliga de Grecia", "DNK": "Superliga de Dinamarca", "B1": "Primera División de Bélgica",
         "D2": "2. Bundesliga", "NOR": "Eliteserien", "SP2": "Segunda División", "N2": "Eerste Divisie"}  # D2 y NOR desde 4-dic-2026; SP2 y N2 desde 11-dic-2026
# selecciones: nombre de ESPN (inglés) -> español (Ligas de Naciones UEFA y Concacaf, 11-nov-2026)
SELECCIONES_ES = {
    "Albania": "Albania", "Andorra": "Andorra", "Anguilla": "Anguila", "Antigua and Barbuda": "Antigua y Barbuda",
    "Armenia": "Armenia", "Aruba": "Aruba", "Austria": "Austria", "Azerbaijan": "Azerbaiyán", "Bahamas": "Bahamas",
    "Barbados": "Barbados", "Belarus": "Bielorrusia", "Belgium": "Bélgica", "Belize": "Belice", "Bermuda": "Bermudas",
    "Bonaire": "Bonaire", "Bosnia-Herzegovina": "Bosnia y Herzegovina", "British Virgin Islands": "Islas Vírgenes Británicas",
    "Bulgaria": "Bulgaria", "Canada": "Canadá", "Cayman Islands": "Islas Caimán", "Costa Rica": "Costa Rica",
    "Croatia": "Croacia", "Cuba": "Cuba", "Curaçao": "Curazao", "Cyprus": "Chipre", "Czechia": "Chequia",
    "Denmark": "Dinamarca", "Dominica": "Dominica", "Dominican Republic": "República Dominicana",
    "El Salvador": "El Salvador", "England": "Inglaterra", "Estonia": "Estonia", "Faroe Islands": "Islas Feroe",
    "Finland": "Finlandia", "France": "Francia", "French Guiana": "Guayana Francesa", "Georgia": "Georgia",
    "Germany": "Alemania", "Gibraltar": "Gibraltar", "Greece": "Grecia", "Grenada": "Granada",
    "Guadeloupe": "Guadalupe", "Guatemala": "Guatemala", "Guyana": "Guyana", "Haiti": "Haití", "Honduras": "Honduras",
    "Hungary": "Hungría", "Iceland": "Islandia", "Israel": "Israel", "Italy": "Italia", "Jamaica": "Jamaica",
    "Kazakhstan": "Kazajistán", "Kosovo": "Kosovo", "Latvia": "Letonia", "Liechtenstein": "Liechtenstein",
    "Lithuania": "Lituania", "Luxembourg": "Luxemburgo", "Malta": "Malta", "Martinique": "Martinica",
    "Mexico": "México", "Moldova": "Moldavia", "Montenegro": "Montenegro", "Montserrat": "Montserrat",
    "Netherlands": "Países Bajos", "Nicaragua": "Nicaragua", "North Macedonia": "Macedonia del Norte",
    "Northern Ireland": "Irlanda del Norte", "Norway": "Noruega", "Panama": "Panamá", "Poland": "Polonia",
    "Portugal": "Portugal", "Puerto Rico": "Puerto Rico", "Republic of Ireland": "Irlanda", "Romania": "Rumania",
    "San Marino": "San Marino", "Scotland": "Escocia", "Serbia": "Serbia", "Sint Maarten": "San Martín (Países Bajos)",
    "Slovakia": "Eslovaquia", "Slovenia": "Eslovenia", "Spain": "España", "St. Kitts and Nevis": "San Cristóbal y Nieves",
    "St. Lucia": "Santa Lucía", "St. Martin": "San Martín (Francia)", "St. Vincent and the Grenadines": "San Vicente y las Granadinas",
    "Suriname": "Surinam", "Sweden": "Suecia", "Switzerland": "Suiza", "Trinidad and Tobago": "Trinidad y Tobago",
    "Turks and Caicos Islands": "Islas Turcas y Caicos", "Türkiye": "Turquía", "US Virgin Islands": "Islas Vírgenes de EE. UU.",
    "Ukraine": "Ucrania", "United States": "Estados Unidos", "Wales": "Gales",
}
NOMBRES = {**SELECCIONES_ES,
    "Club America": "América", "Guadalajara Chivas": "Chivas", "UNAM Pumas": "Pumas", "Tigres UANL": "Tigres",
    "Club Leon": "León", "Club Tijuana": "Tijuana", "Queretaro": "Querétaro", "Juarez": "Juárez",
    "Santos Laguna": "Santos", "Mazatlan FC": "Mazatlán", "Ath Madrid": "Atlético de Madrid",
    "Ath Bilbao": "Athletic Club", "Vallecano": "Rayo Vallecano", "Santander": "Racing de Santander",
    "Espanol": "Espanyol", "La Coruna": "Deportivo La Coruña", "Sociedad": "Real Sociedad",
    "Celta": "Celta de Vigo", "Alaves": "Alavés", "Malaga": "Málaga", "Nott'm Forest": "Nottingham Forest",
    "Man City": "Manchester City", "Man United": "Manchester United",
    "Paris SG": "PSG", "Bayern Munich": "Bayern Múnich", "Dortmund": "Borussia Dortmund",
    "Leverkusen": "Bayer Leverkusen", "Ein Frankfurt": "Eintracht Fráncfort", "M'gladbach": "Borussia Mönchengladbach",
    "FC Koln": "Colonia", "Inter": "Inter de Milán", "Milan": "AC Milan", "Sp Lisbon": "Sporting de Lisboa",
    "Sp Braga": "Sporting de Braga", "PSV Eindhoven": "PSV", "Club Brugge": "Brujas", "St Gilloise": "Union Saint-Gilloise",
    "Olympiakos": "Olympiacos", "Ajax": "Ajax", "Feyenoord": "Feyenoord", "AZ Alkmaar": "AZ Alkmaar",
    "Guimaraes": "Vitória de Guimarães", "Famalicao": "Famalicão", "Academico Viseu": "Académico de Viseu",
    "Maritimo": "Marítimo",
}
COPAS = tuple(europa.COPAS_POOL)  # copas que se pronostican con su conjunto de ligas (europa.py)

# Recomendación por partido: entre las selecciones con probabilidad final de REC_MIN a
# REC_MAX, la que más se aparta de lo típico de la liga (probabilidad − frecuencia
# histórica de ese mercado). Córners y amarillas no entran: en el walk-forward de oct-2026
# sus modelos por equipo apenas superaban a la media de la liga, así que su probabilidad es
# casi la frecuencia de la liga y no dice nada propio del partido.
# Faltas tampoco (desde el 27-oct-2026): el usuario no las usa para apostar; se siguen
# calculando y guardando en el registro solo para análisis interno.
REC_GRUPOS = ("Resultado", "Doble oportunidad", "Goles", "Ambos marcan", "Tiros a puerta")
REC_MIN, REC_MAX = 0.55, 0.85
# 3-dic-2026: mínimo propio de los picks de goles. En el walk-forward (7,122 partidos) los de 65–70% acertaron 56%
# (132 casos) y en vivo 55% contra 66% prometido; desde 70% salen calibrados (78.9% vs 78.9%).
REC_MIN_GRUPO = {"Goles": 0.70}
FALTAS_INTERNAS = {"fal_local", "fal_visita", "fal_linea", "fal_mas", "arbitro_faltas", "arbitro_partidos",
                   "ctx_faltas", "hum_fal_mas"}
STAT_MARKETS = (("tiros_puerta", "Tiros a puerta", "tap", "sot", "tiros a puerta"),
                ("corners", "Córners", "cor", "corners", "córners"),
                ("amarillas", "Amarillas", "ama", "amarillas", "amarillas"))


# Notas del analista (formulario "Cuaderno del analista"; la tarea programada las baja a
# datos/notas_analista.json). Cada nota dice que un evento es `magnitud` puntos más probable
# de lo que dice el pronóstico publicado. Se publican aparte: nunca cambian la probabilidad
# final ni se mezclan con las cuotas. Tope por partido y mercado: ±HUM_TOPE puntos.
NOTAS = "notas_analista.json"
REGISTRO_JUGADORES = "registro_jugadores.csv"
# Selecciones (11-nov-2026): solo se publican partidos con cuotas; desde el 15-nov-2026 los que no tienen se publican
# marcados «solo modelo» (campo solo_modelo) y sin recomendación. En la Liga de Naciones UEFA 2026 (104 partidos)
# el mercado (RPS 0.1586) supera con claridad al modelo recalibrado (0.1736), y entre selecciones de niveles muy
# distintos que casi no se cruzan (p. ej. San Martín o Montserrat, recién ascendidas en la Concacaf) el modelo
# las sobrevalora: el Elo de clubes no separa bien a las selecciones (México 1549 ≈ Jamaica 1537).
SOLO_CON_CUOTAS = {"UNL", "CNL"}
JUG_LIGAS = ("E0", "SP1", "I1", "D1", "F1", "N1", "P1", "MEX", "USA", "UCL", "UEL", "UECL", "SAU",
             "T1", "B1", "AUT", "BRA", "ARG", "G1", "DNK", "E1", "E2", "E3")
# Ligas que el usuario quitó del modelo y del dashboard (31-oct-2026): se omiten aunque se pidan.
LIGAS_EXCLUIDAS: set[str] = set()  # BRA y ARG volvieron el 22-nov-2026 a pedido del usuario
REGISTRO_ANALISTA = "registro_analista.csv"
HUM_TOPE = 6


def load_notes(path: Path) -> dict:
    """{clave: [notas]} con clave = LIGA|local|visitante (nombres de football-data)."""
    if not path.exists():
        return {}
    out = {}
    for n in json.loads(path.read_text(encoding="utf-8-sig")):
        if n.get("clave") and n.get("mercado") and n.get("direccion"):
            out.setdefault(n["clave"], []).append(n)
    return out


def stat_line(p, key, lines):
    """Línea central y probabilidad de 'más de' de una estadística (o (None, None))."""
    if key not in p or not lines:
        return None, None
    ln = lines[1]
    return float(ln), float(p[key]["over"][ln])


def apply_notes(notes, aj, p, lines) -> tuple[dict, list]:
    """Probabilidades con criterio humano para el dashboard y una fila de registro por nota.
    `lines` = {"amarillas": (línea, p_más), "faltas": (línea, p_más)}."""
    fields, regs = {"hum_notas": len(notes)}, []
    clip = lambda x: float(min(max(x, 0.02), 0.98))
    d1x2 = np.zeros(3)
    dsum = {"goles": 0.0, "amarillas": 0.0, "faltas": 0.0}
    for n in notes:
        mag = float(min(abs(float(n.get("magnitud", 0))), HUM_TOPE))
        mer, dir_ = n["mercado"], n["direccion"]
        if mer == "resultado":
            k = {"local": 0, "empate": 1, "visitante": 2}.get(dir_)
            if k is None:
                continue
            code, p_mod = {0: "1", 1: "X", 2: "2"}[k], aj[k]
            otros = [j for j in range(3) if j != k]
            d = np.zeros(3)
            d[k] = mag
            for j in otros:
                d[j] = -mag * aj[j] / sum(aj[o] for o in otros)
            d1x2 += d
        else:
            if mer == "goles":
                ln, p_over = 2.5, float(p["over_2.5"])
                pre = "goles"
            elif mer in lines and lines[mer][0] is not None:
                ln, p_over = lines[mer]
                pre = {"amarillas": "ama", "faltas": "fal"}[mer]
            else:
                continue
            mas = dir_ == "mas"
            code = f"{pre}_{'mas' if mas else 'menos'}:{ln}"
            p_mod = p_over if mas else 1 - p_over
            dsum[mer] += mag if mas else -mag
        regs.append({"nota_id": n.get("id"), "editada": n.get("editada") or n.get("creada"),
                     "autor": n.get("autor"), "factor": n.get("factor"), "confianza": n.get("confianza"),
                     "mercado": mer, "direccion": dir_, "magnitud": mag, "codigo": code,
                     "p_modelo": float(p_mod), "p_humano": clip(p_mod + mag / 100)})
    if any(n["mercado"] == "resultado" for n in notes):
        top = np.abs(d1x2).max()
        if top > HUM_TOPE:
            d1x2 *= HUM_TOPE / top
        h = np.clip(np.array(aj) + d1x2 / 100, 0.02, None)
        h /= h.sum()
        fields.update(hum_local=float(h[0]), hum_empate=float(h[1]), hum_visita=float(h[2]))
    for mer, key, base in (("goles", "hum_over_2_5", float(p["over_2.5"])),
                           ("amarillas", "hum_ama_mas", lines.get("amarillas", (None, None))[1]),
                           ("faltas", "hum_fal_mas", lines.get("faltas", (None, None))[1])):
        if base is not None and any(n["mercado"] == mer for n in notes):
            fields[key] = clip(base + max(min(dsum[mer], HUM_TOPE), -HUM_TOPE) / 100)
    fields["hum_texto"] = " · ".join(
        f"{n.get('factor', 'Otro')} ({n.get('confianza', 'media')}): {str(n.get('justificacion', '')).strip()}"
        for n in notes)
    return fields, regs


HANDICAPS = (1.5, 2.5)
GOLES_EQUIPO = (0.5, 1.5, 2.5)


def derivados(mm, p, aj, local, visita) -> list[tuple]:
    """Mercados que salen de la matriz de marcadores (15-nov-2026): hándicap europeo, empate no válido,
    goles por equipo, gana sin recibir gol, marcador exacto, goles par/impar y, con el modelo de mitades,
    1X2 del 1er tiempo, totales del 2º tiempo y descanso/final.
    Validación (walk-forward ago-2025 a nov-2026, 8 ligas, ~3,600 partidos; log loss frente a la frecuencia
    de la liga): hándicap −9.8%, empate no válido −12.6%, goles por equipo −4 a −6%, gana sin recibir gol
    −5 a −6%, descanso/final −2.9%, marcador exacto −1.7%, 1X2 del 1er tiempo −0.8 a −3.7%, 2º tiempo −0.4%;
    par/impar empata (−0.03%). Calibrados por tramos (desvíos de 1–3 puntos).
    La matriz usa los goles esperados publicados (ya ajustados a la línea de más/menos 2.5 si hay cuota)
    y se reescala por resultado para que su 1X2 coincida con el 1X2 final publicado (`aj`).
    `base`: la frecuencia del mismo evento en los partidos de entrenamiento de la liga."""
    lam, mu = p["xg"]
    M = score_matrix_from(lam, mu, mm.dc.rho)
    i, j = np.indices(M.shape)
    for mask, objetivo in ((i > j, aj[0]), (i == j, aj[1]), (i < j, aj[2])):
        s = M[mask].sum()
        if s > 0:
            M = np.where(mask, M * objetivo / s, M)
    M = M / M.sum()
    tr = mm._train
    hg, ag = tr.hg.to_numpy(), tr.ag.to_numpy()
    fr = lambda cond: float(np.mean(cond)) if len(hg) else float("nan")
    d = i - j
    rows = []
    for h in HANDICAPS:
        for sg in (-1, 1):
            et, et_v = ("-", "+") if sg < 0 else ("+", "-")
            pl = float(M[d + sg * h > 0].sum())
            bl = fr(hg - ag + sg * h > 0)
            rows += [(f"hc_l:{et}{h}", "Hándicap", f"{local} {et}{h}", pl, bl, None),
                     (f"hc_v:{et_v}{h}", "Hándicap", f"{visita} {et_v}{h}", 1 - pl, 1 - bl, None)]
    nd = aj[0] + aj[2]
    if nd > 0:
        b1, b2 = fr(hg > ag), fr(hg < ag)
        rows += [("dnb_1", "Empate no válido", f"{local} (empate no válido)", aj[0] / nd, b1 / max(b1 + b2, 1e-9), None),
                 ("dnb_2", "Empate no válido", f"{visita} (empate no válido)", aj[2] / nd, b2 / max(b1 + b2, 1e-9), None)]
    for pre, nom, eje, col in (("gl", local, 1, hg), ("gv", visita, 0, ag)):
        marg = M.sum(axis=eje)
        k = np.arange(len(marg))
        for ln in GOLES_EQUIPO:
            po, fo = float(marg[k > ln].sum()), fr(col > ln)
            rows += [(f"{pre}_mas:{ln}", "Goles por equipo", f"{nom}: más de {ln} goles", po, fo, None),
                     (f"{pre}_menos:{ln}", "Goles por equipo", f"{nom}: menos de {ln} goles", 1 - po, 1 - fo, None)]
    rows += [("gana_cero_1", "Goles por equipo", f"{local} gana sin recibir gol", float(M[(i > j) & (j == 0)].sum()), fr((hg > ag) & (ag == 0)), None),
             ("gana_cero_2", "Goles por equipo", f"{visita} gana sin recibir gol", float(M[(i < j) & (i == 0)].sum()), fr((hg < ag) & (hg == 0)), None)]
    tot = i + j
    pp = float(M[tot % 2 == 0].sum())
    rows += [("par", "Goles", "Total de goles par (incluye 0)", pp, fr((hg + ag) % 2 == 0), None),
             ("impar", "Goles", "Total de goles impar", 1 - pp, fr((hg + ag) % 2 == 1), None)]
    flat = sorted(((int(a), int(b), float(M[a, b])) for a in range(M.shape[0]) for b in range(M.shape[1])), key=lambda t: -t[2])[:8]
    for a, b, pr in flat:
        rows.append((f"ms:{a}-{b}", "Marcador exacto", f"Marcador exacto {a}-{b}", pr, fr((hg == a) & (ag == b)), None))
    m = p.get("mitades")
    if m:
        ht = tr.dropna(subset=["hthg", "htag"]) if "hthg" in tr else tr.iloc[0:0]
        h1, a1 = ht.hthg.to_numpy(), ht.htag.to_numpy()
        h2, a2 = ht.hg.to_numpy() - h1, ht.ag.to_numpy() - a1
        fh = lambda cond: float(np.mean(cond)) if len(h1) else float("nan")
        p1 = m["ht_1x2"]
        rows += [("1t_1", "1er tiempo", f"{local} gana el 1er tiempo", p1[0], fh(h1 > a1), None),
                 ("1t_X", "1er tiempo", "Empate al descanso", p1[1], fh(h1 == a1), None),
                 ("1t_2", "1er tiempo", f"{visita} gana el 1er tiempo", p1[2], fh(h1 < a1), None)]
        for ln in (0.5, 1.5):
            po, fo = m[f"2t_over_{ln}"], fh(h2 + a2 > ln)
            rows += [(f"2t_mas:{ln}", "2º tiempo", f"Más de {ln} goles en el 2º tiempo", po, fo, None),
                     (f"2t_menos:{ln}", "2º tiempo", f"Menos de {ln} goles en el 2º tiempo", 1 - po, 1 - fo, None)]
        # «mitad con más goles» no se publica: en el walk-forward (8 ligas, 3,598 partidos) fue peor que la
        # frecuencia de la liga (log loss +1.3%)
        lab = lambda x, y: np.where(x > y, "1", np.where(x == y, "X", "2"))
        hf = np.char.add(np.char.add(lab(h1, a1), "/"), lab(ht.hg.to_numpy(), ht.ag.to_numpy())) if len(h1) else np.array([])
        nom = {"1": local, "X": "empate", "2": visita}
        for k, pr in m["ht_ft"].items():
            a_, b_ = k.split("/")
            rows.append((f"htft:{k}", "Descanso/final", f"Descanso {nom[a_]} / final {nom[b_]}", pr, fh(hf == k), None))
    return rows


def market_rows(mm, p, aj, odds, local, visita, delta=None) -> list[dict]:
    """Todas las selecciones de un partido con su probabilidad final, la frecuencia de la liga
    (`base`) y la cuota del mercado cuando la hay (solo 1X2). `sel` es un código estable que
    evaluar_registro.py sabe liquidar con el resultado. `delta`: {prefijo: desplazamiento logit} de
    recalibracion.py para los «más de» de ese mercado (el «menos de» es 1 − p)."""
    tr = mm._train
    res = np.sign(tr.hg - tr.ag)
    b1x2 = [float((res == 1).mean()), float((res == 0).mean()), float((res == -1).mean())]
    ok = lambda o: float(o) if o is not None and pd.notna(o) and float(o) > 1 else None
    rows = [
        ("1", "Resultado", "Gana " + local, aj[0], b1x2[0], ok(odds[0])),
        ("X", "Resultado", "Empate", aj[1], b1x2[1], ok(odds[1])),
        ("2", "Resultado", "Gana " + visita, aj[2], b1x2[2], ok(odds[2])),
        ("1X", "Doble oportunidad", local + " o empate", aj[0] + aj[1], b1x2[0] + b1x2[1], None),
        ("X2", "Doble oportunidad", visita + " o empate", aj[2] + aj[1], b1x2[2] + b1x2[1], None),
        ("12", "Doble oportunidad", local + " o " + visita, aj[0] + aj[2], b1x2[0] + b1x2[2], None),
    ]
    for ln in (1.5, 2.5, 3.5):
        po, fo = p[f"over_{ln}"], mm.freq("goles", ln)
        rows += [(f"goles_mas:{ln}", "Goles", f"Más de {ln} goles", po, fo, None),
                 (f"goles_menos:{ln}", "Goles", f"Menos de {ln} goles", 1 - po, 1 - fo, None)]
    fb = mm.freq("btts")
    rows += [("btts_si", "Ambos marcan", "Ambos marcan: sí", p["btts"], fb, None),
             ("btts_no", "Ambos marcan", "Ambos marcan: no", 1 - p["btts"], 1 - fb, None)]
    m = p.get("mitades")
    if m:
        for ln in (0.5, 1.5):
            po, fo = m[f"1t_over_{ln}"], mm.freq("1t", ln)
            rows += [(f"1t_mas:{ln}", "1er tiempo", f"Más de {ln} goles en el 1er tiempo", po, fo, None),
                     (f"1t_menos:{ln}", "1er tiempo", f"Menos de {ln} goles en el 1er tiempo", 1 - po, 1 - fo, None)]
    for key, grupo, pre, kind, unidad in STAT_MARKETS:
        if key not in p:
            continue
        for ln, po in p[key]["over"].items():
            po = RECAL.corregir(po, (delta or {}).get(pre, 0.0))
            fo = mm.freq(kind, ln)
            rows += [(f"{pre}_mas:{ln}", grupo, f"Más de {ln} {unidad}", po, fo, None),
                     (f"{pre}_menos:{ln}", grupo, f"Menos de {ln} {unidad}", 1 - po, 1 - fo, None)]
    try:
        rows += derivados(mm, p, aj, local, visita)
    except Exception as e:  # nunca frena la exportación
        print(f"  (mercados derivados no disponibles: {e})")
    out = [{"codigo": c, "grupo": g, "mercado": t, "prob": float(pr), "base": float(b), "cuota": cu}
           for c, g, t, pr, b, cu in rows]
    cands = [r for r in out if r["grupo"] in REC_GRUPOS and max(REC_MIN, REC_MIN_GRUPO.get(r["grupo"], 0)) <= r["prob"] <= REC_MAX]
    best = max(cands, key=lambda r: (r["prob"] - r["base"], r["prob"]), default=None)
    for r in out:
        r["recomendada"] = r is best
    return out


def primeras_cuotas(reg_path: Path) -> dict:
    """{(liga, local, visitante, fecha): (fecha_prediccion, cuota_l, cuota_e, cuota_v)} de la PRIMERA
    publicación con cuotas de cada partido en el registro (para mostrar cuánto se movió el mercado)."""
    if not reg_path.exists():
        return {}
    R = pd.read_csv(reg_path, usecols=lambda c: c in {"fecha_prediccion", "liga", "local", "visitante", "fecha_partido",
                                                      "cuota_l", "cuota_e", "cuota_v"})
    R = R.dropna(subset=["cuota_l", "cuota_e", "cuota_v"]).sort_values("fecha_prediccion")
    R = R.groupby(["liga", "local", "visitante", "fecha_partido"], as_index=False).first()
    return {(r.liga, r.local, r.visitante, str(r.fecha_partido)[:10]): (r.fecha_prediccion, r.cuota_l, r.cuota_e, r.cuota_v)
            for r in R.itertuples()}


def descanso(fechas, inicio: pd.Timestamp):
    """(días desde su último partido, partidos en los 14 días previos) con las fechas de partidos jugados
    del equipo en todas las competiciones que tenemos de ESPN. (None, None) sin datos."""
    prev = sorted(d for d in fechas if d.normalize() < inicio.normalize())
    if not prev:
        return None, None
    dias = int((inicio.normalize() - prev[-1].normalize()).days)
    return dias, int(sum((inicio.normalize() - d.normalize()).days <= 14 for d in prev))


def tras_fifa(fechas, inicio: pd.Timestamp, fechas_fifa) -> bool:
    """Primer partido de club tras una fecha FIFA: sin partido del equipo en 9+ días y con partidos de selecciones
    en medio (desde el último partido del equipo hasta este)."""
    prev = [d for d in fechas if d.normalize() < inicio.normalize()]
    if not prev:
        return False
    ult = max(prev).normalize()
    if (inicio.normalize() - ult).days < 9:
        return False
    return any(ult < d < inicio.normalize() for d in fechas_fifa)


def next_round(fx: pd.DataFrame, today: date, max_days: int) -> pd.DataFrame:
    """El próximo partido pendiente de cada equipo: entra un partido si es el siguiente para
    los dos (con jornadas entre semana, cortar al primer equipo repetido dejaba fuera casi
    toda la jornada siguiente)."""
    fx = fx.copy()
    fx["date"] = pd.to_datetime(fx["date"])
    fx = fx[(fx.date.dt.date >= today) & (fx.date.dt.date <= today + pd.Timedelta(days=max_days))]
    fx = fx.sort_values(["date", "hora"] if "hora" in fx else "date", na_position="last")
    seen, keep = set(), []
    for i, r in fx.iterrows():
        if r.home not in seen and r.away not in seen:
            keep.append(i)
        seen |= {r.home, r.away}
    return fx.loc[keep]


def round_number(df: pd.DataFrame, code: str, today: date) -> int:
    """Jornada estimada: mediana de partidos jugados por equipo en el torneo actual + 1.
    Liga MX tiene dos torneos por temporada (Apertura desde julio, Clausura desde enero)."""
    if code == "MEX":
        start = pd.Timestamp(today.year, 7 if today.month >= 7 else 1, 1)
        cur = df[df.date >= start]
    elif code in COPAS:
        cur = df[(df.league == code) & (df.season == df.season.iloc[-1])]
    else:
        cur = df[df.season == df.season.iloc[-1]]
    counts = pd.concat([cur.home, cur.away]).value_counts()
    return int(np.median(counts)) + 1 if len(counts) else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--league", nargs="+", required=True)
    ap.add_argument("--ajustes", help="JSON con ajustes por noticias")
    ap.add_argument("--out", required=True)
    ap.add_argument("--days", type=int, default=14, help="Horizonte máximo en días (def. 14)")
    ap.add_argument("--no-registro", action="store_true",
                    help="No añadir los pronósticos a registro_pronosticos.csv (pruebas)")
    ap.add_argument("--notas", help=f"JSON con las notas del analista (def. futbol_data/{NOTAS})")
    ap.add_argument("--no-jugadores", action="store_true", help="Sin pronósticos por jugador (más rápido)")
    a = ap.parse_args()

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    today = date.today()
    ajustes = {}
    if a.ajustes and Path(a.ajustes).exists():
        # 3-dic-2026: el delta sale de las bajas con reglas fijas (noticias.py); probable = medio delta
        for e in json.loads(Path(a.ajustes).read_text(encoding="utf-8")):
            estado = str(e.get("estado") or "confirmada").lower()
            delta = NOT.delta_de(e)
            nota = e.get("nota", "") + ("" if estado == "confirmada" else f" (sin confirmar: {estado})")
            ajustes[(e["liga"].upper(), e["local"], e["visitante"])] = (delta, nota)
    aplicar_noticias = NOT.decision(DATA_DIR) == "aplicar"
    if not aplicar_noticias:
        print("Noticias: solo texto (la evaluación no encontró mejora); los deltas se registran en sombra")

    partidos, marcadores, fiab, registro, mercados = [], [], [], [], []
    form, registro_hum = [], []
    notas = load_notes(Path(a.notas) if a.notas else DATA_DIR / NOTAS)
    # jugadores: un estado con las alineaciones de todas las competiciones (ESPN)
    jugadores, registro_jug, st_j = [], [], None
    if not a.no_jugadores:
        try:
            Lj = J.load_all(JUG_LIGAS, DATA_DIR)
            st_j = J.build_state(Lj) if len(Lj) else None
        except Exception as e:
            print(f"(sin pronósticos por jugador: {e})")
    now = datetime.now().isoformat(timespec="minutes")
    cuotas_ini = primeras_cuotas(DATA_DIR / "registro_pronosticos.csv")
    # recalibración por mercado (recalibracion.py): se actualiza sola si tiene más de 7 días
    if not RECAL.vigente():
        try:
            for c in RECAL.LIGAS:
                try:
                    RECAL.actualizar_liga(c)
                except (Exception, SystemExit) as e:
                    print(f"  (recalibración: {c} sin actualizar: {e})")
            (DATA_DIR / RECAL.ARCHIVO).write_text(json.dumps(RECAL.ajustar(), ensure_ascii=False, indent=1), encoding="utf-8")
        except Exception as e:  # nunca frena la exportación
            print(f"(recalibración no actualizada: {e})")
    recal = RECAL.cargar()
    for fam, f in recal.get("familias", {}).items():
        print(f"Recalibración {fam}: global {f['global']:+.3f} (logit)")
    # fechas de partidos de selecciones (Ligas de Naciones) para detectar la vuelta de una fecha FIFA (3-dic-2026)
    fechas_fifa = []
    for c in ("UNL", "CNL"):
        try:
            fechas_fifa += list(pd.to_datetime(pd.read_csv(DATA_DIR / f"{c}.csv", usecols=["date"]).date))
        except Exception:
            pass
    fechas_fifa = sorted(set(d.normalize() for d in fechas_fifa))
    fechas_eq = {}  # equipo ESPN -> fechas de sus partidos jugados (todas las competiciones de JUG_LIGAS)
    if st_j is not None:
        for eq, h in st_j.team_hist.items():
            fechas_eq[eq] = [pd.Timestamp(x[0]) for x in h]
    fuera = [lg.upper() for lg in a.league if lg.upper() in LIGAS_EXCLUIDAS]
    if fuera:
        print(f"Ligas excluidas del modelo y del dashboard (se omiten): {', '.join(fuera)}")
    for code in (lg.upper() for lg in a.league if lg.upper() not in LIGAS_EXCLUIDAS):
        nombre = LABEL.get(code, league_name(code))
        df = played(load_league(code))
        fx_path = DATA_DIR / f"{code}_fixtures.csv"
        if not fx_path.exists():
            print(f"{code}: sin próximos partidos (corre fetch_data.py --fixtures)")
            continue
        fx = next_round(pd.read_csv(fx_path), today, a.days)
        if fx.empty:
            print(f"{code}: sin partidos en los próximos {a.days} días")
            continue
        cup = code in COPAS
        modelo = lambda t: t  # nombre del equipo en el modelo
        df_fit = df
        if code in europa.CON_INFERIOR:  # Copa del Rey: amateurs sin liga -> «Categoría inferior»
            dom_cdr = europa.equipos_liga(df, code)
            df_fit = europa.a_inferior(df, dom_cdr)
            modelo = lambda t: t if t in dom_cdr else europa.INFERIOR
        mm = MatchModel(xi=xi_for(code)).fit(df_fit, freq_df=df_fit[df_fit.league == code] if cup else None)
        to_es = J.fd_to_espn(code, DATA_DIR, europa.COPAS_POOL[code][0] if cup else ())
        tr_ = mm._train.dropna(subset=["h_shots", "a_shots", "h_sot", "a_sot"])
        r_sh = float((tr_.h_shots + tr_.a_shots).sum() / (tr_.h_sot + tr_.a_sot).sum()) if len(tr_) else 2.9
        tr_ = mm._train.dropna(subset=["h_sot", "a_sot"])
        r_sot = float((tr_.h_sot + tr_.a_sot).sum() / (tr_.hg + tr_.ag).sum()) if len(tr_) else 3.2
        teams = set(mm.dc.teams)
        jornada = f"Jornada {round_number(df, code, today)}"
        if cup:  # sin liga doméstica en los datos = solo partidos europeos
            dom = df[df.league != code]
            dom_teams = set(dom.home) | set(dom.away)
            pocos = lambda t: t not in dom_teams or int(((df.home == t) | (df.away == t)).sum()) < 10
        else:
            pocos = lambda t: int(((df.home == t) | (df.away == t)).sum()) < 10
        # importancia del partido por simulación (solo informativa: no cambia las probabilidades)
        imp = {}
        if code in IMP.OBJETIVOS:
            try:
                I = IMP.importancia_liga(code, desde=fx.date.min())
                imp = {(d.strftime("%Y-%m-%d"), h, v): (ih, ia) for d, h, v, ih, ia in
                       zip(I.date, I.home, I.away, I.imp_h, I.imp_a) if pd.notna(ih) and pd.notna(ia)}
            except Exception as e:  # nunca frena la exportación
                print(f"  (importancia no disponible en {code}: {e})")
        delta_recal = {fam: RECAL.desplazamiento(recal, fam, code) for fam in RECAL.FAMILIAS}
        n = 0
        for r in fx.itertuples():
            mh, ma = modelo(r.home), modelo(r.away)
            if mh == ma == europa.INFERIOR:
                print(f"  (omitido {r.home} vs {r.away}: dos equipos de categoría inferior)")
                continue
            if mh not in teams or ma not in teams:
                print(f"  (omitido {r.home} vs {r.away}: equipo sin historial)")
                continue
            hora_r = getattr(r, "hora", None)
            inicio = pd.Timestamp(f"{r.date.strftime('%Y-%m-%d')} {hora_r}") if isinstance(hora_r, str) and hora_r else None
            horizonte = (inicio - pd.Timestamp(now)).total_seconds() / 60 if inicio is not None else None
            if horizonte is not None and horizonte <= 0:
                print(f"  (omitido {r.home} vs {r.away}: ya empezó)")
                continue  # ya empezó: no se publica ni se registra (ni partidos, ni mercados, ni jugadores)
            # selecciones sin cuotas (15-nov-2026, a pedido del usuario): se publican marcadas «solo modelo» y sin recomendación
            solo_modelo = code in SOLO_CON_CUOTAS and not all(pd.notna(getattr(r, c, np.nan)) for c in ("odds_h", "odds_d", "odds_a"))
            n += 1
            arbitro = getattr(r, "referee", None)
            arbitro = arbitro if isinstance(arbitro, str) and arbitro.strip() else None
            clasico = bool(C.es_clasico(code, r.home, r.away))
            nec_h, nec_a = (1, 1) if cup else C.necesidad_proxima(df, code, r.home, r.away)
            ctx = {"clasico": clasico, "nada": nec_h == 0 or nec_a == 0}
            # cuotas de más/menos 2.5 (football-data, ligas principales): ajustan los mercados de goles
            ou_mkt = p_over_mercado(getattr(r, "ou_o", np.nan), getattr(r, "ou_u", np.nan))
            p = predict_match(mm, mh, ma, referee=arbitro, contexto=ctx,
                              ou_mercado=ou_mkt if np.isfinite(ou_mkt) else None)
            ref_info = p.get("faltas", {}).get("arbitro")
            pid = f"{code}-{n:02d}"
            delta, nota = ajustes.get((code, r.home, r.away), ([0, 0, 0], ""))
            odds = tuple(getattr(r, c, np.nan) for c in ("odds_h", "odds_d", "odds_a"))
            mkt = implied_probs(*odds) if all(pd.notna(o) for o in odds) else None
            vuelta = ELIM.ida(df, code, r.home, r.away, r.date)  # 3-dic-2026: contexto de eliminatoria
            if mkt:  # con cuotas: 100% mercado desde 24-nov-2026 (50% en Saudi); las noticias ya están en las cuotas
                wm = w_market(code)
                aj = [wm * mkt[k] + (1 - wm) * p["final"][k] for k in range(3)]
                aj = [v / sum(aj) for v in aj]
                # noticias en sombra: se registra cómo quedaría con el delta, sin publicarlo
                sin_not, con_not = (aj, NOT.aplicar(aj, delta)) if any(delta) else (None, None)
                fuente, delta = "mercado", [0, 0, 0]
            else:
                cal = calibrar(ELIM.ajustar(p["final"], vuelta), a_sin_cuotas(code))  # sin cuotas: vuelta de eliminatoria + recalibración
                cal = [v / sum(cal) for v in cal]
                sin_not, con_not = (cal, NOT.aplicar(cal, delta)) if any(delta) else (None, None)
                if not aplicar_noticias:
                    delta = [0, 0, 0]
                aj = NOT.aplicar(cal, delta)
                fuente = "modelo+noticias" if any(delta) else "modelo"
            m, gt = p.get("mitades"), p["goles_totales"]["rangos"]
            nuevo = [t for t in (r.home, r.away) if pocos(t)]
            # tiros a puerta esperados coherentes con la recalibración de sus líneas (18-nov-2026); también
            # mueve los tiros a puerta de los jugadores. Amarillas no: su media ya cuadraba (sesgo −0.08)
            if "tiros_puerta" in p and delta_recal.get("tap"):
                k_tap = RECAL.escala_media(p["tiros_puerta"]["over"], sum(p["tiros_puerta"]["exp"]), delta_recal["tap"])
                p["tiros_puerta"]["exp"] = tuple(x * k_tap for x in p["tiros_puerta"]["exp"])
            g = lambda k, i: p[k]["exp"][i] if k in p else None
            row = {
                "id": pid, "liga": nombre, "jornada": jornada, "fecha": r.date.strftime("%Y-%m-%d"),
                "hora": hora if isinstance(hora := getattr(r, "hora", None), str) else "",
                "local": NOMBRES.get(r.home, r.home), "visitante": NOMBRES.get(r.away, r.away),
                "p_local": p["final"][0], "p_empate": p["final"][1], "p_visita": p["final"][2],
                "p_local_aj": aj[0], "p_empate_aj": aj[1], "p_visita_aj": aj[2],
                "ajustado": any(delta), "nota": nota, "fuente": fuente, "solo_modelo": solo_modelo,
                "eliminatoria": ELIM.texto(vuelta, NOMBRES.get(r.home, r.home), NOMBRES.get(r.away, r.away)),
                "p_mercado_local": mkt[0] if mkt else None, "p_mercado_empate": mkt[1] if mkt else None,
                "p_mercado_visita": mkt[2] if mkt else None,
                "cuota_local": float(odds[0]) if mkt else None, "cuota_empate": float(odds[1]) if mkt else None,
                "cuota_visita": float(odds[2]) if mkt else None,
                "ascendido": ", ".join(NOMBRES.get(t, t) for t in nuevo),
                "goles_local": p["xg"][0], "goles_visita": p["xg"][1], "goles_total": p["xg"][0] + p["xg"][1],
                "g1t_local": m["xg_1t"][0] if m else None, "g1t_visita": m["xg_1t"][1] if m else None,
                "g2t_local": m["xg_2t"][0] if m else None, "g2t_visita": m["xg_2t"][1] if m else None,
                "tap_local": g("tiros_puerta", 0), "tap_visita": g("tiros_puerta", 1),
                "cor_local": g("corners", 0), "cor_visita": g("corners", 1),
                "fal_local": g("faltas", 0), "fal_visita": g("faltas", 1),
                "ama_local": g("amarillas", 0), "ama_visita": g("amarillas", 1),
                "tot_0_1": gt["0–1"], "tot_2_3": gt["2–3"], "tot_4_mas": gt["4+"],
                "over_1_5": p["over_1.5"], "over_2_5": p["over_2.5"], "over_3_5": p["over_3.5"],
                "ambos_marcan": p["btts"],
                "p_mercado_over_2_5": p["goles_mercado"]["mercado"] if "goles_mercado" in p else None,
                "goles_factor_mercado": round(p["goles_mercado"]["factor"], 3) if "goles_mercado" in p else None,
                "ht_local": m["ht_1x2"][0] if m else None, "ht_empate": m["ht_1x2"][1] if m else None,
                "ht_visita": m["ht_1x2"][2] if m else None,
                "elo_local": p["elo_rating"][0], "elo_visita": p["elo_rating"][1],
                "arbitro": arbitro or "",
                "arbitro_faltas": ref_info["factor"] if ref_info else None,
                "arbitro_partidos": ref_info["partidos"] if ref_info else None,
                "clave": f"{code}|{r.home}|{r.away}",
                "clasico": clasico, "nec_local": nec_h, "nec_visita": nec_a,
                "imp_local": round(imp[k][0], 3) if (k := (r.date.strftime("%Y-%m-%d"), r.home, r.away)) in imp else None,
                "imp_visita": round(imp[k][1], 3) if k in imp else None,
                "ctx_amarillas": p.get("amarillas", {}).get("contexto"), "ctx_faltas": p.get("faltas", {}).get("contexto"),
                "publicado": now,
            }
            # movimiento del mercado: probabilidad sin margen de la primera publicación con cuotas frente a la actual
            ini = cuotas_ini.get((code, r.home, r.away, row["fecha"]))
            mk0 = implied_probs(*ini[1:]) if ini and mkt else None
            if mk0:
                row.update(mov_desde=str(ini[0]), mov_local=mk0[0], mov_empate=mk0[1], mov_visita=mk0[2])
            # descanso y carga: días desde el último partido y partidos en los 14 días previos
            if fechas_eq and inicio is not None:
                for lado, eq in (("local", r.home), ("visita", r.away)):
                    d_, c_ = descanso(fechas_eq.get(to_es.get(eq, eq), []), inicio)
                    if d_ is not None:
                        row[f"desc_{lado}"], row[f"carga14_{lado}"] = d_, c_
            lines = {"amarillas": stat_line(p, "amarillas", getattr(mm, "yellow_lines", None)),
                     "faltas": stat_line(p, "faltas", getattr(mm, "foul_lines", None))}
            row.update(ama_linea=lines["amarillas"][0], ama_mas=lines["amarillas"][1],
                       fal_linea=lines["faltas"][0], fal_mas=lines["faltas"][1])
            mis_notas = notas.get(row["clave"], [])
            if mis_notas:
                hum, regs = apply_notes(mis_notas, aj, p, lines)
                row.update(hum)
                for rg in regs:
                    registro_hum.append({"fecha_registro": now, "liga": code, "fecha_partido": row["fecha"],
                                         "local": r.home, "visitante": r.away, "fuente": fuente, **rg})
            else:
                row["hum_notas"] = 0
            form.append({k: row[k] for k in ("clave", "id", "liga", "fecha", "hora", "local", "visitante", "fuente",
                                             "p_local_aj", "p_empate_aj", "p_visita_aj", "over_2_5",
                                             "ama_linea", "ama_mas")})
            # escenarios con la probabilidad final de cada resultado, de menos a más probable
            idx = {"Gana local": 0, "Empate": 1, "Gana visitante": 2}
            esc = sorted(p["escenarios"], key=lambda e: aj[idx[e["escenario"]]])
            for k, e in enumerate(esc, 1):
                row[f"esc{k}_resultado"] = e["escenario"]
                row[f"esc{k}_marcador"] = e["marcador"]
                row[f"esc{k}_prob"] = aj[idx[e["escenario"]]]
                row[f"esc{k}_prob_marcador"] = e["prob_marcador"]
            # faltas: solo análisis interno (registro); no se publican en el dashboard
            # perfil del partido (3-dic-2026): estilo de ambos equipos y rasgos de la liga; solo contexto
            try:
                pf = PERF.perfil(code, to_es.get(r.home, r.home), to_es.get(r.away, r.away), row["local"],
                                 row["visitante"], DATA_DIR)
            except Exception as e:  # nunca frena la exportación
                pf = None
                print(f"  (perfil no disponible: {e})")
            if pf:
                row["perfil_texto"] = pf["texto"]
                row["perfil_liga"] = ", ".join(pf["liga"])
                for lado in ("local", "visita"):
                    for k in ("posesion", "pases", "prec_pase", "pct_largos", "centros", "tiros", "corners",
                              "faltas", "amarillas", "estilo"):
                        row[f"pf_{k}_{lado}"] = (pf[lado] or {}).get(k)
            sels = market_rows(mm, p, aj, odds if mkt else (None,) * 3, row["local"], row["visitante"], delta_recal)
            if solo_modelo:  # selección sin cuotas: el modelo es poco fiable entre selecciones, no se recomienda nada
                for s in sels:
                    s["recomendada"] = False
            # Alta confianza (3-dic-2026): una selección de 80–90 % por partido (confianza.py)
            ac = CONF.elegir(sels, code, solo_modelo)
            for s in sels:
                s["alta_confianza"] = s is ac
            if ac:
                row.update(alta_confianza=ac["mercado"], p_alta_confianza=ac["prob"], grupo_alta_confianza=ac["grupo"])
            partidos.append({k: (round(v, 4) if isinstance(v, float) else v) for k, v in row.items()
                             if k not in FALTAS_INTERNAS})
            for s in sels:
                mercados.append({"sel": f"{pid}|{s['codigo']}", "id": pid, "liga": nombre, "fecha": row["fecha"],
                                 "hora": row["hora"],
                                 "partido": f"{row['local']} – {row['visitante']}", "grupo": s["grupo"],
                                 "mercado": s["mercado"], "prob": round(s["prob"], 4), "base": round(s["base"], 4),
                                 "cuota_justa": round(1 / s["prob"], 2) if s["prob"] > 0 else None,
                                 "cuota": s["cuota"], "recomendada": s["recomendada"],
                                 "alta_confianza": s["alta_confianza"]})
            if st_j is not None:
                e_sot = p["tiros_puerta"]["exp"] if "tiros_puerta" in p else (p["xg"][0] * r_sot, p["xg"][1] * r_sot)
                for lado, team, pretty, eg, es, opp in ((0, r.home, row["local"], p["xg"][0], e_sot[0], e_sot[1]),
                                                        (1, r.away, row["visitante"], p["xg"][1], e_sot[1], e_sot[0])):
                    f_tit = J.FACTOR_TRAS_FIFA if (not cup and inicio is not None and
                                                   tras_fifa(fechas_eq.get(to_es.get(team, team), []), inicio, fechas_fifa)) else 1.0
                    for x in J.team_players(st_j, to_es.get(team, team), eg, es, es * r_sh, opp, liga=code,
                                            factor_titular=f_tit):
                        jr = {"jid": f"{pid}|{x['pid']}", "id": pid, "liga": nombre, "fecha": row["fecha"], "hora": row["hora"],
                              "partido": f"{row['local']} – {row['visitante']}", "equipo": pretty,
                              "lado": "Local" if lado == 0 else "Visitante", "jugador": x["jugador"],
                              "posicion": x["posicion"], "duda": bool(x["duda"]), "p_titular": x["p_titular"],
                              **{k: x.get(k) for k in ("tiros", "tiros_puerta", "p_tiro_puerta", "p_2_tiros_puerta",
                                                       "p_anota", "atajadas", "p_atajadas_mas_2_5", "p_atajadas_mas_3_5",
                                                       "p_2_tiros", "p_3_tiros")}}
                        jugadores.append({k: (round(v, 4) if isinstance(v, float) else v) for k, v in jr.items()})
                        registro_jug.append({"fecha_prediccion": now, "liga": code, "fecha_partido": row["fecha"],
                                             "local": r.home, "visitante": r.away, "equipo": team,
                                             "equipo_es": to_es.get(team, team), "pid": x["pid"], "jugador": x["jugador"],
                                             "posicion": x["posicion"], "duda": x["duda"], "p_titular": x["p_titular"],
                                             **{k: x.get(k) for k in ("tiros", "tiros_puerta", "p_tiro_puerta", "p_anota",
                                                                      "atajadas", "p_atajadas_mas_2_5", "p_2_tiros",
                                                                      "p_3_tiros")}})
                        # selecciones por jugador para "Arma tu lista" (si es titular)
                        nm = x["jugador"]
                        opts = ([("anota", f"{nm} anota (si es titular)", x["p_anota"]),
                                 ("sot1", f"{nm}: 1 o más tiros a puerta (si es titular)", x["p_tiro_puerta"]),
                                 ("sot2", f"{nm}: 2 o más tiros a puerta (si es titular)", x["p_2_tiros_puerta"]),
                                 # 30-nov-2026: tiros totales (binomial negativa, ver jugadores.ESCALA_TIROS)
                                 ("sh2", f"{nm}: 2 o más tiros (si es titular)", x["p_2_tiros"]),
                                 ("sh3", f"{nm}: 3 o más tiros (si es titular)", x["p_3_tiros"])]
                                if x["posicion"] != "Portero" else
                                [("sv_mas:2.5", f"{nm}: más de 2.5 atajadas (si es titular)", x["p_atajadas_mas_2_5"]),
                                 ("sv_menos:2.5", f"{nm}: menos de 2.5 atajadas (si es titular)", 1 - x["p_atajadas_mas_2_5"]),
                                 ("sv_mas:3.5", f"{nm}: más de 3.5 atajadas (si es titular)", x["p_atajadas_mas_3_5"])])
                        for cod, txt, pr in opts:
                            mercados.append({"sel": f"{pid}|j:{x['pid']}:{cod}", "id": pid, "liga": nombre,
                                             "fecha": row["fecha"], "hora": row["hora"],
                                             "partido": f"{row['local']} – {row['visitante']}", "grupo": "Jugadores",
                                             "mercado": txt, "prob": round(float(pr), 4), "base": None,
                                             "cuota_justa": round(1 / pr, 2) if pr > 0 else None, "cuota": None,
                                             "recomendada": False, "alta_confianza": False})
            rec = next((s for s in sels if s["recomendada"]), None)
            tot = lambda k: sum(p[k]["exp"]) if k in p else None
            registro.append({
                "fecha_prediccion": now, "version_modelo": MODEL_VERSION, "liga": code,
                "inicio": inicio.strftime("%Y-%m-%dT%H:%M") if inicio is not None else None,
                "horizonte_min": round(horizonte) if horizonte is not None else None,
                "datos_hasta": df.date.max().strftime("%Y-%m-%d"),
                "fecha_partido": row["fecha"], "local": r.home, "visitante": r.away,
                "p_modelo_l": p["final"][0], "p_modelo_e": p["final"][1], "p_modelo_v": p["final"][2],
                "p_final_l": aj[0], "p_final_e": aj[1], "p_final_v": aj[2], "fuente": fuente,
                "xg_l": p["xg"][0], "xg_v": p["xg"][1], "over_2_5": p["over_2.5"], "btts": p["btts"],
                "cuota_l": odds[0], "cuota_e": odds[1], "cuota_v": odds[2],
                "rec_codigo": rec["codigo"] if rec else None, "rec_mercado": rec["mercado"] if rec else None,
                "rec_prob": rec["prob"] if rec else None, "rec_base": rec["base"] if rec else None,
                "ac_codigo": ac["codigo"] if ac else None, "ac_mercado": ac["mercado"] if ac else None,
                "ac_prob": ac["prob"] if ac else None, "ac_base": ac["base"] if ac else None,
                "tap_e": tot("tiros_puerta"), "cor_e": tot("corners"), "fal_e": tot("faltas"),
                "ama_e": tot("amarillas"), "g1t_e": sum(m["xg_1t"]) if m else None,
                "arbitro": arbitro, "arbitro_faltas": ref_info["factor"] if ref_info else None,
                "clasico": clasico, "nec_local": nec_h, "nec_visita": nec_a,
                **({"p_sin_noticias_l": sin_not[0], "p_sin_noticias_e": sin_not[1], "p_sin_noticias_v": sin_not[2],
                    "p_con_noticias_l": con_not[0], "p_con_noticias_e": con_not[1], "p_con_noticias_v": con_not[2]}
                   if sin_not else {}),
            })
            for rank, (sc, pr) in enumerate(p["marcadores"], 1):
                marcadores.append({"partido": pid, "orden": rank, "marcador": sc, "prob": round(pr, 4)})
        print(f"{code}: {n} partidos ({jornada})")
        bt = DATA_DIR / f"{code}_backtest.json"
        if bt.exists():
            b = json.loads(bt.read_text(encoding="utf-8"))
            fiab.append({"liga": nombre, "rps_base": b["rps_base"], "rps_modelo": b["rps_modelo"],
                         "rps_mercado": b.get("rps_mercado"), "partidos": b["partidos"], "fecha": b.get("fecha")})

    if registro_jug and not a.no_registro:
        rp = DATA_DIR / REGISTRO_JUGADORES
        new = pd.DataFrame(registro_jug)
        if rp.exists():
            new = pd.concat([pd.read_csv(rp), new], ignore_index=True)
        new.to_csv(rp, index=False)
    # siguiente partido fuera de la liga de cada equipo (contexto de rotaciones; no cambia probabilidades)
    try:
        print(f"{compromisos.anotar(partidos)} equipos con un partido de otra competición en los 7 días siguientes")
    except Exception as e:
        print(f"(sin calendario de otras competiciones: {e})")
    for name, data in (("partidos.json", partidos), ("marcadores.json", marcadores), ("fiabilidad.json", fiab),
                       ("mercados.json", mercados), ("jugadores.json", jugadores)):
        compact = name == "mercados.json"  # ~40 filas por partido
        (out / name).write_text(json.dumps(data, ensure_ascii=False, indent=None if compact else 1,
                                           separators=(",", ":") if compact else None), encoding="utf-8")
    import partes  # mercados en partes < 1 MB para el artefacto (19-nov-2026)
    partes.escribir_partes("mercados", mercados, out, clave="id")
    # lista de partidos para el Cuaderno del analista (la sube la tarea programada)
    (out / "partidos_form.json").write_text(json.dumps(
        {"actualizado": now, "partidos": [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in f.items()}
                                          for f in form]}, ensure_ascii=False), encoding="utf-8")
    if registro_hum and not a.no_registro:
        # una fila por versión de cada nota: la primera vez que se vio esa versión (antes del partido)
        rp = DATA_DIR / REGISTRO_ANALISTA
        new = pd.DataFrame(registro_hum)
        if rp.exists():
            old = pd.read_csv(rp)
            seen = set(zip(old.nota_id.astype(str), old.editada.astype(str)))
            new = new[[(str(i), str(e)) not in seen for i, e in zip(new.nota_id, new.editada)]]
            new = pd.concat([old, new], ignore_index=True)
        new.to_csv(rp, index=False)
        print(f"{len(registro_hum)} notas del analista aplicadas -> {rp}")
    if registro and not a.no_registro:
        reg_path = DATA_DIR / "registro_pronosticos.csv"
        new = pd.DataFrame(registro)
        if reg_path.exists():  # reescribir entero: las columnas nuevas no rompen las filas viejas
            new = pd.concat([pd.read_csv(reg_path), new], ignore_index=True)
        new.to_csv(reg_path, index=False)
        print(f"{len(registro)} pronósticos añadidos a {reg_path}")
    print(f"Listo: {len(partidos)} partidos -> {out.resolve()}")


if __name__ == "__main__":
    main()
