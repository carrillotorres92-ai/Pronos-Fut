#!/usr/bin/env python3
"""Importancia del partido para cada equipo, por simulación del resto de la fase regular.

Antes de cada fecha se simula miles de veces lo que falta de la temporada (o del torneo, o de
la fase de liga) con probabilidades Elo y la tabla real hasta ese día. Para cada partido de la
fecha se compara, dentro de las mismas simulaciones, cómo cambia la probabilidad del equipo
de alcanzar cada objetivo si gana frente a si pierde:

    importancia = Σ_objetivos peso · [P(objetivo | gana) − P(objetivo | pierde)]

Objetivos por liga (OBJETIVOS): título, puestos continentales, salvarse del descenso; en la
Liga MX liguilla directa (top 6) y play-in (top 10) de cada torneo; en la MLS playoffs
directos (top 7) y wild card (top 9) de cada conferencia; en la Champions top 8 y top 24 de
la fase de liga. 0 = el resultado no cambia nada; 1 = el partido decide un objetivo de
peso 1 por completo.

Solo se usa información previa al partido: tabla con resultados anteriores y Elo con los
partidos anteriores (los parámetros que pasan diferencia de Elo a 1X2 se ajustan una vez con
toda la liga; solo calibran la escala). El calendario restante es el real (temporadas
cerradas) o el de fixtures más los cruces que faltan (temporada en curso).

Ejemplo:
    python scripts/importancia.py --league E0            # resumen de la temporada en curso
"""
from __future__ import annotations

import argparse
import itertools

import numpy as np
import pandas as pd

from fd_common import DATA_DIR, load_league, played
from models import Elo

# ("top", b, peso): terminar entre los b primeros; ("salva", k, peso): no quedar entre los k últimos
OBJETIVOS = {
    "E0": [("top", 1, 1.0), ("top", 4, 0.7), ("top", 7, 0.4), ("salva", 3, 1.0)],
    "SP1": [("top", 1, 1.0), ("top", 4, 0.7), ("top", 7, 0.4), ("salva", 3, 1.0)],
    "I1": [("top", 1, 1.0), ("top", 4, 0.7), ("top", 7, 0.4), ("salva", 3, 1.0)],
    "D1": [("top", 1, 1.0), ("top", 4, 0.7), ("top", 7, 0.4), ("salva", 3, 0.5), ("salva", 2, 1.0)],
    "F1": [("top", 1, 1.0), ("top", 3, 0.7), ("top", 6, 0.4), ("salva", 3, 0.5), ("salva", 2, 1.0)],
    "N1": [("top", 1, 1.0), ("top", 2, 0.7), ("top", 6, 0.4), ("salva", 3, 0.5), ("salva", 2, 1.0)],
    "P1": [("top", 1, 1.0), ("top", 2, 0.7), ("top", 5, 0.4), ("salva", 3, 0.5), ("salva", 2, 1.0)],
    "SAU": [("top", 1, 1.0), ("top", 3, 0.7), ("salva", 3, 1.0)],
    "BRA": [("top", 1, 1.0), ("top", 4, 0.7), ("top", 6, 0.5), ("top", 12, 0.3), ("salva", 4, 1.0)],
    "MEX": [("top", 6, 0.6), ("top", 10, 1.0)],
    "USA": [("top", 7, 0.6), ("top", 9, 1.0)],          # por conferencia
    "UCL": [("top", 8, 0.6), ("top", 24, 1.0)],         # fase de liga (desde 2024-25)
    "UEL": [("top", 8, 0.6), ("top", 24, 1.0)],         # Europa League: fase de liga de 8 partidos
    "UECL": [("top", 8, 0.6), ("top", 24, 1.0)],        # Conference: fase de liga de 6 partidos (desde 2024-25)
}
# MLS: conferencia Este (el resto, Oeste)
ESTE = {"Atlanta Utd", "Charlotte", "Chicago Fire", "FC Cincinnati", "Columbus Crew", "DC United", "Inter Miami",
        "CF Montreal", "Nashville SC", "New England Revolution", "New York City", "New York Red Bulls", "Orlando City",
        "Philadelphia Union", "Toronto FC"}
