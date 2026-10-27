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

from espn import ESPN_SLUGS, MAIN_SLUGS, enrich, euro_season, fetch_espn_league, learn_names, names_to_fd
from fd_common import data_path, fetch_league, played

POOL = ["E0", "SP1", "I1", "D1", "F1", "N1", "P1", "B1", "T1", "SC0", "G1", "AUT", "SWZ", "DNK", "NOR"]
CUPS = ["UCL", "UEL", "UECL"]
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


def build(n_seasons: int, data_dir) -> pd.DataFrame:
    frames = []
    for lg in POOL:
        try:
            d = played(_pool_league(lg, n_seasons, data_dir))
        except Exception as e:
            print(f"  (sin {lg}: {e})", file=sys.stderr)
            continue
        d["league"] = lg
        frames.append(d)
    to_fd = names_to_fd(POOL, data_dir)
    for cup in CUPS:
        try:
            c = fetch_espn_league(cup, n_seasons, data_dir)
        except Exception as e:
            print(f"  (sin {cup}: {e})", file=sys.stderr)
            continue
        c["home"] = c["home"].map(lambda x: to_fd.get(x, x))
        c["away"] = c["away"].map(lambda x: to_fd.get(x, x))
        frames.append(c)
    df = pd.concat(frames, ignore_index=True)
    df["season"] = df["date"].map(euro_season)
    keep = sorted(df["season"].unique())[-n_seasons:]
    df = df[df["season"].isin(keep)]
    return df.sort_values("date").reset_index(drop=True)


def cup_teams_without_league(df: pd.DataFrame, cup: str = "UCL") -> list[str]:
    """Equipos de la copa que no aparecen en ninguna liga doméstica del conjunto."""
    dom = df[~df.league.isin(CUPS)]
    domestic = set(dom.home) | set(dom.away)
    c = df[df.league == cup]
    return sorted((set(c.home) | set(c.away)) - domestic)
