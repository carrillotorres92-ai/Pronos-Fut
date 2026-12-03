#!/usr/bin/env python3
"""Tarjetas de recomendación del dashboard interno (24-nov-2026, a pedido del usuario).

Para cada partido por jugar de datos/dashboard/partidos.json elige hasta dos selecciones (la misma regla del
«Mejor pronóstico» del sitio: 55–85%, primero las que superan a su liga por 3+ puntos, puntaje 2p − típico; sin
mercados de jugador) y les agrega la evidencia que se ve en la tarjeta:
  - promedio del dato que decide la selección (goles, goles del equipo, córners, tiros a puerta, amarillas…);
  - en cuántos de sus últimos 10 partidos (de cualquier competición en los datos) se cumplió para cada equipo,
    desde su punto de vista (para «Barcelona: más de 1.5 goles», el rival cuenta cuántas veces recibió 2+);
  - lo mismo en sus enfrentamientos directos (hasta 10, cualquier sede).
Escribe datos/dashboard/recomendaciones.json. Uso:  python scripts/recomendaciones.py
"""
import json
import math
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from fd_common import DATA_DIR

DASH = DATA_DIR / "dashboard"
GRUPOS = {"Resultado", "Doble oportunidad", "Goles", "Goles por equipo", "Ambos marcan", "Tiros a puerta",
          "Córners", "Amarillas", "1er tiempo", "2º tiempo", "Hándicap", "Córners por equipo"}  # 25-nov-2026: + hándicap y 2º tiempo
P_MIN, P_MAX, VENTAJA, POR_PARTIDO = 0.55, 0.85, 0.03, 2
P_MIN_GRUPO = {"Goles": 0.70}  # 3-dic-2026: de 65 a 70% los picks de goles acertaban 56% (ver dashboard_export.REC_MIN_GRUPO)
ULTIMOS = 10


def _perspectiva(df: pd.DataFrame, team: str) -> pd.DataFrame:
    """Partidos jugados de un equipo vistos desde él: gf, ga, goles al descanso, tiros a puerta, córners y amarillas totales."""
    h = df[df.home == team]
    a = df[df.away == team]
    col = lambda d, c: d[c] if c in d else np.nan
    out = pd.concat([
        pd.DataFrame({"date": h.date, "rival": h.away, "gf": h.hg, "ga": h.ag, "h1": col(h, "hthg") + col(h, "htag"),
                      "h1f": col(h, "hthg"), "h1a": col(h, "htag"), "ccf": col(h, "h_corners"), "cca": col(h, "a_corners"),
                      "sot": col(h, "h_sot") + col(h, "a_sot"), "cor": col(h, "h_corners") + col(h, "a_corners"),
                      "ama": col(h, "h_yellow") + col(h, "a_yellow")}),
        pd.DataFrame({"date": a.date, "rival": a.home, "gf": a.ag, "ga": a.hg, "h1": col(a, "hthg") + col(a, "htag"),
                      "h1f": col(a, "htag"), "h1a": col(a, "hthg"), "ccf": col(a, "a_corners"), "cca": col(a, "h_corners"),
                      "sot": col(a, "h_sot") + col(a, "a_sot"), "cor": col(a, "h_corners") + col(a, "a_corners"),
                      "ama": col(a, "h_yellow") + col(a, "a_yellow")}),
    ])
    return out.sort_values("date", ascending=False)


