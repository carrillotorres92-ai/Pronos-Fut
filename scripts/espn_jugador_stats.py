#!/usr/bin/env python3
"""Estadísticas detalladas por jugador y partido del API core de ESPN (14-dic-2026).

El resumen de ESPN (site.api) trae por jugador solo goles, asistencias, tiros, tiros a puerta y atajadas. El API core
(sports.core.api.espn.com .../competitors/<equipo>/roster/<jugador>/statistics/0) trae además minutos, pases y su
precisión, pases que acaban en tiro, centros, balones largos, entradas, intercepciones, despejes, tiros bloqueados,
faltas, toques y datos de portero. Una petición por jugador y partido; se guarda en caché:
datos/espn_cache/<liga>/jug_stats/<evento>.json  →  {"<equipo>": {"<jugador>": {stat: valor}}}

Uso: python3 scripts/espn_jugador_stats.py <liga> [<evento> ...]   (sin eventos: los de lineups2 de la liga)
"""
from __future__ import annotations
import json, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
CACHE = RAIZ / "datos" / "espn_cache"
BASE = "https://sports.core.api.espn.com/v2/sports/soccer/leagues/{lg}/events/{e}/competitions/{e}"
HILOS = int(__import__("os").environ.get("HILOS", "8"))
GUARDAR = {"minutes", "starts", "subIns", "subOuts", "totalPasses", "accuratePasses", "shotAssists", "goalAssists",
           "totalGoals", "totalShots", "shotsOnTarget", "attemptsInBox", "totalCrosses", "accurateCrosses",
           "totalLongBalls", "accurateLongBalls", "totalThroughBalls", "accurateThroughBalls", "effectiveTackles",
           "totalTackles", "interceptions", "effectiveClearance", "totalClearance", "blockedShots", "foulsCommitted",
           "foulsSuffered", "yellowCards", "redCards", "offsides", "touches", "wonCorners", "saves", "shotsFaced",
           "goalsConceded", "ownGoals", "penaltyKickGoals", "penaltyKickShots", "secondAssists", "dnp", "handBalls"}


def _get(url, intentos=4):
    for i in range(intentos):
        try:
            with urllib.request.urlopen(url, timeout=25) as r:
                return json.load(r)
        except Exception as ex:  # noqa: BLE001
            if getattr(ex, "code", None) == 404:
                return None
            time.sleep(1.5 * (i + 1))
    return None


def _ref_id(ref, clave):
    return ref.split(f"/{clave}/")[1].split("?")[0].split("/")[0]


def evento(lg, e):
    """{equipo: {jugador: {stat: valor}}} o None si ESPN no responde."""
    base = BASE.format(lg=lg, e=e)
    comp = _get(base + "/competitors?limit=5")
    if not comp:
        return None
    equipos = [_ref_id(i["$ref"], "competitors") for i in comp.get("items", [])]
    tareas = []
    for t in equipos:
        ro = _get(f"{base}/competitors/{t}/roster?limit=60")
        for it in (ro or {}).get("entries", []):
            if it.get("didNotPlay") is True:
                continue
            tareas.append((t, str(it.get("playerId"))))
    out = {t: {} for t in equipos}

    def uno(tp):
        t, p = tp
        d = _get(f"{base}/competitors/{t}/roster/{p}/statistics/0")
        if not d:
            return t, p, None
        s = {x["name"]: x.get("value") for c in d.get("splits", {}).get("categories", []) for x in c.get("stats", [])}
        return t, p, {k: v for k, v in s.items() if k in GUARDAR and v}

    with ThreadPoolExecutor(HILOS) as ex:
        for t, p, s in ex.map(uno, tareas):
            if s is not None:
                out[t][p] = s
    return out


def guardar(lg, e, forzar=False):
    d = CACHE / lg / "jug_stats"
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{e}.json"
    if f.exists() and not forzar:
        return json.load(open(f))
    r = evento(lg, e)
    if r is not None and any(r.values()):
        json.dump(r, open(f, "w"), separators=(",", ":"))
    return r


def eventos_desde(lg, desde):
    """Eventos de la liga con alineación en caché desde la fecha dada, del más reciente al más viejo."""
    ids = {}
    for f in sorted((CACHE / lg).glob("ids*.json")):
        for x in json.load(open(f)):
            ids[x["eid"]] = x["date"]
    return sorted((e for e, d in ids.items() if d >= desde and (CACHE / lg / "lineups2" / f"{e}.json").exists()),
                  key=lambda e: ids[e], reverse=True)


if __name__ == "__main__":
    lg = sys.argv[1]
    if len(sys.argv) > 2 and sys.argv[2].startswith("desde="):
        evs = eventos_desde(lg, sys.argv[2][6:])
    else:
        evs = sys.argv[2:] or sorted(p.stem for p in (CACHE / lg / "lineups2").glob("*.json"))
    for e in evs:
        r = guardar(lg, e)
        n = sum(len(v) for v in (r or {}).values())
        print(lg, e, n, flush=True)