PARTIDOS_FASE = {"MEX": 17, "USA": 34, "UCL": 8, "UEL": 8, "UECL": 6}       # por equipo; el resto: doble vuelta


def torneos(df: pd.DataFrame, code: str):
    """(nombre, partidos de la fase regular jugados, calendario completo de la fase) por torneo."""
    if code in ("UCL", "UEL", "UECL"):
        df = df[(df.league == code) & (df.season.astype(str) >= "2425")]
        grupos = df.groupby("season")
    elif code == "MEX":
        df = df.assign(_t=df.season.astype(str) + np.where(df.date.dt.month >= 7, " Apertura", " Clausura"))
        grupos = df.groupby("_t")
    else:
        grupos = df.groupby("season")
    for nombre, g in grupos:
        g = g.sort_values("date")
        teams = sorted(set(g.home) | set(g.away))
        tope = PARTIDOS_FASE.get(code, 2 * (len(teams) - 1))
        pj = dict.fromkeys(teams, 0)
        keep = []
        for i, r in g.iterrows():               # fase regular: hasta que cada equipo jugó su tope
            if pj[r.home] < tope and pj[r.away] < tope:
                keep.append(i)
                pj[r.home] += 1
                pj[r.away] += 1
        yield nombre, g.loc[keep], teams, tope


def completar(reg: pd.DataFrame, fixtures: pd.DataFrame | None, teams, tope, code) -> pd.DataFrame:
    """Calendario de la fase regular: lo jugado + fixtures de fase regular + cruces que faltan.

    Los fixtures cuentan solo mientras ambos equipos tengan partidos de fase regular por jugar
    (así los playoffs no entran). Lo que falta se rellena: doble vuelta o una vuelta (Liga MX)
    con las parejas pendientes; en la MLS y la fase de liga de la Champions, que no son todos
    contra todos, con emparejamientos al azar entre equipos con partidos pendientes."""
    cal = reg[["date", "home", "away", "hg", "ag"]].assign(relleno=False)
    pj = dict.fromkeys(teams, 0)
    for h, a in zip(cal.home, cal.away):
        pj[h] += 1
        pj[a] += 1
    if fixtures is not None and len(fixtures):
        keep = []
        for r in fixtures.sort_values("date").itertuples():
            if r.home in pj and r.away in pj and pj[r.home] < tope and pj[r.away] < tope:
                keep.append((r.date, r.home, r.away))
                pj[r.home] += 1
                pj[r.away] += 1
        cal = pd.concat([cal, pd.DataFrame(keep, columns=["date", "home", "away"]).assign(relleno=False)],
                        ignore_index=True)
    if all(v >= tope for v in pj.values()):
        return cal.sort_values("date").reset_index(drop=True)
    vistos = set(zip(cal.home, cal.away))
    ultimo = cal.date.max() + pd.Timedelta(days=7)
    rng = np.random.default_rng(0)
    extra = []
    if code == "MEX":                            # una vuelta: cada pareja una vez, localía al azar
        jug = {frozenset(p) for p in vistos}
        for a, b in itertools.combinations(teams, 2):
            if frozenset((a, b)) not in jug:
                h, v = (a, b) if rng.random() < 0.5 else (b, a)
                extra.append((ultimo, h, v))
    elif code in ("USA", "UCL", "UEL", "UECL"):                 # al azar entre equipos con partidos pendientes
        jug = {frozenset(p) for p in vistos}
        for _ in range(10 * len(teams) * tope):
            libres = [t for t in teams if pj[t] < tope]
            if len(libres) < 2:
                break
            a, b = rng.choice(libres, 2, replace=False)
            if frozenset((a, b)) in jug and rng.random() < 0.9:
                continue                         # evita repetir rival si se puede
            extra.append((ultimo, a, b))
            jug.add(frozenset((a, b)))
            pj[a] += 1
            pj[b] += 1
    else:                                        # doble vuelta: cada pareja en cada cancha
        extra = [(ultimo, a, b) for a, b in itertools.permutations(teams, 2) if (a, b) not in vistos]
    cal = pd.concat([cal, pd.DataFrame(extra, columns=["date", "home", "away"]).assign(relleno=True)], ignore_index=True)
    return cal.sort_values("date").reset_index(drop=True)


