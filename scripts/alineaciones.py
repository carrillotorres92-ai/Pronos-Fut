#!/usr/bin/env python3
"""Alineaciones de ESPN e índices de alineación por equipo y partido.

ESPN publica en el resumen de cada partido los 18–23 jugadores de cada equipo con
titular / suplente, posición y sus estadísticas del partido (goles, asistencias, tiros a
puerta…). De ahí salen, para cada equipo y partido, usando solo partidos anteriores:

- peso ofensivo de cada jugador: su parte (con decaimiento temporal) de la producción del
  equipo, producción = goles + 0.7·asistencias + 0.2·tiros a puerta;
- regularidad de cada jugador: fracción de los últimos 10 partidos del equipo que fue titular;
- índices del partido (diferencia frente a lo habitual del equipo):
    d_ataque      peso ofensivo de los titulares − el de sus 10 partidos previos
    d_continuidad regularidad media de los titulares − la habitual
    d_defensa     lo mismo, solo portero y defensas
    portero_nuevo 1 si el portero titular no es el habitual

Variantes:
    "titulares"  los titulares reales del partido (se conocen ~60 min antes)
    "previa"     disponibilidad estimada antes de conocer la alineación: los titulares
                 habituales (regularidad ≥ 0.5) que no jugaron el partido anterior del
                 equipo se toman como bajas y se reemplazan por la media del resto

Uso:
    python scripts/alineaciones.py --league E0 SP1 MEX --years 2023 2026
"""
from __future__ import annotations

import argparse
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from espn import SLUGS, YEAR_URL
from fd_common import DATA_DIR

SUMMARY_URL = "https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/summary?event={eid}"
HEADERS = {"User-Agent": "Mozilla/5.0 futbol-predictor"}
W_AST, W_SOT = 0.7, 0.2
MAX_AGE_H = 12            # antigüedad máxima de la lista de partidos del año en curso
LINEUP_CACHE = "lineups2"   # v2: también tiros totales, atajadas, autogoles y cambios (subir al cambiar campos)
XI = 0.0019
N_REG = 10


def _get_json(url, timeout=30):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def event_ids(league: str, years, cache_root=DATA_DIR) -> pd.DataFrame:
    """id, fecha UTC y nombres ESPN de los partidos terminados de esos años."""
    slug = SLUGS[league.upper()]
    cache = cache_root / "espn_cache" / slug
    cache.mkdir(parents=True, exist_ok=True)
    rows = []
    now = pd.Timestamp.now()
    for y in years:
        p = cache / f"ids{y}.json"
        if p.exists() and (y < now.year or now.timestamp() - p.stat().st_mtime < MAX_AGE_H * 3600):
            cached = json.loads(p.read_text(encoding="utf-8"))
            if y < now.year or not cached or "ko" in cached[0]:   # cachés viejas sin hora: se renuevan
                rows += cached
                continue
        try:
            evs = _get_json(YEAR_URL.format(slug=slug, y=y), 60).get("events", [])
        except Exception as e:
            print(f"  (ESPN {slug} {y}: {e})")
            evs = []
        out = []
        for e in evs:
            try:
                c = e["competitions"][0]
                if not c["status"]["type"].get("completed"):
                    continue
                side = {t["homeAway"]: t for t in c["competitors"]}
                out.append({"eid": e["id"], "date": e["date"][:10], "ko": e["date"],
                            "home_es": side["home"]["team"]["displayName"],
                            "away_es": side["away"]["team"]["displayName"],
                            "hg": int(side["home"]["score"]), "ag": int(side["away"]["score"])})
            except (KeyError, IndexError, ValueError):
                continue
        p.write_text(json.dumps(out), encoding="utf-8")
        rows += out
    df = pd.DataFrame(rows, columns=["eid", "date", "ko", "home_es", "away_es", "hg", "ag"])
    df["date"] = pd.to_datetime(df["date"])
    return df.drop_duplicates("eid").reset_index(drop=True)


def _stat(p, name):
    for s in p.get("stats", []):
        if s.get("name") == name:
            try:
                return float(s.get("value") or 0)
            except (TypeError, ValueError):
                return 0.0
    return 0.0


def fetch_lineup(slug: str, eid: str, cache_dir: Path) -> list | None:
    """Jugadores de los dos equipos de un partido terminado (con caché por partido)."""
    p = cache_dir / f"{eid}.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    try:
        j = _get_json(SUMMARY_URL.format(slug=slug, eid=eid))
    except Exception:
        return None
    rows = []
    for r in j.get("rosters", []):
        team = r.get("team", {}).get("displayName")
        for pl in r.get("roster", []):
            a = pl.get("athlete", {})
            rows.append({"team_es": team, "side": r.get("homeAway"), "pid": str(a.get("id")),
                         "name": a.get("displayName"), "pos": (pl.get("position") or {}).get("abbreviation", ""),
                         "starter": bool(pl.get("starter")), "sub_in": bool(pl.get("subbedIn")),
                         "sub_out": bool(pl.get("subbedOut")),
                         "g": _stat(pl, "totalGoals"), "a": _stat(pl, "goalAssists"), "sot": _stat(pl, "shotsOnTarget"),
                         "sh": _stat(pl, "totalShots"), "sv": _stat(pl, "saves"), "og": _stat(pl, "ownGoals")})
    p.write_text(json.dumps(rows), encoding="utf-8")   # vacío también: ESPN no tiene alineación
    return rows


