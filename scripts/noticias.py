#!/usr/bin/env python3
"""Ajustes numéricos por noticias y su medición (3-dic-2026).

Antes las noticias casi nunca movían la probabilidad (todas las entradas de ajustes.json llevaban delta
[0, 0, 0]), así que no había forma de saber si ayudaban. Ahora cada entrada puede traer una lista de
bajas y aquí se traduce a un delta pequeño con reglas fijas:

    {"liga": "SP1", "local": "Barcelona", "visitante": "Real Madrid", "estado": "confirmada",
     "bajas": [{"equipo": "visitante", "jugador": "Vinícius", "rol": "goleador"}], ...}

Roles y puntos que se le quitan al equipo afectado (de su probabilidad de ganar):
    goleador   3.0   máximo anotador o delantero titular de referencia
    portero    2.0   portero titular
    clave      1.5   otro titular habitual importante (capitán, creador, central titular)
    rotacion   4.0   rotación masiva confirmada (4 o más titulares fuera, equipo B, cambio de técnico)
Tope de 5 puntos por equipo. Lo que pierde un equipo se reparte 60 % al rival y 40 % al empate.
El estado escala el delta: confirmada 100 %, probable 50 %, duda y rumor 0 (solo nota).
Si la entrada trae `delta` explícito y no trae `bajas`, se usa ese delta (también escalado por el estado).

Medición: dashboard_export registra en registro_pronosticos.csv la probabilidad con y sin la noticia
(p_sin_noticias_* y p_con_noticias_*) en TODOS los partidos con delta, también en los que tienen cuotas.
Con cuotas lo publicado sigue siendo el mercado (ya incorpora las noticias) y el ajuste queda «en sombra»:
solo se registra, para medir si nuestra lectura de las noticias añade algo. evaluar() compara el RPS de
ambas versiones; con 200 partidos o más y sin mejora, decide «solo texto» y dashboard_export deja de
aplicar los deltas (se siguen registrando en sombra, por si cambia).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

PUNTOS_ROL = {"goleador": 3.0, "portero": 2.0, "clave": 1.5, "rotacion": 4.0}
TOPE_EQUIPO = 5.0
AL_RIVAL = 0.6  # el resto va al empate
FACTOR_ESTADO = {"confirmada": 1.0, "probable": 0.5, "duda": 0.0, "rumor": 0.0}
MIN_PARTIDOS = 200
ARCHIVO_EVAL = "noticias_eval.json"


def delta_de(entrada: dict) -> list[float]:
    """Delta en puntos porcentuales (local, empate, visitante) de una entrada de ajustes.json."""
    estado = str(entrada.get("estado") or "confirmada").lower()
    f = FACTOR_ESTADO.get(estado, 0.0)
    bajas = entrada.get("bajas") or []
    if not bajas:
        d = [float(x) for x in (entrada.get("delta") or [0, 0, 0])]
        return [round(x * f, 2) for x in d]
    pierde = {"local": 0.0, "visitante": 0.0}
    for b in bajas:
        lado = str(b.get("equipo", "")).lower()
        if lado not in pierde:
            continue
        pierde[lado] += PUNTOS_ROL.get(str(b.get("rol", "")).lower(), 0.0)
    pl, pv = (min(pierde[k], TOPE_EQUIPO) * f for k in ("local", "visitante"))
    d = [-pl + AL_RIVAL * pv, (1 - AL_RIVAL) * (pl + pv), -pv + AL_RIVAL * pl]
    return [round(x, 2) for x in d]


def aplicar(p, delta) -> list[float]:
    """Suma el delta (en puntos) a una probabilidad 1X2 y renormaliza."""
    q = [max(float(p[k]) + delta[k] / 100, 0.01) for k in range(3)]
    s = sum(q)
    return [x / s for x in q]


def decision(data_dir: Path) -> str:
    """'aplicar' (por defecto) o 'solo_texto' según la última evaluación."""
    p = data_dir / ARCHIVO_EVAL
    if not p.exists():
        return "aplicar"
    try:
        return json.loads(p.read_text(encoding="utf-8")).get("decision", "aplicar")
    except Exception:
        return "aplicar"


def _rps(P: np.ndarray, y: np.ndarray) -> np.ndarray:
    o = np.zeros_like(P)
    o[np.arange(len(y)), y] = 1
    return ((np.cumsum(P, 1) - np.cumsum(o, 1))[:, :2] ** 2).sum(1) / 2


def evaluar(E: pd.DataFrame) -> dict:
    """E: filas evaluadas con y (0/1/2), sin_noticias y con_noticias (listas de 3) y fuente."""
    if E.empty or "con_noticias" not in E:
        return {"partidos": 0, "decision": "aplicar", "detalle": "sin partidos con ajuste evaluados"}
    E = E[E.con_noticias.notna() & E.sin_noticias.notna()]
    if E.empty:
        return {"partidos": 0, "decision": "aplicar", "detalle": "sin partidos con ajuste evaluados"}
    y = E.y.to_numpy(int)
    sin = _rps(np.array(E.sin_noticias.tolist(), float), y)
    con = _rps(np.array(E.con_noticias.tolist(), float), y)
    dif = con - sin
    n = len(E)
    ee = float(dif.std(ddof=1) / np.sqrt(n)) if n > 1 else None
    out = {"partidos": n, "rps_sin": round(float(sin.mean()), 4), "rps_con": round(float(con.mean()), 4),
           "diferencia": round(float(dif.mean()), 5), "error_estandar": round(ee, 5) if ee else None,
           "minimo": MIN_PARTIDOS}
    grupos = []
    for nombre, g in (("publicado (sin cuotas)", E.fuente != "mercado"), ("en sombra (con cuotas)", E.fuente == "mercado")):
        if g.sum():
            grupos.append({"grupo": nombre, "partidos": int(g.sum()), "rps_sin": round(float(sin[g].mean()), 4),
                           "rps_con": round(float(con[g].mean()), 4)})
    out["por_grupo"] = grupos
    if n >= MIN_PARTIDOS and dif.mean() >= 0:
        out["decision"] = "solo_texto"
        out["detalle"] = f"{n} partidos sin mejora de RPS: las noticias quedan solo como texto"
    elif n >= MIN_PARTIDOS:
        out["decision"] = "aplicar"
        out["detalle"] = f"{n} partidos: el ajuste mejora el RPS en {-dif.mean():.4f}"
    else:
        out["decision"] = "aplicar"
        out["detalle"] = f"{n} de {MIN_PARTIDOS} partidos necesarios para decidir"
    return out


if __name__ == "__main__":  # pruebas rápidas de las reglas
    e = {"estado": "confirmada", "bajas": [{"equipo": "visitante", "rol": "goleador"}]}
    assert delta_de(e) == [1.8, 1.2, -3.0], delta_de(e)
    e["estado"] = "probable"
    assert delta_de(e) == [0.9, 0.6, -1.5]
    e = {"estado": "confirmada", "bajas": [{"equipo": "local", "rol": "rotacion"}, {"equipo": "local", "rol": "goleador"}]}
    assert delta_de(e)[0] == -5.0  # tope
    assert delta_de({"estado": "rumor", "delta": [2, 0, -2]}) == [0, 0, 0]
    assert abs(sum(delta_de({"estado": "confirmada", "bajas": [{"equipo": "local", "rol": "clave"}]}))) < 1e-9
    print("ok")
