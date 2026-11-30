#!/usr/bin/env python3
"""Incentivo por posición: ¿le conviene a un equipo ganar el último partido de la fase regular?

En las competiciones con eliminatoria después de la fase regular o de liga, la posición final
decide el rival de la siguiente ronda. Cerca del final un equipo ya clasificado puede preferir
quedar más abajo para evitar a un rival concreto (por ejemplo, no cruzarse con el Pachuca en
la liguilla). Este script lo mide con la misma simulación de importancia.py:

  1. Se simula miles de veces lo que falta de la fase (Elo con la información previa al día).
  2. Para cada equipo que juega ese día se separan las simulaciones en que gana y en que no gana.
  3. Se compara, entre ambos grupos: probabilidad de clasificar, de clasificar directo, el rival
     más probable de la siguiente ronda y la fuerza media de ese rival (Elo).

«Posible especulación» = ganar casi no cambia clasificar (< 3 puntos) ni clasificar directo
(< 5 puntos), pero le deja un rival al menos 25 puntos de Elo más fuerte que no ganar.

Competiciones: Liga MX (MEX), MLS (USA, por conferencia), Champions, Europa y Conference League
(fase de liga). Solo se miran los equipos a los que les quedan 3 partidos o menos de la fase.

Uso:
  python scripts/cruces.py proximos [--dias 7]   escribe datos/analisis/cruces.json (partidos por jugar)
  python scripts/cruces.py historico MEX          ¿los equipos con incentivo a no ganar rindieron menos?
"""
from __future__ import annotations

import json
import sys
from datetime import date, timedelta

import numpy as np
import pandas as pd

from fd_common import DATA_DIR, load_league, played
from importancia import ESTE, EloSnap, completar, torneos

try:                                   # nombres como se muestran en el sitio (Club America -> América)
    from dashboard_export import NOMBRES
except Exception:
    NOMBRES = {}
nom = lambda t: NOMBRES.get(t, t)

_UCL = {1: [15, 16, 17, 18], 2: [15, 16, 17, 18], 3: [13, 14, 19, 20], 4: [13, 14, 19, 20],
        5: [11, 12, 21, 22], 6: [11, 12, 21, 22], 7: [9, 10, 23, 24], 8: [9, 10, 23, 24],
        9: [23, 24], 10: [23, 24], 11: [21, 22], 12: [21, 22], 13: [19, 20], 14: [19, 20], 15: [17, 18], 16: [17, 18],
        17: [15, 16], 18: [15, 16], 19: [13, 14], 20: [13, 14], 21: [11, 12], 22: [11, 12], 23: [9, 10], 24: [9, 10]}
# clasifica: último puesto que sigue vivo; directo: último puesto sin ronda previa; rival: puestos posibles del rival
CUADRO = {
    "MEX": {"clasifica": 10, "directo": 6, "rival": {1: [8, 9], 2: [7, 8], 3: [6], 4: [5], 5: [4], 6: [3], 7: [8], 8: [7], 9: [10], 10: [9]},
            "ronda": lambda p: "cuartos de final" if p <= 6 else "play-in"},
    "USA": {"clasifica": 9, "directo": 7, "rival": {1: [8, 9], 2: [7], 3: [6], 4: [5], 5: [4], 6: [3], 7: [2], 8: [9], 9: [8]},
            "ronda": lambda p: "primera ronda" if p <= 7 else "wild card"},
    "UCL": {"clasifica": 24, "directo": 8, "rival": _UCL, "ronda": lambda p: "octavos" if p <= 8 else "playoff de eliminación"},
}
CUADRO["UEL"] = CUADRO["UECL"] = CUADRO["UCL"]
UMBRAL_ELO, UMBRAL_CLAS, UMBRAL_DIR, MAX_RESTANTES = 25, 0.03, 0.05, 3


def _sim(cal, d, teams, grupos, elo, n_sims, rng):
    """Puestos simulados (sims × equipos, 1 = primero de su grupo) y resultado de cada partido del día."""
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
    rest = cal[cal.date >= d].reset_index(drop=True)
    P = np.array([elo.probs(h, a) for h, a in zip(rest.home, rest.away)])
    U = rng.random((n_sims, len(rest)))
    o = np.where(U < P[:, 0], 0, np.where(U < P[:, 0] + P[:, 1], 1, 2))
    hp, ap = np.choose(o, [3, 1, 0]), np.choose(o, [0, 1, 3])
    Ih, Ia = np.zeros((len(rest), T)), np.zeros((len(rest), T))
    Ih[np.arange(len(rest)), [idx[t] for t in rest.home]] = 1
    Ia[np.arange(len(rest)), [idx[t] for t in rest.away]] = 1
    pts = pts0 + hp @ Ih + ap @ Ia + gd0 * 1e-3 + rng.random((n_sims, T)) * 1e-4
    pos = np.zeros((n_sims, T), int)
    quien = {}                                  # grupo -> matriz (sims, puesto-1) con el índice del equipo
    for gi, g in enumerate(grupos):
        cols = np.array([idx[t] for t in g if t in idx])
        orden = np.argsort(-pts[:, cols], 1)
        pos[np.arange(n_sims)[:, None], cols[orden]] = np.arange(1, len(cols) + 1)
        quien[gi] = cols[orden]
    grupo_de = {idx[t]: gi for gi, g in enumerate(grupos) for t in g if t in idx}
    return rest, o, pos, quien, grupo_de, idx


