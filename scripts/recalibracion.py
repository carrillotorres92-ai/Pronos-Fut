#!/usr/bin/env python3
"""Recalibración por mercado que aprende de los resultados recientes (15-nov-2026).

Cada mercado de totales se compara con lo que pasó de verdad: si en las últimas semanas sus «más de»
se cumplen más (o menos) de lo anunciado, se corrige la probabilidad publicada con un desplazamiento
en escala logit: q = sigmoide(logit(p) + a_mercado + a_liga). Los desplazamientos se ajustan con
peso que decae (vida media VIDA_MEDIA días), encogidos hacia 0 (sin datos no corrigen) y con tope.

De dónde salen los datos: un walk-forward sin mirar el futuro de todas las opciones que publica
dashboard_export.market_rows (datos/backtest_dump/mercados_<LIGA>.csv: probabilidad publicada y si se
cumplió). Se actualiza solo con los partidos nuevos (un reentreno por cada 14 días nuevos).

Validación (walk-forward semanal, nov-2025 a nov-2026, 15 competiciones, 66,669 opciones): log loss
−0.35% en amarillas y −0.29% en tiros a puerta (−0.64% y −0.60% en la segunda mitad); con
desplazamiento por liga, −0.38% y −0.36%. En goles, ambos marcan, 1er tiempo y córners no mejora
(entre −0.04% y +0.03%): esos mercados ya estaban calibrados y no se corrigen. Últimas 8 semanas:
tiros a puerta anunciado 43.9%, corregido 48.3%, real 50.5%; amarillas 38.4% → 34.7%, real 35.8%.
Análisis: scratchpad recal/ (bt_mercados.py, analiza.py, rolling.py).

    python scripts/recalibracion.py            # actualiza el walk-forward y escribe datos/recalibracion.json
    python scripts/recalibracion.py --solo-ajuste
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar

from fd_common import DATA_DIR

FAMILIAS = ("tap", "ama")          # mercados donde la corrección mejoró fuera de muestra
VIDA_MEDIA = 30                    # días
LAM_GLOBAL, LAM_LIGA = 50.0, 100.0  # encogimiento hacia 0 (equivale a ~ese número de opciones)
TOPE = 0.5                         # |a| máximo en escala logit
LIGAS = ("E0", "SP1", "I1", "D1", "F1", "N1", "P1", "T1", "AUT", "B1", "G1", "DNK", "E1", "E2", "E3", "MEX", "USA", "BRA", "ARG", "SAU", "UCL", "UEL", "UECL", "UNL", "CNL")
REFIT_DIAS = 14
ARCHIVO = "recalibracion.json"
EPS = 1e-4


def _logit(p):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    return np.log(p / (1 - p))


def _sig(x):
    return 1 / (1 + np.exp(-x))


def _intercepto(x, y, w, lam) -> float:
    if len(x) == 0:
        return 0.0
    f = lambda a: -np.sum(w * (y * np.log(np.clip(_sig(x + a), EPS, 1)) + (1 - y) * np.log(np.clip(1 - _sig(x + a), EPS, 1)))) + lam * a * a
    return float(np.clip(minimize_scalar(f, bounds=(-TOPE, TOPE), method="bounded").x, -TOPE, TOPE))


def _leer(path) -> pd.DataFrame:
    """CSV del walk-forward con la fecha como Timestamp. Hay filas con «2026-11-16» y otras con «2025-08-15 00:00:00»;
    con pandas 3 parse_dates las dejaba como texto y la actualización fallaba desde el 16-nov-2026 (arreglado 3-dic)."""
    d = pd.read_csv(path)
    d["fecha"] = pd.to_datetime(d.fecha, format="mixed").dt.normalize()
    return d


def actualizar_liga(code: str) -> int:
    """Agrega al walk-forward de la liga los partidos jugados después del último guardado."""
    from dashboard_export import COPAS, market_rows
    from evaluar_registro import settle
    from fd_common import load_league, p_over_mercado, played
    from predict import predict_match
    from stat_models import MatchModel, xi_for

    path = DATA_DIR / "backtest_dump" / f"mercados_{code}.csv"
    prev = _leer(path) if path.exists() else None
    df = played(load_league(code)).sort_values("date").reset_index(drop=True)
    cup = code in COPAS
    pool = df[df.league == code] if cup else df
    desde = (prev.fecha.max() + pd.Timedelta(days=1)) if prev is not None and len(prev) else pool.date.max() - pd.Timedelta(days=455)
    test = pool[(pool.date >= desde) & (pool.index >= 200)]
    rows, t0 = [], test.date.min() if len(test) else None
    while t0 is not None and t0 <= test.date.max():
        t1 = t0 + pd.Timedelta(days=REFIT_DIAS)
        win = test[(test.date >= t0) & (test.date < t1)]
        if len(win):
            train = df[df.date < t0]
            mm = MatchModel(xi=xi_for(code)).fit(train, ref_date=t0, freq_df=train[train.league == code] if cup else None)
            teams = set(mm.dc.teams)
            for r in win.itertuples():
                if r.home not in teams or r.away not in teams:
                    continue
                ou = p_over_mercado(getattr(r, "ou_o", np.nan), getattr(r, "ou_u", np.nan))
                try:
                    p = predict_match(mm, r.home, r.away, ou_mercado=ou if np.isfinite(ou) else None)
                except Exception:
                    continue
                rs = pd.Series(r._asdict())
                for s in market_rows(mm, p, p["final"], (None,) * 3, "L", "V"):
                    if s["grupo"] in ("Resultado", "Doble oportunidad"):
                        continue
                    hit = settle(s["codigo"], rs)
                    if pd.notna(hit):
                        rows.append((code, r.date.date(), r.home, r.away, s["codigo"], s["grupo"],
                                     round(s["prob"], 5), round(s["base"], 5), int(hit), int(np.isfinite(ou))))
        t0 = t1
    new = pd.DataFrame(rows, columns=["liga", "fecha", "local", "visitante", "codigo", "grupo", "p", "base", "hit", "con_ou"])
    if len(new):
        out = pd.concat([prev, new], ignore_index=True) if prev is not None else new
        path.parent.mkdir(parents=True, exist_ok=True)
        out.to_csv(path, index=False)
    return len(new)


def ajustar(hoy: pd.Timestamp | None = None) -> dict:
    """Desplazamientos actuales por mercado (global + liga) con los datos del walk-forward."""
    hoy = hoy or pd.Timestamp.now().normalize()
    fs = sorted((DATA_DIR / "backtest_dump").glob("mercados_*.csv"))
    D = pd.concat([_leer(f) for f in fs], ignore_index=True) if fs else pd.DataFrame()
    out = {"generado": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "vida_media_dias": VIDA_MEDIA,
           "familias": {}}
    if D.empty:
        return out
    D = D[D.codigo.str.contains("_mas:", regex=False) & (D.fecha < hoy)]
    D["fam"] = D.codigo.str.split("_mas:", regex=False).str[0]
    for fam in FAMILIAS:
        g = D[D.fam == fam]
        if g.empty:
            continue
        x, y = _logit(g.p.values), g.hit.values.astype(float)
        w = 0.5 ** ((hoy - g.fecha).dt.days.values / VIDA_MEDIA)
        a = _intercepto(x, y, w, LAM_GLOBAL)
        ligas = {}
        for lg in sorted(g.liga.unique()):
            m = (g.liga == lg).values
            ligas[lg] = round(_intercepto(x[m] + a, y[m], w[m], LAM_LIGA), 4)
        q = _sig(x + a + g.liga.map(ligas).values)
        rec = (hoy - g.fecha).dt.days.values <= 56
        out["familias"][fam] = {"global": round(a, 4), "ligas": ligas, "n_efectivo": round(float(w.sum()), 1),
                                "ultimas_8_semanas": {"n": int(rec.sum()), "anunciado": round(float(g.p.values[rec].mean()), 4),
                                                      "corregido": round(float(q[rec].mean()), 4),
                                                      "real": round(float(y[rec].mean()), 4)}}
    return out


def cargar() -> dict:
    p = DATA_DIR / ARCHIVO
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def desplazamiento(R: dict, fam: str, code: str) -> float:
    f = (R or {}).get("familias", {}).get(fam)
    if not f:
        return 0.0
    return float(np.clip(f.get("global", 0.0) + f.get("ligas", {}).get(code, 0.0), -TOPE, TOPE))


def corregir(p: float, delta: float) -> float:
    """Probabilidad de «más de» corregida; la de «menos de» es 1 − esta."""
    if not delta:
        return p
    return float(np.clip(_sig(_logit(p) + delta), 0.01, 0.99))


def vigente(max_dias: int = 7) -> bool:
    R = cargar()
    try:
        t = pd.Timestamp(R["generado"]).tz_localize(None)
    except (KeyError, ValueError, TypeError):
        return False
    return (pd.Timestamp.utcnow().tz_localize(None) - t).days < max_dias


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--solo-ajuste", action="store_true", help="No actualiza el walk-forward; solo recalcula")
    ap.add_argument("--league", nargs="+", default=list(LIGAS))
    a = ap.parse_args()
    if not a.solo_ajuste:
        for code in a.league:
            try:
                print(f"{code}: +{actualizar_liga(code.upper())} opciones nuevas")
            except (Exception, SystemExit) as e:  # una liga sin datos no frena al resto
                print(f"{code}: sin actualizar ({e})")
    R = ajustar()
    (DATA_DIR / ARCHIVO).write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    for fam, f in R["familias"].items():
        u = f["ultimas_8_semanas"]
        print(f"{fam}: global {f['global']:+.3f} · últimas 8 semanas: anunciado {u['anunciado']:.1%}, "
              f"corregido {u['corregido']:.1%}, real {u['real']:.1%} ({u['n']} opciones)")
    print(f"-> {DATA_DIR / ARCHIVO}")


if __name__ == "__main__":
    main()


def _sf_poisson(lam: float, ln: float) -> float:
    """P(X > ln) para X ~ Poisson(lam), sin scipy (bloqueado por Control de aplicaciones)."""
    import math
    k_max = int(math.floor(ln))
    term, cdf = math.exp(-lam), 0.0
    for k in range(k_max + 1):
        cdf += term
        term *= lam / (k + 1)
    return 1.0 - cdf


def _lam_para(prob: float, ln: float) -> float:
    lo, hi = 1e-3, 200.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _sf_poisson(mid, ln) < prob else (lo, mid)
    return (lo + hi) / 2


def escala_media(over: dict, total: float, delta: float) -> float:
    """Factor para el total esperado coherente con la corrección de las líneas «más de» (18-nov-2026): los
    tiros a puerta esperados que se muestran salían 0.65 por debajo de lo real (365 partidos publicados), igual
    que las líneas que la recalibración ya corrige. Se toma la línea más cercana al total y se busca qué media de
    Poisson da la probabilidad original y cuál la corregida; el factor es su cociente."""
    if not delta or not over or not total or total <= 0:
        return 1.0
    ln = min(over, key=lambda x: abs(float(x) - total))
    p0 = float(over[ln])
    p1 = corregir(p0, delta)
    if not (0.02 < p0 < 0.98):
        return 1.0
    return float(np.clip(_lam_para(p1, float(ln)) / _lam_para(p0, float(ln)), 0.8, 1.25))

