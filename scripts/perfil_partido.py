#!/usr/bin/env python3
"""«Perfil del partido»: estilo de los dos equipos y rasgos de su liga, solo como contexto (3-dic-2026).

Sale de datos/estilo/perfil_equipos.csv y perfil_ligas.csv (scripts/estilo_ligas.py). No cambia ninguna
probabilidad: en el walk-forward, corregir por equipo no mejoró goles, córners ni ambos marcan, y en amarillas y
tiros a puerta la mejora fue de 0.1 % (reportes/perfil_ligas_equipos_2026-12-03.md).
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

CAMPOS = ("posesion", "pases", "prec_pase", "pct_largos", "centros", "tiros", "riv_tiros", "corners", "riv_corners",
          "faltas", "amarillas", "gf", "gc", "mas_2_5", "ambos", "pts_casa", "pts_fuera", "pj")
# rasgo de liga -> (columna, umbral sobre el promedio de ligas domésticas en z, texto si alto, texto si bajo)
RASGOS = (("goles", "muchos goles", "pocos goles"), ("empate", "muchos empates", "pocos empates"),
          ("local", "localía fuerte", "localía débil"), ("corners", "muchos córners", "pocos córners"),
          ("faltas", "muchas faltas", "pocas faltas"), ("amarillas", "muchas tarjetas", "pocas tarjetas"),
          ("est_rojas", "muchas expulsiones", "pocas expulsiones"),
          ("est_pct_largos", "juego directo", "juego elaborado"), ("desv_puntos", "liga desigual", "liga pareja"))
COPAS = {"UCL", "UEL", "UECL", "CDR", "CRB", "CIT", "FAC", "SCC", "UNL", "CNL"}


@lru_cache(maxsize=1)
def _datos(data_dir: str):
    d = Path(data_dir) / "estilo"
    if not (d / "perfil_equipos.csv").exists():
        return None, None
    E = pd.read_csv(d / "perfil_equipos.csv")
    L = pd.read_csv(d / "perfil_ligas.csv", index_col=0)
    return E, L


def rasgos_liga(code: str, data_dir) -> list[str]:
    _, L = _datos(str(data_dir))
    if L is None or code not in L.index:
        return []
    dom = L.loc[[c for c in L.index if c not in COPAS]]
    out = []
    for col, alto, bajo in RASGOS:
        if col not in L or pd.isna(L.at[code, col]):
            continue
        sd = dom[col].std()
        z = (L.at[code, col] - dom[col].mean()) / sd if sd else 0
        if abs(z) >= 1:
            out.append(alto if z > 0 else bajo)
    return out


def _equipo(E, code, nombre):
    e = E[(E.liga == code) & (E.equipo == nombre)]
    if e.empty:
        e = E[E.equipo == nombre]  # p. ej. un equipo de liga en una copa
    if e.empty:
        return None
    r = e.sort_values("pj", ascending=False).iloc[0]
    return {k: (None if pd.isna(r[k]) else round(float(r[k]), 3)) for k in CAMPOS if k in r} | {"estilo": r.estilo}


def texto(pl: dict, pv: dict, local: str, visita: str) -> str:
    partes = []
    if pl.get("posesion") is not None and pv.get("posesion") is not None:
        a, b = pl["posesion"], pv["posesion"]
        if abs(a - b) >= 6:
            fuerte, debil, pf, pd_ = (local, visita, a, b) if a > b else (visita, local, b, a)
            partes.append(f"{fuerte} suele tener el balón ({pf:.0f} %) y {debil} juega con menos posesión ({pd_:.0f} %)")
        else:
            partes.append(f"posesiones parecidas ({a:.0f} % y {b:.0f} %)")
    for nom, p in ((local, pl), (visita, pv)):
        if p.get("estilo") and p["estilo"] != "equilibrado":
            partes.append(f"{nom}: {p['estilo']}")
    # casa/fuera solo con 12+ partidos (en copas el equipo juega pocos)
    if (pl.get("pj") or 0) >= 12 and pl.get("pts_casa") is not None and pl.get("pts_fuera") is not None \
            and pl["pts_casa"] - pl["pts_fuera"] >= 0.7:
        partes.append(f"{local} es mucho más fuerte en casa ({pl['pts_casa']:.2f} contra {pl['pts_fuera']:.2f} puntos fuera)")
    if (pv.get("pj") or 0) >= 12 and pv.get("pts_casa") is not None and pv.get("pts_fuera") is not None \
            and pv["pts_fuera"] - pv["pts_casa"] >= 0.3:
        partes.append(f"{visita} rinde mejor de visita ({pv['pts_fuera']:.2f} puntos)")
    t = "; ".join(partes)
    return (t[0].upper() + t[1:] + ".") if t else ""


def perfil(code: str, local_espn: str, visita_espn: str, local: str, visita: str, data_dir) -> dict | None:
    """Perfil para la ficha del partido o None si no hay datos de estilo de ninguno de los dos."""
    E, _ = _datos(str(data_dir))
    if E is None:
        return None
    pl, pv = _equipo(E, code, local_espn), _equipo(E, code, visita_espn)
    if not pl and not pv:
        return None
    return {"local": pl, "visita": pv, "liga": rasgos_liga(code, data_dir),
            "texto": texto(pl or {}, pv or {}, local, visita)}


if __name__ == "__main__":
    import os
    dd = os.environ.get("FUTBOL_DATA_DIR", "datos")
    print(perfil("E0", "Manchester City", "Hull City", "Manchester City", "Hull City", dd))
    print(perfil("MEX", "Pachuca", "Guadalajara", "Pachuca", "Chivas", dd))