class EloSnap:
    """Elo recorrido en orden con fotos de los ratings antes de cada fecha."""

    def __init__(self, hist: pd.DataFrame):
        self.e = Elo().fit(hist)                 # parámetros del logit ordenado (escala)
        h = hist.dropna(subset=["hg", "ag"]).sort_values("date")
        self.h, self.i, self.r, self.season = h, 0, {}, None
        s0 = h.season.iloc[0]
        self.founders = set(h.loc[h.season == s0, "home"]) | set(h.loc[h.season == s0, "away"])

    def hasta(self, d):
        e, h = self.e, self.h
        while self.i < len(h) and h.date.iloc[self.i] < d:
            row = h.iloc[self.i]
            if self.season is not None and row.season != self.season and self.r:
                m = np.mean(list(self.r.values()))
                self.r = {t: v + e.regress * (m - v) for t, v in self.r.items()}
            self.season = row.season
            init = 1500.0 if row.home in self.founders else e.new_team
            rh = self.r.setdefault(row.home, init)
            ra = self.r.setdefault(row.away, 1500.0 if row.away in self.founders else e.new_team)
            dd = rh + e.hfa - ra
            res = 1.0 if row.hg > row.ag else 0.5 if row.hg == row.ag else 0.0
            delta = e.k * e._gmult(int(row.hg - row.ag)) * (res - 1 / (1 + 10 ** (-dd / 400)))
            self.r[row.home], self.r[row.away] = rh + delta, ra - delta
            self.i += 1
        return self

    def probs(self, home, away):
        e = self.e
        d = (self.r.get(home, e.new_team) + e.hfa - self.r.get(away, e.new_team)) / 100.0
        sig = lambda z: 1 / (1 + np.exp(-z))
        pa = sig(e.c1 - e.beta * d)
        ph = 1 - sig(e.c2 - e.beta * d)
        return ph, 1 - ph - pa, pa


def simular_fecha(cal, d, teams, objetivos, elo, grupos, n_sims, rng):
    """Importancia de cada equipo en los partidos del día d (calendario `cal`)."""
    idx = {t: i for i, t in enumerate(teams)}
    T = len(teams)
    prev = cal[(cal.date < d) & cal.hg.notna()]
    pts0, gd0 = np.zeros(T), np.zeros(T)
    for r in prev.itertuples():
        h, a = idx[r.home], idx[r.away]
        pts0[h] += 3 if r.hg > r.ag else 1 if r.hg == r.ag else 0
        pts0[a] += 3 if r.ag > r.hg else 1 if r.hg == r.ag else 0
        gd0[h] += r.hg - r.ag
        gd0[a] += r.ag - r.hg
    rest = cal[cal.date >= d]          # lo que falta (en temporadas cerradas, sin mirar resultados)
    if rest.empty:
        return {}
    P = np.array([elo.probs(h, a) for h, a in zip(rest.home, rest.away)])
    U = rng.random((n_sims, len(rest)))
    o = np.where(U < P[:, 0], 0, np.where(U < P[:, 0] + P[:, 1], 1, 2))       # 0 local, 1 empate, 2 visita
    hp, ap = np.choose(o, [3, 1, 0]), np.choose(o, [0, 1, 3])
    Ih = np.zeros((len(rest), T))
    Ia = np.zeros((len(rest), T))
    Ih[np.arange(len(rest)), [idx[t] for t in rest.home]] = 1
    Ia[np.arange(len(rest)), [idx[t] for t in rest.away]] = 1
    pts = pts0 + hp @ Ih + ap @ Ia + gd0 * 1e-3 + rng.random((n_sims, T)) * 1e-4
    logro = {}                                   # (objetivo) -> matriz (sims, equipos) bool
    for g in grupos:
        cols = np.array([idx[t] for t in g if t in idx])
        rank = np.empty((n_sims, len(cols)), int)
        rank[np.arange(n_sims)[:, None], np.argsort(-pts[:, cols], 1)] = np.arange(len(cols))
        for kind, b, w in objetivos:
            lim = b if kind == "top" else len(cols) - b
            if 0 < lim < len(cols):
                m = logro.setdefault((kind, b, w), np.zeros((n_sims, T), bool))
                m[:, cols] = rank < lim
    out = {}
    hoy = rest.date == d
    for j in np.where(hoy.to_numpy())[0]:
        r = rest.iloc[j]
        gh, ga = o[:, j] == 0, o[:, j] == 2
        if gh.sum() < 30 or ga.sum() < 30:
            continue
        for team, gana, pierde in ((r.home, gh, ga), (r.away, ga, gh)):
            t = idx[team]
            out[(r.home, r.away, team)] = float(sum(w * max(m[gana, t].mean() - m[pierde, t].mean(), 0)
                                                    for (kind, b, w), m in logro.items()))
    return out