def _lado(code, t, gana, pos, quien, grupo_de, rating, teams):
    """Resumen de un equipo dentro de un subconjunto de simulaciones (gana o no gana)."""
    cu = CUADRO[code]
    p = pos[gana, t]
    clas = p <= cu["clasifica"]
    res = {"clasifica": float(clas.mean()), "directo": float((p <= cu["directo"]).mean()),
           "puesto": int(np.bincount(p).argmax())}
    q = quien[grupo_de[t]][gana]
    elos, cuenta = [], {}
    for k in np.where(clas)[0]:
        rivales = [q[k, x - 1] for x in cu["rival"].get(int(p[k]), []) if x - 1 < q.shape[1]]
        if not rivales:
            continue
        elos.append(np.mean([rating(teams[r]) for r in rivales]))
        for r in rivales:
            cuenta[teams[r]] = cuenta.get(teams[r], 0) + 1 / len(rivales)
    n = max(int(clas.sum()), 1)
    res["elo_rival"] = float(np.mean(elos)) if elos else None
    res["rivales"] = [[nom(r), round(c / n, 3)] for r, c in sorted(cuenta.items(), key=lambda x: -x[1])[:3]]
    res["ronda"] = cu["ronda"](res["puesto"])
    return res


def analizar_fecha(code, cal, d, teams, grupos, elo, n_sims=4000, seed=0):
    """Incentivo por posición de cada equipo que juega el día d (solo si le quedan ≤ MAX_RESTANTES)."""
    rng = np.random.default_rng(seed)
    rest, o, pos, quien, grupo_de, idx = _sim(cal, d, teams, grupos, elo, n_sims, rng)
    quedan = pd.concat([rest.home, rest.away]).value_counts()
    rating = lambda t: elo.r.get(t, elo.e.new_team)
    out = {}
    for j in np.where((rest.date == d).to_numpy())[0]:
        r = rest.iloc[j]
        fila = {}
        for team, gana in ((r.home, o[:, j] == 0), (r.away, o[:, j] == 2)):
            if quedan.get(team, 99) > MAX_RESTANTES or gana.sum() < 50 or (~gana).sum() < 50:
                continue
            t = idx[team]
            g = _lado(code, t, gana, pos, quien, grupo_de, rating, teams)
            n = _lado(code, t, ~gana, pos, quien, grupo_de, rating, teams)
            dif_elo = (g["elo_rival"] - n["elo_rival"]) if g["elo_rival"] is not None and n["elo_rival"] is not None else 0.0
            especula = (g["clasifica"] - n["clasifica"] < UMBRAL_CLAS and g["directo"] - n["directo"] < UMBRAL_DIR
                        and dif_elo >= UMBRAL_ELO and n["clasifica"] > 0.9)
            fila[team] = {"gana": g, "no_gana": n, "dif_elo_rival": round(dif_elo, 1), "especula": bool(especula),
                          "restantes": int(quedan.get(team, 0))}
        if fila:
            out[(r.home, r.away)] = fila
    return out


def _preparar(code):
    df = load_league(code)
    hist = played(df).sort_values("date")
    if code not in ("UCL", "UEL", "UECL") and "league" in hist and (hist.league == code).any():
        hist = hist[hist.league == code]
    fx = DATA_DIR / f"{code}_fixtures.csv"
    fixtures = pd.read_csv(fx, parse_dates=["date"]) if fx.exists() else None
    elo = EloSnap(played(df) if code in ("UCL", "UEL", "UECL") else hist)
    return hist, fixtures, elo


def _grupos(code, teams):
    return [sorted(ESTE & set(teams)), sorted(set(teams) - ESTE)] if code == "USA" else [teams]


# ------------------------------------------------------------------ texto
def _pct(x):
    return f"{round(x * 100)}%"


RIVAL_MIN = 0.25          # solo se nombra un rival si sale en al menos 25% de las simulaciones


def _lado_txt(lado, liga):
    if lado["puesto"] > CUADRO[liga]["clasifica"]:
        return f"lo más probable es quedar fuera ({lado['puesto']}.º)"
    t = f"terminaría más probablemente {lado['puesto']}.º"
    if lado["rivales"] and lado["rivales"][0][1] >= RIVAL_MIN:
        r, p = lado["rivales"][0]
        t += f" y su rival más probable en {lado['ronda']} sería {r} ({_pct(p)})"
    return t


