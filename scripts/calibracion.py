#!/usr/bin/env python3
"""Calibración, métricas y ROI de las probabilidades publicadas (menú «Calibración» del dashboard).

¿Los pronósticos de 60% ocurren cerca de 60 de cada 100 veces? ¿Dónde acierta más y dónde menos?
Dos orígenes:
  "En vivo"     lo publicado antes de cada partido desde el 23-oct-2026 (datos/dashboard/evaluados.json
                y las cuotas guardadas en datos/registro_pronosticos.csv). Muestra chica pero real.
  "Histórico"   backtests sin mirar el futuro (datos/backtest_dump/bt_<LIGA>.csv, de
                `backtest.py --dump`), con la misma mezcla que se publica: 90% mercado (desmarginado de Shin) + 10% modelo
                donde hay cuotas (50/50 en Saudi), y en totales 40% modelo + 60% frecuencia previa de la liga.
Mercados: 1X2 (cada resultado es una probabilidad), más de 2.5 goles, ambos marcan y, en vivo, la
selección destacada de cada partido.

Escribe en datos/dashboard:
  calibracion.json   por origen, mercado, competición y tramo de 10 puntos: n, probabilidad media y
                     frecuencia real
  metricas.json      por origen, mercado y competición: n, Brier, log loss, RPS (1X2), acierto y ROI
                     simulado a 1 unidad con cuotas reales (solo 1X2):
                       roi_favorito  apostar siempre al resultado más probable publicado
                       roi_valor     apostar solo cuando el MODELO ve ≥5% de valor frente a la cuota
                       clv_valor     (en vivo) cuota publicada / cuota de cierre − 1 de esas apuestas; positivo = el
                                     mercado se movió hacia el modelo. 3-dic-2026: subir el umbral no ayuda (histórico
                                     de 5,812 partidos: 5% −15.6%, 10% −18.1%, 20% −29.2%), así que el «valor» sigue
                                     sin publicarse; solo se mide aquí

    python scripts/calibracion.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from fd_common import DATA_DIR, load_league
from registro_util import ultima_previa
from models import implied_probs, markets, score_matrix_from
from stat_models import W_TOTALS, a_sin_cuotas, calibrar, w_market

NOMBRE = {"E0": "Premier League", "SP1": "LaLiga", "I1": "Serie A", "D1": "Bundesliga", "F1": "Ligue 1",
          "N1": "Eredivisie", "P1": "Primeira Liga", "UCL": "Champions League", "UEL": "Europa League",
          "UECL": "Conference League", "MEX": "Liga MX", "USA": "MLS", "SAU": "Saudi Pro League",
          "CDR": "Copa del Rey", "CRB": "Carabao Cup", "CIT": "Copa Italia", "FAC": "FA Cup", "SCC": "Copa de Escocia", "E1": "Championship", "E2": "League One", "E3": "League Two", "UNL": "Liga de Naciones UEFA", "CNL": "Liga de Naciones Concacaf",
          "BRA": "Brasileirão", "ARG": "Liga Profesional Argentina", "T1": "Superliga de Turquía", "AUT": "Bundesliga de Austria", "G1": "Superliga de Grecia", "DNK": "Superliga de Dinamarca", "B1": "Primera División de Bélgica",
          "D2": "2. Bundesliga", "NOR": "Eliteserien", "SP2": "Segunda División", "N2": "Eerste Divisie"}
EXCLUIDAS: set[str] = set()  # BRA y ARG volvieron el 22-nov-2026
TRAMOS = np.linspace(0, 1, 11)
VALOR = 0.05


def tramo(p: float) -> int:
    return min(int(p * 10), 9)


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def rps(P, y):
    Y = np.eye(3)[y]
    return float(((((np.cumsum(P, 1) - np.cumsum(Y, 1))[:, :2]) ** 2).sum(1) / 2).mean())


def binarias_1x2(P, y):
    """Cada resultado de cada partido como una probabilidad binaria."""
    return P.reshape(-1), (np.eye(3)[y]).reshape(-1)


def roi(P_pub, P_mod, y, odds):
    """ROI por unidad: al favorito publicado y a las apuestas de valor del modelo (≥5%)."""
    ok = np.isfinite(odds).all(1)
    if ok.sum() == 0:
        return None, None, 0, 0
    P_pub, P_mod, y, odds = P_pub[ok], P_mod[ok], y[ok], odds[ok]
    fav = P_pub.argmax(1)
    g_fav = np.where(fav == y, odds[np.arange(len(y)), fav] - 1, -1.0)
    ev = P_mod * odds - 1
    k = ev.argmax(1)
    apuesta = ev[np.arange(len(y)), k] >= VALOR
    g_val = np.where(k == y, odds[np.arange(len(y)), k] - 1, -1.0)[apuesta]
    return float(g_fav.mean()), (float(g_val.mean()) if len(g_val) else None), int(len(g_fav)), int(len(g_val))


def clv(P_mod, odds_pub, odds_cierre):
    """CLV de las apuestas de valor del modelo (≥VALOR con la cuota publicada): cuota publicada / cuota de cierre − 1.
    Positivo = el mercado se movió hacia el modelo (señal de información propia); se mide antes de tener cientos de
    resultados. Devuelve (CLV medio, fracción con CLV > 0, n)."""
    ok = np.isfinite(odds_pub).all(1) & np.isfinite(odds_cierre).all(1)
    if ok.sum() == 0:
        return None, None, 0
    P_mod, op, oc = P_mod[ok], odds_pub[ok], odds_cierre[ok]
    ev = P_mod * op - 1
    k = ev.argmax(1)
    m = ev[np.arange(len(k)), k] >= VALOR
    if m.sum() == 0:
        return None, None, 0
    c = op[np.arange(len(k)), k][m] / oc[np.arange(len(k)), k][m] - 1
    return float(c.mean()), float((c > 0).mean()), int(m.sum())


def calib_rows(origen, mercado, liga, p, y) -> list[dict]:
    p, y = np.asarray(p, float), np.asarray(y, float)
    out = []
    for b in range(10):
        m = np.array([tramo(x) == b for x in p])
        if m.sum() == 0:
            continue
        out.append({"origen": origen, "mercado": mercado, "liga": liga, "tramo": f"{b * 10}–{b * 10 + 10}%",
                    "desde": b / 10, "n": int(m.sum()), "prob_media": round(float(p[m].mean()), 4),
                    "frecuencia": round(float(y[m].mean()), 4)})
    return out


def metric_row(origen, mercado, liga, p, y, extra=None) -> dict:
    p, y = np.asarray(p, float), np.asarray(y, float)
    r = {"origen": origen, "mercado": mercado, "liga": liga, "n": int(len(p)),
         "brier": round(float(np.mean((p - y) ** 2)), 4), "log_loss": round(logloss(p, y), 4),
         "rps": None, "acierto": None, "roi_favorito": None, "n_roi": None, "roi_valor": None, "n_valor": None}
    r.update(extra or {})
    r["clave"] = f"{origen}|{mercado}|{liga}"
    return r


def historico():
    cal, met = [], []
    filas = {}
    for f in sorted((DATA_DIR / "backtest_dump").glob("bt_*.csv")):
        code = f.stem[3:]
        if code in EXCLUIDAS or code not in NOMBRE:
            continue
        D = pd.read_csv(f, parse_dates=["date"]).sort_values("date").reset_index(drop=True)
        k = "enst" if "enst_1" in D and D.enst_1.notna().all() else "ens"
        mod = D[[f"{k}_1", f"{k}_x", f"{k}_2"]].to_numpy(float)
        mkt = D[["mkt_1", "mkt_x", "mkt_2"]].to_numpy(float)
        wm = w_market(code)
        con = np.isfinite(mkt).all(1)
        mod_cal = np.array([calibrar(r, a_sin_cuotas(code)) for r in mod])  # sin cuotas se publica el modelo recalibrado
        pub = np.where(con[:, None], wm * mkt + (1 - wm) * mod, mod_cal)
        pub = pub / pub.sum(1, keepdims=True)
        y = D.y.to_numpy(int)
        # cuotas reales (cierre) para el ROI
        try:
            L = load_league(code)[["date", "home", "away", "odds_h", "odds_d", "odds_a"]]
            O = D[["date", "home", "away"]].merge(L, on=["date", "home", "away"], how="left")[["odds_h", "odds_d", "odds_a"]].to_numpy(float)
        except Exception:
            O = np.full((len(D), 3), np.nan)
        # totales: modelo puro desde λ, μ, ρ mezclado con la frecuencia previa de la liga
        o25, btts = [], []
        for r in D.itertuples():
            mk = markets(score_matrix_from(r.lam, r.mu, r.rho))
            o25.append(mk["over_2.5"]), btts.append(mk["btts"])
        y_o = ((D.hg + D.ag) > 2.5).astype(float).to_numpy()
        y_b = ((D.hg > 0) & (D.ag > 0)).astype(float).to_numpy()
        f_o = pd.Series(y_o).shift().expanding().mean().fillna(0.5).to_numpy()
        f_b = pd.Series(y_b).shift().expanding().mean().fillna(0.5).to_numpy()
        p_o = W_TOTALS * np.array(o25) + (1 - W_TOTALS) * f_o
        p_b = W_TOTALS * np.array(btts) + (1 - W_TOTALS) * f_b
        filas[code] = (pub, mod, mkt, y, O, p_o, y_o, p_b, y_b)
    juntar = lambda i: np.concatenate([v[i] for v in filas.values()])
    grupos = {**{NOMBRE[c]: v for c, v in filas.items()},
              "Todas": tuple(juntar(i) for i in range(9))}
    for liga, (pub, mod, mkt, y, O, p_o, y_o, p_b, y_b) in grupos.items():
        pb, yb = binarias_1x2(pub, y)
        cal += calib_rows("Histórico", "1X2", liga, pb, yb)
        fav, val, n_roi, n_val = roi(pub, mod, y, O)
        met.append(metric_row("Histórico", "1X2", liga, pb, yb, {
            "rps": round(rps(pub, y), 4), "acierto": round(float((pub.argmax(1) == y).mean()), 4),
            "roi_favorito": None if fav is None else round(fav, 4), "n_roi": n_roi,
            "roi_valor": None if val is None else round(val, 4), "n_valor": n_val, "n": int(len(y))}))
        mb, yb2 = binarias_1x2(mod, y)
        cal += calib_rows("Histórico", "1X2 (modelo solo)", liga, mb, yb2)
        met.append(metric_row("Histórico", "1X2 (modelo solo)", liga, mb, yb2,
                              {"rps": round(rps(mod, y), 4), "acierto": round(float((mod.argmax(1) == y).mean()), 4), "n": int(len(y))}))
        for nombre, p, yy in (("Más de 2.5 goles", p_o, y_o), ("Ambos marcan", p_b, y_b)):
            cal += calib_rows("Histórico", nombre, liga, p, yy)
            met.append(metric_row("Histórico", nombre, liga, p, yy, {"acierto": round(float(((p >= .5) == (yy == 1)).mean()), 4)}))
    return cal, met


def en_vivo():
    cal, met = [], []
    pe = DATA_DIR / "dashboard" / "evaluados.json"
    if not pe.exists():
        return cal, met
    E = pd.DataFrame(json.loads(pe.read_text(encoding="utf-8")))
    if E.empty:
        return cal, met
    y = E.resultado.map({"Local": 0, "Empate": 1, "Visitante": 2}).to_numpy()
    E = E[~pd.isna(y)].copy()
    E["y"] = E.resultado.map({"Local": 0, "Empate": 1, "Visitante": 2}).astype(int)
    # cuotas guardadas y probabilidad del modelo de la última publicación antes del partido
    R = pd.read_csv(DATA_DIR / "registro_pronosticos.csv")
    R = ultima_previa(R)  # última publicación ANTERIOR a la hora de inicio (regla de la auditoría P0)
    R["partido_id"] = R.liga + "|" + R.local + "|" + R.visitante + "|" + R.fecha_partido.astype(str)
    E = E.merge(R[["partido_id", "cuota_l", "cuota_e", "cuota_v", "p_modelo_l", "p_modelo_e", "p_modelo_v"]], on="partido_id", how="left")
    # cuotas de cierre (football-data) para el CLV (3-dic-2026)
    cierre = []
    for code in E.partido_id.str.split("|").str[0].unique():
        try:
            L = load_league(code)[["date", "home", "away", "odds_h", "odds_d", "odds_a"]].copy()
        except BaseException:
            continue
        L["code"] = code
        cierre.append(L)
    if cierre:
        C = pd.concat(cierre)
        pid = E.partido_id.str.split("|", expand=True)
        E["_code"], E["_h"], E["_a"], E["_f"] = pid[0], pid[1], pid[2], pd.to_datetime(pid[3])
        C = C.rename(columns={"code": "_code", "home": "_h", "away": "_a", "odds_h": "cierre_l", "odds_d": "cierre_e",
                              "odds_a": "cierre_v"})
        M = E[["partido_id", "_code", "_h", "_a", "_f"]].merge(C, on=["_code", "_h", "_a"])
        M = M[(M.date - M._f).dt.days.abs() <= 3].drop_duplicates("partido_id")
        E = E.merge(M[["partido_id", "cierre_l", "cierre_e", "cierre_v"]], on="partido_id", how="left")
    else:
        E["cierre_l"] = E["cierre_e"] = E["cierre_v"] = np.nan
    for liga, g in [("Todas", E), *E.groupby("liga")]:
        P = g[["p_local", "p_empate", "p_visita"]].to_numpy(float)
        Pm = g[["p_modelo_l", "p_modelo_e", "p_modelo_v"]].to_numpy(float)
        Pm = np.where(np.isfinite(Pm), Pm, P)
        yy = g.y.to_numpy(int)
        pb, yb = binarias_1x2(P, yy)
        cal += calib_rows("En vivo", "1X2", liga, pb, yb)
        fav, val, n_roi, n_val = roi(P, Pm, yy, g[["cuota_l", "cuota_e", "cuota_v"]].to_numpy(float))
        c_m, c_p, c_n = clv(Pm, g[["cuota_l", "cuota_e", "cuota_v"]].to_numpy(float),
                            g[["cierre_l", "cierre_e", "cierre_v"]].to_numpy(float))
        met.append(metric_row("En vivo", "1X2", liga, pb, yb, {
            "rps": round(rps(P, yy), 4), "acierto": round(float((P.argmax(1) == yy).mean()), 4), "n": int(len(yy)),
            "roi_favorito": None if fav is None else round(fav, 4), "n_roi": n_roi,
            "roi_valor": None if val is None else round(val, 4), "n_valor": n_val,
            "clv_valor": None if c_m is None else round(c_m, 4), "clv_positivo": None if c_p is None else round(c_p, 4),
            "n_clv": c_n}))
        for nombre, cp, cy in (("Más de 2.5 goles", "p_mas_2_5", "mas_2_5"), ("Ambos marcan", "p_ambos", "ambos"),
                               ("Selección destacada", "p_recomendacion", "recomendacion_ok")):
            h = g.dropna(subset=[cp, cy])
            if h.empty:
                continue
            p, yy2 = h[cp].astype(float).to_numpy(), h[cy].astype(float).to_numpy()
            cal += calib_rows("En vivo", nombre, liga, p, yy2)
            met.append(metric_row("En vivo", nombre, liga, p, yy2, {"acierto": round(float(((p >= .5) == (yy2 == 1)).mean()), 4)}))
    return cal, met


def main():
    c1, m1 = historico()
    c2, m2 = en_vivo()
    out = DATA_DIR / "dashboard"
    (out / "calibracion.json").write_text(json.dumps(c1 + c2, ensure_ascii=False), encoding="utf-8")
    (out / "metricas.json").write_text(json.dumps(m1 + m2, ensure_ascii=False), encoding="utf-8")
    for m in m1 + m2:
        if m["liga"] == "Todas":
            print(f"{m['origen']:9s} {m['mercado']:20s} n={m['n']:5d} Brier {m['brier']:.4f} log loss {m['log_loss']:.4f}"
                  + (f" RPS {m['rps']:.4f}" if m["rps"] else "")
                  + (f" · ROI favorito {m['roi_favorito']:+.1%} ({m['n_roi']})" if m["roi_favorito"] is not None else "")
                  + (f" · ROI valor {m['roi_valor']:+.1%} ({m['n_valor']})" if m["roi_valor"] is not None else "")
                  + (f" · CLV valor {m['clv_valor']:+.1%}, {m['clv_positivo']:.0%} a favor ({m['n_clv']})"
                     if m.get("clv_valor") is not None else ""))


if __name__ == "__main__":
    main()
