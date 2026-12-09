#!/usr/bin/env python3
"""Contexto de eliminatoria: partidos de vuelta y marcador global de la ida (3-dic-2026).

Una vuelta se detecta como el mismo cruce con la localía invertida jugado en la misma competición hasta
10 días antes (Liguilla de Liga MX, rondas de eliminación de Champions, Europa, Conference y Ligas de Naciones,
Copa del Rey). En la fase regular de Liga MX y en la fase de liga europea no hay cruces repetidos tan seguidos.

Efecto sobre el 1X2 (multiplicadores local/empate/visitante según la ventaja del LOCAL de la vuelta en la ida),
estimados sobre 222 vueltas del walk-forward (backtest_dump/bt_*.csv, modelo enst) y encogidos hacia 1 con una
previa de 60 partidos. Validación cruzada por mitades de tiempo: RPS −0.00072 y −0.00055 (z −0.4 y −0.47): la
dirección se repite pero la muestra es chica, de ahí el encogimiento. Lectura: cuando alguien llega con 2+ goles
de ventaja o el local va perdiendo por 1, hay menos empates (el que pierde arriesga); con el global empatado o el
local arriba por 1, algo más de empates. Con cuotas no se toca nada (el mercado ya lo descuenta); solo se muestra.
"""
from __future__ import annotations

import pandas as pd

LIGAS = {"UCL", "UEL", "UECL", "CNL", "UNL", "MEX", "CDR", "CRB", "CIT", "FAC", "SCC"}
DIAS = 10
FACTORES = {  # ventaja del local de la vuelta en la ida -> (local, empate, visitante)
    "visita+2": (1.021, 0.870, 1.069),
    "visita+1": (1.166, 0.830, 0.882),
    "empate": (1.015, 1.052, 0.924),
    "local+1": (0.979, 1.079, 0.963),
    "local+2": (1.041, 0.763, 1.134),
}


def ida(df: pd.DataFrame, code: str, home: str, away: str, fecha) -> dict | None:
    """Si el partido es una vuelta: {"ida": "2-1", "ventaja": goles de ventaja del local de la vuelta, "cat": ...}."""
    if code not in LIGAS:
        return None
    fecha = pd.Timestamp(fecha)
    g = df[(df.home == away) & (df.away == home) & (df.date < fecha) & ((fecha - df.date).dt.days <= DIAS)]
    if "league" in g:
        g = g[g.league == code]
    if g.empty:
        return None
    r = g.sort_values("date").iloc[-1]
    v = int(r.ag - r.hg)
    cat = "visita+2" if v <= -2 else "visita+1" if v == -1 else "empate" if v == 0 else "local+1" if v == 1 else "local+2"
    return {"ida": f"{int(r.hg)}-{int(r.ag)}", "ventaja": v, "cat": cat}


def ajustar(p, info: dict | None) -> list[float]:
    """Aplica los multiplicadores a una probabilidad 1X2 del modelo (sin cuotas)."""
    if not info:
        return list(p)
    f = FACTORES[info["cat"]]
    q = [float(p[k]) * f[k] for k in range(3)]
    s = sum(q)
    return [x / s for x in q]


def texto(info: dict | None, local: str, visita: str) -> str:
    if not info:
        return ""
    v = info["ventaja"]
    glob_ = "global empatado" if v == 0 else f"{local if v > 0 else visita} llega {abs(v)} arriba en el global"
    return f"Vuelta: la ida terminó {visita} {info['ida']} {local}; {glob_}."
