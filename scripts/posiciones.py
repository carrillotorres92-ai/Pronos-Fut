#!/usr/bin/env python3
"""Tablas de posiciones para el dashboard (datos/dashboard/posiciones.json).

Fuente: la clasificación oficial de ESPN de cada liga (con conferencias, zonas y sanciones de
puntos), más la racha de los últimos 5 partidos de cada equipo en esa competición, calculada con
nuestros datos. Las copas por eliminación (Copa del Rey, Carabao Cup) no tienen tabla.
Los nombres se pasan al que muestra el dashboard (mismos que en escudos y pronósticos).

    python scripts/posiciones.py
"""
from __future__ import annotations

import json
import urllib.request

import pandas as pd

from dashboard_export import NOMBRES
from espn import SLUGS, _sim, names_to_fd
from europa import COPAS_POOL
from fd_common import DATA_DIR, league_name, load_league
from logos import fd_teams, names_map

URL = "https://site.api.espn.com/apis/v2/sports/soccer/{slug}/standings"
HEADERS = {"User-Agent": "Mozilla/5.0 futbol-predictor"}
LIGAS = ["SP1", "E0", "I1", "D1", "F1", "N1", "P1", "T1", "AUT", "B1", "UCL", "UEL", "UECL", "MEX", "USA", "BRA", "ARG", "SAU", "UNL", "D2", "NOR", "G1", "DNK", "E1", "E2", "E3", "SP2", "N2"]  # UNL desde 15-nov-2026; T1, AUT, B1, BRA y ARG desde 22-nov-2026
NOMBRE_LIGA = {"SP1": "LaLiga", "E0": "Premier League", "I1": "Serie A", "D1": "Bundesliga", "F1": "Ligue 1",
               "N1": "Eredivisie", "P1": "Primeira Liga", "UCL": "Champions League", "UEL": "Europa League", "UECL": "Conference League", "MEX": "Liga MX",
               "BRA": "Brasileirão", "ARG": "Liga Profesional Argentina", "USA": "MLS", "SAU": "Saudi Pro League", "T1": "Superliga de Turquía", "AUT": "Bundesliga de Austria", "G1": "Superliga de Grecia", "DNK": "Superliga de Dinamarca", "E1": "Championship", "E2": "League One", "E3": "League Two", "B1": "Primera División de Bélgica",
               "D2": "2. Bundesliga", "NOR": "Eliteserien", "SP2": "Segunda División", "N2": "Eerste Divisie"}
GRUPOS = {"Eastern Conference": "Conferencia Este", "Western Conference": "Conferencia Oeste",
          "Group A": "Zona A", "Group B": "Zona B", "League Phase": "Fase de liga"}
# zonas de la tabla (nota de ESPN) en español; se busca la primera palabra clave que aparezca
ZONAS = [("relegated", "Descendido"), ("eliminated", "Eliminado"), ("relegation playoff", "Promoción por la permanencia"), ("relegation", "Descenso"),
         ("champions league qualifying", "Previa de Champions"), ("champions league", "Champions League"),
         ("europa league", "Europa League"), ("conference league", "Conference League"),
         ("round of 16", "Octavos de final"), ("knockout", "Play-off de eliminatoria"),
         ("mls cup playoffs - round one", "Playoffs (primera ronda)"), ("wild card", "Playoffs (comodín)"),
         ("playoff", "Playoffs"), ("libertadores", "Copa Libertadores"), ("sudamericana", "Copa Sudamericana"),
         ("afc champions league elite", "AFC Champions League Elite"), ("afc champions league two", "AFC Champions League Two"),
         ("liguilla", "Liguilla"), ("play-in", "Play-in")]


def _get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=30) as r:
        return json.loads(r.read())


def zona(note: dict | None) -> tuple[str, str]:
    if not note:
        return "", ""
    d = str(note.get("description", ""))
    es = next((v for k, v in ZONAS if k in d.lower()), d)
    return es, note.get("color") or ""


def forma(df: pd.DataFrame, team: str, n: int = 5) -> str:
    """Últimos n resultados del equipo, el más reciente al final: G, E, P."""
    g = df[(df.home == team) | (df.away == team)].sort_values("date").tail(n)
    out = []
    for r in g.itertuples():
        a, b = (r.hg, r.ag) if r.home == team else (r.ag, r.hg)
        out.append("G" if a > b else "E" if a == b else "P")
    return "".join(out)


# Liga de Naciones UEFA: ESPN solo pone la nota de zona en algunos grupos y la escribe para todas las
# ligas a la vez ("A: Qualifies for QFs; B-D: Promotion"), así que la zona se arma por liga (A–D) y puesto.
UNL_ZONAS = {
    "A": {1: ("Cuartos de final", "#81D6AC"), 2: ("Cuartos de final", "#81D6AC"),
          3: ("Play-off de descenso", "#FEB4B5"), 4: ("Desciende a la Liga B", "#FF7F84")},
    "B": {1: ("Asciende a la Liga A", "#81D6AC"), 2: ("Play-off de ascenso", "#B5E7CE"),
          3: ("Play-off de descenso", "#FEB4B5"), 4: ("Desciende a la Liga C", "#FF7F84")},
    "C": {1: ("Asciende a la Liga B", "#81D6AC"), 2: ("Play-off de ascenso", "#B5E7CE"),
          4: ("Descenso o play-off de descenso", "#FF7F84")},
    "D": {1: ("Asciende a la Liga C", "#81D6AC"), 2: ("Play-off de ascenso", "#B5E7CE")},
}