def texto(team, x, liga=""):
    """Texto para la ficha, o None si no hay nada que contar (posición y rival aún muy abiertos)."""
    g, n = x["gana"], x["no_gana"]
    nombra = any(l["rivales"] and l["rivales"][0][1] >= RIVAL_MIN for l in (g, n))
    cambia_clas = abs(g["clasifica"] - n["clasifica"]) >= 0.10
    if not (nombra or cambia_clas or x["especula"]):
        return None
    partes = [f"{team}: si gana, {_lado_txt(g, liga)}; si no gana, {_lado_txt(n, liga)}."]
    if cambia_clas:
        partes.append(f"Clasificar: {_pct(g['clasifica'])} si gana, {_pct(n['clasifica'])} si no.")
    if x["especula"]:
        partes.append(f"Ganar casi no le cambia la clasificación, pero le deja un rival más fuerte "
                      f"({round(x['dif_elo_rival'])} puntos de Elo). Puede haber cálculo o rotación.")
    return " ".join(partes)


# ------------------------------------------------------------------ comandos
def proximos(dias=7, n_sims=4000):
    hoy = date.today()
    out = {}
    for code in CUADRO:
        try:
            hist, fixtures, elo = _preparar(code)
        except Exception as e:                                   # liga sin datos: se omite
            print(f"{code}: sin datos ({e})")
            continue
        nombre, reg, teams, tope = list(torneos(hist, code))[-1]
        cal = completar(reg, fixtures, teams, tope, code)
        cal["date"] = pd.to_datetime(cal.date)
        teams = sorted(set(cal.home) | set(cal.away))
        pend = cal[(~cal.relleno) & cal.hg.isna() & (cal.date.dt.date >= hoy) & (cal.date.dt.date <= hoy + timedelta(days=dias))]
        n = 0
        for d in sorted(pend.date.unique()):
            d = pd.Timestamp(d)
            res = analizar_fecha(code, cal, d, teams, _grupos(code, teams), elo.hasta(d), n_sims)
            for (h, a), fila in res.items():
                eq = {nom(k): {**v, "texto": texto(nom(k), v, code)} for k, v in fila.items()}
                eq = {k: v for k, v in eq.items() if v["texto"]}
                if eq:
                    out[f"{nom(h)}|{nom(a)}|{d.date()}"] = {"liga": code, **eq}
                    n += 1
        print(f"{code} ({nombre}): {n} partidos con cruce en juego")
    ruta = DATA_DIR / "analisis" / "cruces.json"
    ruta.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{ruta}: {len(out)} partidos")


def historico(code, n_sims=3000):
    """Puntos reales contra esperados (Elo) de los equipos con y sin incentivo a no ganar."""
    hist, _, elo = _preparar(code)
    filas = []
    for nombre, reg, teams, tope in torneos(hist, code):
        cal = completar(reg, None, teams, tope, code)
        teams = sorted(set(cal.home) | set(cal.away))
        if cal.hg.isna().any():                                   # torneo en curso: no cuenta
            continue
        for d in sorted(cal.date.unique()):
            d = pd.Timestamp(d)
            dia = cal[cal.date == d]
            quedan = pd.concat([cal[cal.date >= d].home, cal[cal.date >= d].away]).value_counts()
            if not any(quedan.get(t, 99) <= MAX_RESTANTES for t in set(dia.home) | set(dia.away)):
                continue
            e = elo.hasta(d)
            res = analizar_fecha(code, cal, d, teams, _grupos(code, teams), e, n_sims)
            for r in dia.itertuples():
                ph, pe, pa = e.probs(r.home, r.away)
                for team, esp, real in ((r.home, 3 * ph + pe, 3 if r.hg > r.ag else 1 if r.hg == r.ag else 0),
                                        (r.away, 3 * pa + pe, 3 if r.ag > r.hg else 1 if r.hg == r.ag else 0)):
                    x = res.get((r.home, r.away), {}).get(team)
                    if x is None:
                        continue
                    filas.append({"torneo": nombre, "fecha": d.date(), "equipo": team, "esperados": esp, "reales": real,
                                  "especula": x["especula"], "dif_elo_rival": x["dif_elo_rival"],
                                  "clasificado": x["no_gana"]["clasifica"] > 0.99})
    D = pd.DataFrame(filas)
    if D.empty:
        print("Sin partidos finales con cuadro para analizar.")
        return D
    print(f"{code}: {len(D)} partidos de equipo en las últimas {MAX_RESTANTES} fechas de {D.torneo.nunique()} torneos\n")
    for nom, m in (("Con incentivo a no ganar", D.especula), ("Resto ya clasificado", ~D.especula & D.clasificado),
                   ("Resto aún en juego", ~D.especula & ~D.clasificado)):
        s = D[m]
        if len(s):
            print(f"{nom:28s} n={len(s):4d}  puntos reales {s.reales.mean():.2f}  esperados {s.esperados.mean():.2f}  "
                  f"diferencia {s.reales.mean() - s.esperados.mean():+.2f}")
    casos = D[D.especula].sort_values("fecha")
    if len(casos):
        print("\nCasos con incentivo a no ganar:")
        print(casos[["torneo", "fecha", "equipo", "dif_elo_rival", "esperados", "reales"]].round(2).to_string(index=False))
    return D


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["proximos"]:
        proximos(int(a[a.index("--dias") + 1]) if "--dias" in a else 7)
    elif a[:1] == ["historico"] and len(a) > 1:
        historico(a[1].upper())
    else:
        sys.exit(__doc__)