def importancia_liga(code: str, n_sims: int = 2000, desde=None, seed=0) -> pd.DataFrame:
    """Una fila por partido de fase regular (jugado o por jugar): imp_h, imp_a."""
    code = code.upper()
    df = load_league(code)
    hist = played(df).sort_values("date")
    if code in ("UCL", "UEL", "UECL"):
        fx_path = DATA_DIR / f"{code}_fixtures.csv"
    else:
        hist = hist[hist.league == code] if "league" in hist and (hist.league == code).any() else hist
        fx_path = DATA_DIR / f"{code}_fixtures.csv"
    fixtures = pd.read_csv(fx_path, parse_dates=["date"]) if fx_path.exists() else None
    elo = EloSnap(played(df) if code in ("UCL", "UEL", "UECL") else hist)
    rng = np.random.default_rng(seed)
    filas = []
    ultimo = max(t[0] for t in torneos(hist, code))
    for nombre, reg, teams, tope in torneos(hist, code):
        cal = completar(reg, fixtures if nombre == ultimo else None, teams, tope, code)
        teams = sorted(set(cal.home) | set(cal.away))
        grupos = [sorted(ESTE & set(teams)), sorted(set(teams) - ESTE)] if code == "USA" else [teams]
        for d in sorted(cal.date[~cal.relleno].unique()):
            d = pd.Timestamp(d)
            if desde is not None and d < pd.Timestamp(desde):
                continue
            imp = simular_fecha(cal, d, teams, OBJETIVOS[code], elo.hasta(d), grupos, n_sims, rng)
            for r in cal[(cal.date == d) & ~cal.relleno].itertuples():
                filas.append({"date": d, "home": r.home, "away": r.away, "torneo": nombre,
                              "imp_h": imp.get((r.home, r.away, r.home), np.nan),
                              "imp_a": imp.get((r.home, r.away, r.away), np.nan)})
    return pd.DataFrame(filas)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--league", required=True)
    ap.add_argument("--sims", type=int, default=2000)
    ap.add_argument("--desde", help="solo fechas desde AAAA-MM-DD")
    ap.add_argument("--out", help="CSV de salida")
    a = ap.parse_args()
    I = importancia_liga(a.league, a.sims, a.desde)
    if a.out:
        I.to_csv(a.out, index=False)
    print(I.tail(15).round({"imp_h": 3, "imp_a": 3}).to_string(index=False))
    print(f"{len(I)} partidos · importancia media {np.nanmean(I[['imp_h', 'imp_a']].to_numpy()):.3f}")


if __name__ == "__main__":
    main()