def load_lineups(league: str, years, cache_root=DATA_DIR, workers: int = 8) -> pd.DataFrame:
    """Una fila por jugador y partido: eid, date, team_es, side, pid, pos, starter, g, a, sot."""
    slug = SLUGS[league.upper()]
    cache = cache_root / "espn_cache" / slug / LINEUP_CACHE
    cache.mkdir(parents=True, exist_ok=True)
    ev = event_ids(league, years, cache_root)
    with ThreadPoolExecutor(workers) as ex:
        res = list(ex.map(lambda e: fetch_lineup(slug, e, cache), ev.eid))
    frames = [pd.DataFrame(r).assign(eid=e) for e, r in zip(ev.eid, res) if r]
    if not frames:
        return pd.DataFrame()
    L = pd.concat(frames, ignore_index=True).merge(ev, on="eid")
    return L


def _is_def(pos: str) -> bool:
    pos = (pos or "").upper()
    return pos == "G" or pos.startswith("CD") or pos in {"LB", "RB", "D", "SW", "LWB", "RWB"} or pos.startswith("D")


def team_indices(L: pd.DataFrame) -> pd.DataFrame:
    """Índices de alineación por (eid, team_es), con solo información anterior al partido.
    Columnas: d_ataque, d_continuidad, d_defensa, portero_nuevo (variante "titulares") y las
    mismas con sufijo _previa (variante sin conocer la alineación)."""
    out = []
    for team, g in L.groupby("team_es"):
        g = g.sort_values("date")
        matches = g.groupby("eid", sort=False).agg(date=("date", "first")).sort_values("date")
        hist = []        # [(date, {pid: (starter, played, prod)}, team_prod)]
        prev_ataque, prev_cont, prev_def = [], [], []
        for eid, m in matches.iterrows():
            rows = g[g.eid == eid]
            if len(hist) >= 5:
                ref = m.date
                w = np.array([np.exp(-XI * (ref - d).days) for d, _, _ in hist])
                tot = sum(wi * tp for wi, (_, _, tp) in zip(w, hist)) or 1e-9
                prod, starts = {}, {}
                for wi, (_, pl, _) in zip(w, hist):
                    for pid, (st, played, pr) in pl.items():
                        prod[pid] = prod.get(pid, 0.0) + wi * pr
                for _, pl, _ in hist[-N_REG:]:
                    for pid, (st, played, pr) in pl.items():
                        starts[pid] = starts.get(pid, 0) + int(st)
                share = {k: v / tot for k, v in prod.items()}
                nreg = min(N_REG, len(hist))
                reg = {k: v / nreg for k, v in starts.items()}
                pos = dict(zip(rows.pid, rows.pos))
                last_played = {pid for pid, (st, played, pr) in hist[-1][1].items() if played}

                def idx(starters, defs):
                    att = sum(share.get(p, 0.0) for p in starters)
                    cont = np.mean([reg.get(p, 0.0) for p in starters]) if starters else np.nan
                    dcont = np.mean([reg.get(p, 0.0) for p in defs]) if defs else np.nan
                    return att, cont, dcont

                st = list(rows[rows.starter].pid)
                if len(st) >= 10:
                    defs = [p for p in st if _is_def(pos.get(p, ""))]
                    att, cont, dcont = idx(st, defs)
                    # habitual: los mismos índices de los 10 partidos previos con sus titulares
                    base_att = np.mean(prev_ataque[-N_REG:]) if prev_ataque else att
                    base_cont = np.mean(prev_cont[-N_REG:]) if prev_cont else cont
                    base_def = np.nanmean(prev_def[-N_REG:]) if prev_def else dcont
                    gk = rows[rows.starter & (rows.pos == "G")].pid
                    gk_reg = reg.get(gk.iloc[0], 0.0) if len(gk) else np.nan
                    # previa: habituales (reg ≥ 0.5) que no jugaron el partido anterior = bajas
                    habituales = sorted(reg, key=lambda p: -reg[p])[:11]
                    bajas = [p for p in habituales if reg[p] >= 0.5 and p not in last_played]
                    disp = [p for p in habituales if p not in bajas]
                    att_pre = sum(share.get(p, 0.0) for p in disp) + len(bajas) * (
                        np.mean([share.get(p, 0.0) for p in disp]) if disp else 0) * 0.5
                    att_hab = sum(share.get(p, 0.0) for p in habituales)
                    out.append({"eid": eid, "team_es": team, "d_ataque": att - base_att,
                                "d_continuidad": cont - base_cont,
                                "d_defensa": dcont - base_def if pd.notna(dcont) and pd.notna(base_def) else 0.0,
                                "portero_nuevo": int(pd.notna(gk_reg) and gk_reg < 0.5),
                                "bajas_previa": len(bajas), "d_ataque_previa": att_pre - att_hab,
                                "titulares_ok": 1})
                    prev_ataque.append(att)
                    prev_cont.append(cont)
                    prev_def.append(dcont)
            pl = {r.pid: (r.starter, r.starter or r.sub_in, r.g + W_AST * r.a + W_SOT * r.sot) for r in rows.itertuples()}
            hist.append((m.date, pl, sum(v[2] for v in pl.values())))
    return pd.DataFrame(out)