def _regla(codigo: str):
    """(dato para el promedio, etiqueta, condición para el equipo «a favor», condición para el rival, a favor de quién:
    'L' local, 'V' visitante o None si es del partido). Las condiciones reciben un DataFrame en perspectiva."""
    k, _, ln = codigo.partition(":")
    L = float(ln) if ln and ln.replace(".", "", 1).lstrip("+-").replace(".", "", 1).isdigit() else None
    tot = lambda d: d.gf + d.ga
    if k in ("goles_mas", "goles_menos"):
        c = (lambda d: tot(d) > L) if k == "goles_mas" else (lambda d: tot(d) < L)
        return tot, "Goles por partido", c, c, None
    if k in ("1t_mas", "1t_menos"):
        c = (lambda d: d.h1 > L) if k == "1t_mas" else (lambda d: d.h1 < L)
        return (lambda d: d.h1), "Goles 1er tiempo", c, c, None
    if k in ("cql_mas", "cql_menos", "cqv_mas", "cqv_menos"):
        mas = k.endswith("_mas")
        return (lambda d: d.ccf), "Córners del equipo", (lambda d: d.ccf > L) if mas else (lambda d: d.ccf < L),             (lambda d: d.cca > L) if mas else (lambda d: d.cca < L), "L" if k.startswith("cql") else "V"
    if k == "cq_mas" and ln in ("1", "2"):
        return (lambda d: d.ccf - d.cca), "Dif. de córners", (lambda d: d.ccf > d.cca), (lambda d: d.ccf < d.cca),             "L" if ln == "1" else "V"
    if k == "cq_mas" and ln == "X":
        c = lambda d: d.ccf == d.cca
        return (lambda d: d.ccf + d.cca), "Córners por partido", c, c, None
    if k in ("2t_mas", "2t_menos"):
        t2 = lambda d: d.gf + d.ga - d.h1
        c = (lambda d: t2(d) > L) if k == "2t_mas" else (lambda d: t2(d) < L)
        return t2, "Goles 2º tiempo", c, c, None
    if k in ("1t_1", "1t_2"):
        return (lambda d: d.h1f - d.h1a), "Dif. al descanso", (lambda d: d.h1f > d.h1a), (lambda d: d.h1f < d.h1a),             "L" if k == "1t_1" else "V"
    if k == "1t_X":
        c = lambda d: d.h1f == d.h1a
        return (lambda d: d.h1), "Goles 1er tiempo", c, c, None
    if k in ("btts_si", "btts_no"):
        c = (lambda d: (d.gf > 0) & (d.ga > 0)) if k == "btts_si" else (lambda d: ~((d.gf > 0) & (d.ga > 0)))
        return tot, "Goles por partido", c, c, None
    for pre, campo, et in (("tap", "sot", "Tiros a puerta"), ("cor", "cor", "Córners"), ("ama", "ama", "Amarillas")):
        if k in (pre + "_mas", pre + "_menos"):
            c = (lambda d, f=campo: d[f] > L) if k.endswith("_mas") else (lambda d, f=campo: d[f] < L)
            return (lambda d, f=campo: d[f]), et + " por partido", c, c, None
    if k in ("gl_mas", "gl_menos", "gv_mas", "gv_menos"):
        quien = "L" if k.startswith("gl") else "V"
        mas = k.endswith("_mas")
        a_favor = (lambda d: d.gf > L) if mas else (lambda d: d.gf < L)
        rival = (lambda d: d.ga > L) if mas else (lambda d: d.ga < L)
        return (lambda d: d.gf), "Goles del equipo", a_favor, rival, quien
    if k in ("gana_cero_1", "gana_cero_2"):
        return (lambda d: d.ga), "Goles recibidos", (lambda d: (d.gf > d.ga) & (d.ga == 0)), \
            (lambda d: (d.gf < d.ga) & (d.gf == 0)), "L" if k.endswith("1") else "V"
    res = {"1": ("L", lambda d: d.gf > d.ga, lambda d: d.gf < d.ga),
           "2": ("V", lambda d: d.gf > d.ga, lambda d: d.gf < d.ga),
           "1X": ("L", lambda d: d.gf >= d.ga, lambda d: d.gf <= d.ga),
           "X2": ("V", lambda d: d.gf >= d.ga, lambda d: d.gf <= d.ga),
           "X": (None, lambda d: d.gf == d.ga, lambda d: d.gf == d.ga),
           "12": (None, lambda d: d.gf != d.ga, lambda d: d.gf != d.ga)}
    if k in res:
        quien, a, r = res[k]
        return (lambda d: d.gf - d.ga), "Diferencia de goles", a, r, quien
    if k in ("hc_l", "hc_v"):
        h = float(ln)
        return (lambda d: d.gf - d.ga), "Diferencia de goles", (lambda d: d.gf - d.ga + h > 0), \
            (lambda d: d.ga - d.gf + h > 0), "L" if k == "hc_l" else "V"
    return None


def _cuenta(d: pd.DataFrame, cond, campo_req) -> tuple:
    d = d.dropna(subset=campo_req)
    if d.empty:
        return None, 0
    return int(cond(d).sum()), int(len(d))