def tabla_unl() -> list[dict]:
    """Fase de liga de la Liga de Naciones UEFA: 14 grupos (A1–D2) con la clasificación de ESPN. Los
    nombres de ESPN son los mismos de nuestros datos y se pasan al español con NOMBRES."""
    d = _get(URL.format(slug=SLUGS["UNL"]))
    df = load_league("UNL").dropna(subset=["hg", "ag"])
    df = df[(df.league == "UNL") & (df.date >= df.date.max() - pd.Timedelta(days=200))]
    rows = []
    for gr in d.get("children") or []:
        entries = gr.get("standings", {}).get("entries", [])
        g = str(gr.get("name", "")).replace("Group ", "").strip()  # "A1"
        if not entries or len(g) < 2:
            continue
        liga_l, num_g = g[0], g[1:]
        for e in entries:
            st = {s["name"]: s.get("value") for s in e.get("stats", [])}
            num = lambda k: int(st[k]) if st.get(k) is not None else None
            en = e["team"]["displayName"]
            z, color = UNL_ZONAS.get(liga_l, {}).get(num("rank"), ("", ""))
            rows.append({"liga": "Liga de Naciones UEFA", "grupo": f"Liga {liga_l} · Grupo {num_g}", "pos": num("rank"),
                         "equipo": NOMBRES.get(en, en), "pj": num("gamesPlayed"), "g": num("wins"), "e": num("ties"),
                         "p": num("losses"), "gf": num("pointsFor"), "gc": num("pointsAgainst"),
                         "dg": num("pointDifferential"), "pts": num("points"), "forma": forma(df, en),
                         "zona": z, "zona_color": color})
    rows.sort(key=lambda r: (r["grupo"], r["pos"] if r["pos"] is not None else 999))
    for r in rows:
        r["clave"] = f'{r["liga"]}|{r["grupo"]}|{r["equipo"]}'
    return rows


def tabla(code: str) -> list[dict]:
    if code == "UNL":
        return tabla_unl()
    d = _get(URL.format(slug=SLUGS[code]))
    grupos = d.get("children") or []
    df = load_league(code).dropna(subset=["hg", "ag"])
    if code in ("UCL", "UEL", "UECL"):
        df = df[df.league == code]
    df = df[df.date >= df.date.max() - pd.Timedelta(days=200)]
    if code in ("UCL", "UEL", "UECL"):  # los equipos de Champions y Conference llevan el nombre de su liga doméstica, como en los pronósticos
        mapa = {**names_map(code), **names_to_fd(COPAS_POOL[code][0], DATA_DIR)}
        cands = set(df.home) | set(df.away)
    else:
        mapa, cands = names_map(code), fd_teams(code)
    rows = []
    for gr in grupos:
        entries = gr.get("standings", {}).get("entries", [])
        if not entries:
            continue
        nombre_g = GRUPOS.get(gr.get("name", ""), "") if len(grupos) > 1 or gr.get("name") in GRUPOS else ""
        for e in entries:
            st = {s["name"]: s.get("value") for s in e.get("stats", [])}
            es = e["team"]["displayName"]
            fd = mapa.get(es)
            if fd is None:
                best = max(cands, key=lambda c: _sim(c, es), default=None)
                fd = best if best is not None and _sim(best, es) >= 0.6 else es
            z, color = zona(e.get("note"))
            num = lambda k: int(st[k]) if st.get(k) is not None else None
            rows.append({"liga": NOMBRE_LIGA[code], "grupo": nombre_g, "pos": num("rank"),
                         "equipo": NOMBRES.get(fd, fd), "pj": num("gamesPlayed"), "g": num("wins"), "e": num("ties"),
                         "p": num("losses"), "gf": num("pointsFor"), "gc": num("pointsAgainst"),
                         "dg": num("pointDifferential"), "pts": num("points"), "forma": forma(df, fd),
                         "zona": z, "zona_color": color})
    rows.sort(key=lambda r: (r["grupo"], r["pos"] if r["pos"] is not None else 999))
    for r in rows:
        r["clave"] = f'{r["liga"]}|{r["grupo"]}|{r["equipo"]}'
    return rows


def main():
    out, fallas = [], []
    for code in LIGAS:
        try:
            t = tabla(code)
            out += t
            print(f"{league_name(code)}: {len(t)} equipos")
        except Exception as e:
            fallas.append(code)
            print(f"{code}: sin tabla ({e})")
    dest = DATA_DIR / "dashboard" / "posiciones.json"
    if not out:
        raise SystemExit("ESPN no devolvió ninguna tabla; se conserva el archivo anterior")
    dest.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print(f"{len(out)} filas -> {dest}" + (f" (fallaron: {', '.join(fallas)})" if fallas else ""))


if __name__ == "__main__":
    main()
