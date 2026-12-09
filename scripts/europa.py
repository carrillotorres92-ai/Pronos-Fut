"""Conjunto europeo para pronosticar la Champions League.

Los equipos de Champions vienen de ligas distintas, que no comparten partidos entre sí.
Este módulo junta en un solo conjunto las ligas domésticas europeas (POOL) y todos los
partidos de Champions, Europa League y Conference League (ESPN). Los cruces europeos
conectan las ligas, así que un único modelo Dixon-Coles/Elo pone a todos los equipos en
la misma escala. Los equipos sin liga doméstica en POOL (p. ej. Slavia, Qarabag) solo
tienen sus partidos europeos: su pronóstico es más incierto.

Las filas conservan su competición en `league` (E0, SP1… o UCL/UEL/UECL) y la temporada
se normaliza a la europea ('2526') para que el Elo no se reinicie entre ligas.
"""
from __future__ import annotations

import sys
import time

import pandas as pd

from espn import ESPN_SLUGS, MAIN_SLUGS, _norm, enrich, euro_season, fetch_espn_league, learn_names, names_to_fd
from fd_common import data_path, fetch_league, played

POOL = ["E0", "SP1", "I1", "D1", "F1", "N1", "P1", "B1", "T1", "SC0", "G1", "AUT", "SWZ", "DNK", "NOR"]
CUPS = ["UCL", "UEL", "UECL"]
# copas que se pronostican con un conjunto propio: (ligas domésticas, competiciones de ESPN)
COPAS_POOL = {"UCL": (POOL, CUPS), "UEL": (POOL, CUPS), "UECL": (POOL, CUPS), "CDR": (["SP1", "SP2"], ["CDR"]),
              "CRB": (["E0", "E1", "E2", "E3"], ["CRB"]),
              # 9-dic-2026: Copa Italia, FA Cup y Copa de Escocia (equipos sin liga en el conjunto -> «Categoría inferior»)
              "CIT": (["I1", "I2"], ["CIT"]), "FAC": (["E0", "E1", "E2", "E3"], ["FAC"]), "SCC": (["SC0", "SC1", "SC2", "SC3"], ["SCC"])}  # Carabao Cup: solo los 92 clubes de la EFL
# En la Copa del Rey juegan cientos de equipos de Primera RFEF y categorías regionales sin
# datos de liga: todos los que no están en las ligas del conjunto se modelan como un solo
# equipo, "Categoría inferior", estimado con sus partidos de copa (un amateur sin historial
# no se puede valorar por separado). Los partidos entre dos de ellos no se pronostican.
# Selecciones (11-nov-2026): las Ligas de Naciones se pronostican con un conjunto de TODOS los partidos de
# selecciones de ESPN (amistosos, eliminatorias, Euro, Copa Oro, Mundial, Copa América y las propias Ligas de
# Naciones), así todas las selecciones quedan en la misma escala. Sin ligas domésticas (pool vacío).
SELECCIONES = ["UNL", "CNL", "AMI", "WCQE", "WCQC", "WCQS", "EUR", "EURQ", "ORO", "MUN", "CAM"]
COPAS_POOL.update({"UNL": ([], SELECCIONES), "CNL": ([], SELECCIONES)})
INFERIOR = "Categoría inferior"
CON_INFERIOR = {"CDR", "CIT", "FAC", "SCC"}


def a_inferior(df: pd.DataFrame, dom: set) -> pd.DataFrame:
    """Copia de `df` con los equipos fuera de `dom` renombrados como INFERIOR."""
    d = df.copy()
    d["home"] = d["home"].where(d["home"].isin(dom), INFERIOR)
    d["away"] = d["away"].where(d["away"].isin(dom), INFERIOR)
    return d


def equipos_liga(df: pd.DataFrame, code: str) -> set:
    """Equipos que aparecen en alguna liga doméstica del conjunto de la copa `code`."""
    dom = df[~df.league.isin(COPAS_POOL[code][1])]
    return set(dom.home) | set(dom.away)
FRESH_HOURS = 20  # una liga del POOL descargada hace menos se reutiliza