def main():
    P = json.loads((DASH / "partidos.json").read_text(encoding="utf-8"))
    M = json.loads((DASH / "mercados.json").read_text(encoding="utf-8"))
    hoy = pd.Timestamp(date.today())
    por_id = {}
    for m in M:
        if m["grupo"] in GRUPOS and m.get("base") is not None and max(P_MIN, P_MIN_GRUPO.get(m["grupo"], 0)) <= m["prob"] <= P_MAX:
            por_id.setdefault(m["id"], []).append(m)
    hist = {}
    out = []
    for p in P:
        if not p.get("clave") or p["id"] not in por_id:
            continue
        code, home, away = p["clave"].split("|")
        if code not in hist:
            f = DATA_DIR / f"{code}.csv"
            hist[code] = pd.read_csv(f, parse_dates=["date"], low_memory=False).dropna(subset=["hg", "ag"]) if f.exists() else None
        df = hist[code]
        if df is None:
            continue
        df = df[df.date < hoy]
        dl, dv = _perspectiva(df, home), _perspectiva(df, away)
        h2h = dl[dl.rival == away].head(ULTIMOS)
        cands = sorted(por_id[p["id"]], key=lambda m: (m["prob"] - m["base"] >= VENTAJA, 2 * m["prob"] - m["base"]), reverse=True)
        elegidas, grupos = [], set()
        for m in cands:
            if len(elegidas) == POR_PARTIDO:
                break
            if elegidas and (m["grupo"] in grupos or m["prob"] - m["base"] < VENTAJA):
                continue
            regla = _regla(m["sel"].split("|", 1)[1])
            if regla is None:
                continue
            elegidas.append((m, regla))
            grupos.add(m["grupo"])
        for m, (valor, etiqueta, a_favor, rival, quien) in elegidas:
            req = {"Córners del equipo": ["ccf", "cca"], "Dif. de córners": ["ccf", "cca"], "Goles 1er tiempo": ["h1"], "Goles 2º tiempo": ["h1"], "Dif. al descanso": ["h1f", "h1a"], "Tiros a puerta por partido": ["sot"], "Córners por partido": ["cor"],
                   "Amarillas por partido": ["ama"]}.get(etiqueta, ["gf", "ga"])
            ul, uv = dl.dropna(subset=req).head(ULTIMOS), dv.dropna(subset=req).head(ULTIMOS)
            # cajas: equipo a favor y su rival; en mercados del partido, local y visitante con la misma condición
            if quien == "V":
                c_l, c_v = rival, a_favor
            else:
                c_l, c_v = a_favor, rival
            hl, nl = _cuenta(ul, c_l, req)
            hv, nv = _cuenta(uv, c_v, req)
            # enfrentamientos directos desde el local; si la selección es del visitante, su condición se mira al revés
            if quien == "V":
                inv = h2h.rename(columns={"gf": "ga", "ga": "gf"})
                hh, nh = _cuenta(inv, a_favor, req)
            else:
                hh, nh = _cuenta(h2h, a_favor, req)
            if quien in ("L", "V"):
                base_eq = ul if quien == "L" else uv
                avg = float(valor(base_eq).mean()) if len(base_eq) else math.nan
                rival_eq = uv if quien == "L" else ul
                avg_rival = float(rival_eq.ga.mean()) if etiqueta == "Goles del equipo" and len(rival_eq) else None
            else:
                both = pd.concat([ul, uv])
                avg = float(valor(both).mean()) if len(both) else math.nan
                avg_rival = None
            cuota = m.get("cuota")
            out.append({
                "rid": m["sel"], "id": p["id"], "liga": p["liga"], "fecha": p["fecha"], "hora": p.get("hora"),
                "local": p["local"], "visitante": p["visitante"], "grupo": m["grupo"], "mercado": m["mercado"],
                "prob": round(m["prob"], 4), "base": round(m["base"], 4), "confianza": round(100 * m["prob"]),
                "cuota_justa": round(1 / m["prob"], 2), "cuota": cuota,
                "ev": round(m["prob"] * cuota - 1, 4) if cuota else None,
                "a_favor": {"L": "local", "V": "visitante"}.get(quien, "partido"),
                "dato": etiqueta, "promedio": None if math.isnan(avg) else round(avg, 2),
                "rival_concede": None if avg_rival is None or math.isnan(avg_rival) else round(avg_rival, 2),
                "l10_local": hl, "n_local": nl, "l10_visita": hv, "n_visita": nv, "h2h": hh, "n_h2h": nh,
                "ventaja": round(m["prob"] - m["base"], 4),
            })
    out.sort(key=lambda r: (r["fecha"], r.get("hora") or "", -r["confianza"]))
    f = DASH / "recomendaciones.json"
    f.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(out)} recomendaciones de {len({r['id'] for r in out})} partidos -> {f} ({f.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