# ---------------------------------------------------------------------------------------------
# Alineación confirmada (~60 min antes) → ajuste de los goles esperados (15-nov-2026).
# Prueba fuera de muestra (7 ligas: Premier, LaLiga, Serie A, Bundesliga, Ligue 1, Liga MX, MLS;
# entrena 1,540 partidos hasta mar-2026, prueba 1,589 después; scratchpad recal/alin_test.py):
#   log λ_local  += A_PROPIO·d_ataque_local + D_PROPIO·d_defensa_local + A_RIVAL·d_ataque_visita + D_RIVAL·d_defensa_visita
#   (y al revés para el visitante). Log loss del 1X2 del modelo −0.0026 por partido (IC95 −0.0051 a −0.0004).
# Con bajas estimadas antes de la alineación no hubo efecto (−0.0002, IC incluye 0): solo se usa la confirmada.
A_PROPIO, D_PROPIO, A_RIVAL, D_RIVAL = 0.224, 0.08, 0.087, -0.222
LIGAS_ALINEACION = ("E0", "SP1", "I1", "D1", "F1", "MEX", "USA")   # donde se probó
TOPE_FACTOR = 0.15   # el ajuste de cada λ queda entre −15% y +15%


def alineacion_confirmada(slug: str, eid: str) -> dict | None:
    """Titulares anunciados de un partido por jugar (resumen de ESPN, sin caché): {"home"/"away":
    {"team": nombre ESPN, "titulares": [(pid, pos), ...]}}; None si aún no hay 10–11 titulares por lado."""
    try:
        j = _get_json(SUMMARY_URL.format(slug=slug, eid=eid))
    except Exception:
        return None
    out = {}
    for r in j.get("rosters", []):
        st = [(str(pl.get("athlete", {}).get("id")), (pl.get("position") or {}).get("abbreviation", ""))
              for pl in r.get("roster", []) if pl.get("starter")]
        out[r.get("homeAway")] = {"team": r.get("team", {}).get("displayName"), "titulares": st}
    if set(out) != {"home", "away"} or any(not 10 <= len(v["titulares"]) <= 11 for v in out.values()):
        return None
    return out


def indices_partido(L: pd.DataFrame, team: str, titulares, fecha) -> dict | None:
    """d_ataque y d_defensa de un equipo con sus titulares confirmados, calculados igual que en
    team_indices (solo con sus partidos anteriores a `fecha`). None si el equipo tiene menos de 5."""
    g = L[(L.team_es == team) & (pd.to_datetime(L.date) < pd.Timestamp(fecha))]
    if g.eid.nunique() < 5:
        return None
    nuevo = pd.DataFrame([{"team_es": team, "side": "", "pid": pid, "name": "", "pos": pos, "starter": True,
                           "sub_in": False, "sub_out": False, "g": 0.0, "a": 0.0, "sot": 0.0, "sh": 0.0, "sv": 0.0,
                           "og": 0.0, "eid": "__nuevo__", "date": pd.Timestamp(fecha)} for pid, pos in titulares])
    G = pd.concat([g.assign(date=pd.to_datetime(g.date)), nuevo], ignore_index=True)
    I = team_indices(G)
    r = I[I.eid == "__nuevo__"]
    if r.empty:
        return None
    return {"d_ataque": float(r.d_ataque.iloc[0]), "d_defensa": float(r.d_defensa.iloc[0])}


def factores_goles(ih: dict, ia: dict) -> tuple[float, float]:
    """Factores multiplicativos para los goles esperados (local, visitante) según las alineaciones."""
    lh = A_PROPIO * ih["d_ataque"] + D_PROPIO * ih["d_defensa"] + A_RIVAL * ia["d_ataque"] + D_RIVAL * ia["d_defensa"]
    la = A_PROPIO * ia["d_ataque"] + D_PROPIO * ia["d_defensa"] + A_RIVAL * ih["d_ataque"] + D_RIVAL * ih["d_defensa"]
    f = lambda x: float(np.clip(np.exp(x), 1 - TOPE_FACTOR, 1 + TOPE_FACTOR))
    return f(lh), f(la)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--league", nargs="+", required=True)
    ap.add_argument("--years", nargs=2, type=int, default=[2023, pd.Timestamp.now().year])
    a = ap.parse_args()
    for lg in a.league:
        L = load_lineups(lg, range(a.years[0], a.years[1] + 1))
        if L.empty:
            print(f"{lg}: sin alineaciones")
            continue
        n_ev = L.eid.nunique()
        ok = L.groupby(["eid", "team_es"]).starter.sum().ge(10).mean()
        print(f"{lg}: {n_ev} partidos con plantel, {ok:.0%} de equipos-partido con 10-11 titulares")


if __name__ == "__main__":
    main()