def _pool_league(lg: str, n_seasons: int, data_dir) -> pd.DataFrame:
    p = data_path(lg)
    if p.exists() and time.time() - p.stat().st_mtime < FRESH_HOURS * 3600:
        df = pd.read_csv(p, parse_dates=["date"])
    else:
        print(f"  descargando {lg} para el conjunto europeo…")
        df = fetch_league(lg, n_seasons)
        if lg in ESPN_SLUGS:
            df, _ = enrich(df, lg, data_dir)
        df.to_csv(p, index=False)
    if lg in MAIN_SLUGS:
        learn_names(df, lg, data_dir)  # nombres ESPN de sus equipos, para cruzar con las copas
    return df


def build(n_seasons: int, data_dir, pool=POOL, cups=CUPS) -> pd.DataFrame:
    frames = []
    for lg in pool:
        try:
            d = played(_pool_league(lg, n_seasons, data_dir))
        except Exception as e:
            print(f"  (sin {lg}: {e})", file=sys.stderr)
            continue
        d["league"] = lg
        frames.append(d)
    to_fd = names_to_fd(pool, data_dir)
    for cup in cups:
        try:
            c = fetch_espn_league(cup, n_seasons, data_dir)
        except Exception as e:
            print(f"  (sin {cup}: {e})", file=sys.stderr)
            continue
        c["home"] = c["home"].map(lambda x: to_fd.get(x, x))
        c["away"] = c["away"].map(lambda x: to_fd.get(x, x))
        frames.append(c)
    df = pd.concat(frames, ignore_index=True)
    df = unificar_nombres(df, cups)
    df["season"] = df["date"].map(euro_season)
    keep = sorted(df["season"].unique())[-n_seasons:]
    df = df[df["season"].isin(keep)]
    return df.sort_values("date").reset_index(drop=True)


PREFIJOS_NOMBRE = {"real"}  # además de las palabras que _norm ya ignora (fc, cd, cf, club…)


def unificar_nombres(df: pd.DataFrame, cups) -> pd.DataFrame:
    """Une nombres de copa que son el mismo club de liga con otra grafía (18-nov-2026): "Mirandés"/"Mirandes",
    "FC Cartagena"/"Cartagena", "Real Zaragoza"/"Zaragoza". names.json solo conoce los nombres ESPN de los
    equipos que están hoy en la liga, así que los descendidos o con acento distinto quedaban como otro equipo
    (en la Copa del Rey, como "Categoría inferior"). Solo se une si el nombre normalizado coincide (quitando
    "real") y el club de liga no jugó otro partido a ±2 días de ninguno de los de copa ("Betis CF" no es el Betis)."""
    es_copa = df.league.isin(cups)
    dom = df[~es_copa]
    equipos = set(dom.home) | set(dom.away)
    clave = lambda n: " ".join(t for t in _norm(n).split() if t not in PREFIJOS_NOMBRE)
    por_clave: dict[str, list[str]] = {}
    for t in equipos:
        por_clave.setdefault(clave(t), []).append(t)
    fechas = lambda t, d: d.date[(d.home == t) | (d.away == t)]
    alias = {}
    for t in (set(df.home[es_copa]) | set(df.away[es_copa])) - equipos:
        cand = por_clave.get(clave(t), [])
        if len(cand) != 1 or not clave(t):
            continue
        dc, dd = fechas(t, df[es_copa]), fechas(cand[0], df)
        if any((dd - x).abs().min() <= pd.Timedelta(days=2) for x in dc):
            continue
        alias[t] = cand[0]
    if alias:
        print("  nombres unificados: " + ", ".join(f"{a} → {b}" for a, b in sorted(alias.items())))
        df = df.assign(home=df.home.replace(alias), away=df.away.replace(alias))
    return df


def cup_teams_without_league(df: pd.DataFrame, cup: str = "UCL") -> list[str]:
    """Equipos de la copa que no aparecen en ninguna liga doméstica del conjunto."""
    dom = df[~df.league.isin(CUPS)]
    domestic = set(dom.home) | set(dom.away)
    c = df[df.league == cup]
    return sorted((set(c.home) | set(c.away)) - domestic)
