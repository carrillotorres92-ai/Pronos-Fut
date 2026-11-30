#!/usr/bin/env python3
"""Validación walk-forward: reentrena con datos anteriores a cada ventana y predice los
partidos siguientes, sin mirar el futuro. Compara Dixon-Coles, Elo, los ensambles (con y
sin tiros a puerta), una línea base (frecuencias históricas) y el mercado (si hay cuotas).
Si la liga tiene estadísticas, evalúa también córners, tiros a puerta y mercados por mitad.

Métricas (menor es mejor salvo acierto): log loss, Brier, RPS (estándar en fútbol).

Ejemplos:
    python scripts/backtest.py --league E0
    python scripts/backtest.py --league MEX --test-matches 300 --refit-days 14
"""
import argparse
import json
from datetime import date

import numpy as np
import pandas as pd

from europa import CON_INFERIOR, COPAS_POOL, INFERIOR, a_inferior, equipos_liga
from fd_common import DATA_DIR, league_name, load_league, played
from models import blend, implied_probs, markets, score_matrix_from
from stat_models import ALPHA, TEAM_WEIGHT, W_TOTALS, MatchModel, xi_for


def metrics(P: np.ndarray, y: np.ndarray) -> dict:
    """P: (n,3) probs [local, empate, visitante]; y: índice real 0/1/2."""
    Y = np.eye(3)[y]
    ll = -np.log(np.clip(P[np.arange(len(y)), y], 1e-12, None)).mean()
    brier = ((P - Y) ** 2).sum(1).mean()
    cP, cY = np.cumsum(P, 1)[:, :2], np.cumsum(Y, 1)[:, :2]
    rps = ((cP - cY) ** 2).sum(1).mean() / 2
    acc = (P.argmax(1) == y).mean()
    return {"log_loss": ll, "brier": brier, "rps": rps, "acierto": acc}


def binary_ll(p, t) -> float:
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    t = np.asarray(t, float)
    return float(-np.mean(t * np.log(p) + (1 - t) * np.log(1 - p)))


def calibration(p: np.ndarray, hit: np.ndarray, bins=(0, .2, .35, .5, .65, .8, 1.0)) -> pd.DataFrame:
    cut = pd.cut(p, bins, include_lowest=True)
    t = pd.DataFrame({"bin": cut, "p": p, "hit": hit}).groupby("bin", observed=True)
    return t.agg(n=("p", "size"), prob_media=("p", "mean"), frecuencia_real=("hit", "mean"))


def p1x2(lam, mu, rho):
    mk = markets(score_matrix_from(lam, mu, rho))
    return (mk["p_home"], mk["p_draw"], mk["p_away"]), mk["over_2.5"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--league", required=True)
    ap.add_argument("--test-matches", type=int, default=0,
                    help="Partidos a evaluar (def.: última temporada completa o 40%% de los datos)")
    ap.add_argument("--refit-days", type=int, default=7)
    ap.add_argument("--xi", type=float, default=None, help="Decaimiento temporal por día (def. el de la liga)")
    ap.add_argument("--w-dc", type=float, default=0.65)
    ap.add_argument("--alpha", type=float, default=ALPHA,
                    help="Peso de Dixon-Coles frente a tiros a puerta en los goles esperados")
    ap.add_argument("--w-tot", type=float, default=W_TOTALS,
                    help="Peso del modelo frente a la frecuencia de la liga en mercados de totales")
    ap.add_argument("--json", action="store_true",
                    help="Guardar el resumen en futbol_data/<LIGA>_backtest.json (lo usa dashboard_export.py)")
    ap.add_argument("--dump", help="CSV con las probabilidades 1X2 de cada componente por partido (para stacking.py)")
    a = ap.parse_args()
    if a.xi is None:
        a.xi = xi_for(a.league)

    df = played(load_league(a.league)).sort_values("date").reset_index(drop=True)
    code = a.league.upper()
    cup = code in COPAS_POOL  # conjunto de la copa: se entrena con todo y se evalúa solo la copa
    inferior = code in CON_INFERIOR
    if cup:
        seasons = sorted(df.season.unique())
        ucl = df[(df.league == code) & (df.season >= seasons[-3])]
        start = int(ucl.index[0]) if a.test_matches == 0 else int(df.index[df.league == code][-a.test_matches])
    elif a.test_matches:
        start = len(df) - a.test_matches
    else:
        seasons = df.season.unique()
        start = int(df.index[df.season == seasons[-2]][0]) if len(seasons) >= 3 else int(len(df) * 0.6)
        if df.season.iloc[-1] == seasons[-1] and (df.season == seasons[-1]).sum() > 150:
            start = int(df.index[df.season == seasons[-1]][0])
    start = max(start, 200)
    test = df.iloc[start:]
    if cup:
        test = test[test.league == code]
    print(f"{a.league.upper()} {league_name(a.league)}: entrenando con datos previos y evaluando "
          f"{len(test)} partidos ({test.date.min():%Y-%m-%d} a {test.date.max():%Y-%m-%d}), "
          f"reentrenando cada {a.refit_days} días…")

    rows = []
    t0 = test.date.min()
    while t0 <= test.date.max():
        t1 = t0 + pd.Timedelta(days=a.refit_days)
        train = df[df.date < t0]
        win = test[(test.date >= t0) & (test.date < t1)]
        if inferior and len(win):
            # equipos sin liga en los datos previos -> un solo equipo de categoría inferior;
            # se evalúan solo los partidos con al menos un equipo de liga
            dom = equipos_liga(train, code)
            train, win = a_inferior(train, dom), a_inferior(win, dom)
            win = win[(win.home != INFERIOR) | (win.away != INFERIOR)]
        if len(win):
            mm = MatchModel(xi=a.xi, w_dc=a.w_dc, alpha=a.alpha, w_totals=a.w_tot).fit(
                train, ref_date=t0, freq_df=train[train.league == code] if cup else None)
            tb = mm._train  # partidos de los que sale la línea base (en Champions, solo los de Champions)
            tg = tb.hg + tb.ag
            base = {"1x2": ((tb.hg > tb.ag).mean(), (tb.hg == tb.ag).mean(), (tb.hg < tb.ag).mean()),
                    "o25": (tg > 2.5).mean()}
            if mm.corners is not None:
                cl = mm.corner_lines[1]
                base["corners"] = ((tb.h_corners + tb.a_corners).dropna() > cl).mean()
            if mm.sot is not None:
                sl = mm.sot_lines[1]
                base["sot"] = ((tb.h_sot + tb.a_sot).dropna() > sl).mean()
            for attr, key, hc, ac, lines in (("fouls", "f", "h_fouls", "a_fouls", "foul_lines"),
                                             ("yellows", "y", "h_yellow", "a_yellow", "yellow_lines")):
                if getattr(mm, attr) is not None:
                    base[key] = ((tb[hc] + tb[ac]).dropna() > getattr(mm, lines)[1]).mean()
            if mm.h1 is not None:
                ht = tb.dropna(subset=["hthg"])
                base["ht"] = ((ht.hthg > ht.htag).mean(), (ht.hthg == ht.htag).mean(), (ht.hthg < ht.htag).mean())
                base["1t05"] = ((ht.hthg + ht.htag) > 0.5).mean()
                base["1t15"] = ((ht.hthg + ht.htag) > 1.5).mean()
                base["2t15"] = ((ht.hg - ht.hthg + ht.ag - ht.htag) > 1.5).mean()
            for r in win.itertuples():
                if r.home not in mm.dc.attack or r.away not in mm.dc.attack:
                    continue  # equipo sin historial previo
                lam_dc, mu_dc = mm.dc.expected_goals(r.home, r.away)
                row = {"date": r.date, "y": 0 if r.hg > r.ag else 1 if r.hg == r.ag else 2,
                       "home": r.home, "away": r.away, "hg": int(r.hg), "ag": int(r.ag),
                       "o25": int(r.hg + r.ag > 2.5), "rho": mm.dc.rho,
                       "lam_dc": lam_dc, "mu_dc": mu_dc, "lam_s": np.nan, "mu_s": np.nan,
                       "elo": mm.elo.probs(r.home, r.away), "base": base["1x2"], "base_o25": base["o25"],
                       "mkt": implied_probs(r.odds_h, r.odds_d, r.odds_a),
                       "mkt_open": implied_probs(r.open_h, r.open_d, r.open_a),
                       "odds": (r.odds_h, r.odds_d, r.odds_a), "odds_open": (r.open_h, r.open_d, r.open_a)}
                if mm.sot is not None and mm.sot.known(r.home) and mm.sot.known(r.away):
                    sh, sa = mm.sot.expected(r.home, r.away)
                    row["lam_s"], row["mu_s"] = mm.conv[0] * sh, mm.conv[1] * sa
                    if pd.notna(r.h_sot):
                        row["sot_hit"] = int(r.h_sot + r.a_sot > mm.sot_lines[1])
                        row["sot_p"] = mm.sot.lines(r.home, r.away, [mm.sot_lines[1]],
                                                    TEAM_WEIGHT["tiros_puerta"])["over"][mm.sot_lines[1]]
                        row["sot_base"], row["sot_line"] = base["sot"], mm.sot_lines[1]
                if mm.corners is not None and pd.notna(r.h_corners):
                    cl = mm.corner_lines[1]
                    row["c_hit"] = int(r.h_corners + r.a_corners > cl)
                    row["c_p"] = mm.corners.lines(r.home, r.away, [cl], TEAM_WEIGHT["corners"])["over"][cl]
                    row["c_base"], row["c_line"] = base["corners"], cl
                for attr, key, hv_, av_, lines, tw in (("fouls", "f", r.h_fouls, r.a_fouls, "foul_lines", "faltas"),
                                                       ("yellows", "y", r.h_yellow, r.a_yellow, "yellow_lines", "amarillas")):
                    model = getattr(mm, attr)
                    if model is not None and pd.notna(hv_) and pd.notna(av_):
                        ln = getattr(mm, lines)[1]
                        # árbitro designado (solo faltas y donde los datos lo traen)
                        f = mm.ref_fouls.factor(getattr(r, "referee", None)) \
                            if key == "f" and mm.ref_fouls is not None else 1.0
                        row[f"{key}_hit"] = int(hv_ + av_ > ln)
                        row[f"{key}_p"] = model.lines(r.home, r.away, [ln], TEAM_WEIGHT[tw], f)["over"][ln]
                        row[f"{key}_base"], row[f"{key}_line"] = base[key], ln
                if mm.h1 is not None and pd.notna(r.hthg):
                    lam, mu = mm.goals(r.home, r.away)
                    hv = mm.halves(r.home, r.away, lam, mu)
                    row["ht_y"] = 0 if r.hthg > r.htag else 1 if r.hthg == r.htag else 2
                    row["ht_p"], row["ht_base"] = hv["ht_1x2"], base["ht"]
                    g1, g2 = r.hthg + r.htag, r.hg - r.hthg + r.ag - r.htag
                    for k, hit in (("1t_over_0.5", g1 > 0.5), ("1t_over_1.5", g1 > 1.5), ("2t_over_1.5", g2 > 1.5)):
                        row[k] = hv[k]
                        row[k + "_hit"] = int(hit)
                    row["1t_over_0.5_base"], row["1t_over_1.5_base"], row["2t_over_1.5_base"] = \
                        base["1t05"], base["1t15"], base["2t15"]
                rows.append(row)
        t0 = t1

    R = pd.DataFrame(rows)
    y = R.y.to_numpy()
    has_s = R.lam_s.notna().to_numpy()

    def goal_probs(alpha):
        lam = np.where(has_s, alpha * R.lam_dc + (1 - alpha) * R.lam_s.fillna(0), R.lam_dc)
        mu = np.where(has_s, alpha * R.mu_dc + (1 - alpha) * R.mu_s.fillna(0), R.mu_dc)
        out = [p1x2(l, m, rh) for l, m, rh in zip(lam, mu, R.rho)]
        return np.array([o[0] for o in out]), np.array([o[1] for o in out])

    P = {"base": np.vstack(R.base.to_numpy()), "elo": np.vstack(R.elo.to_numpy())}
    P["dc"], o25_dc = goal_probs(1.0)
    P["ens"] = np.array([blend(d, e, a.w_dc) for d, e in zip(P["dc"], P["elo"])])
    names = {"base": "Línea base (frecuencias)", "elo": "Elo", "dc": "Dixon-Coles",
             "ens": f"Ensamble DC+Elo (w_dc={a.w_dc})"}
    order = ["base", "elo", "dc", "ens"]
    tiros = has_s.mean() > 0.6
    if tiros:
        P["dct"], o25_t = goal_probs(a.alpha)
        P["enst"] = np.array([blend(d, e, a.w_dc) for d, e in zip(P["dct"], P["elo"])])
        names["dct"] = f"DC + tiros a puerta (α={a.alpha})"
        names["enst"] = f"Ensamble DC+tiros+Elo"
        order += ["dct", "enst"]
    main_key = "enst" if tiros else "ens"

    if a.dump:
        al = a.alpha if tiros else 1.0           # goles esperados como los usa el ensamble
        D = pd.DataFrame({"date": R.date, "y": y, "home": R.home, "away": R.away, "hg": R.hg, "ag": R.ag, "rho": R.rho,
                          "lam": np.where(has_s, al * R.lam_dc + (1 - al) * R.lam_s.fillna(0), R.lam_dc),
                          "mu": np.where(has_s, al * R.mu_dc + (1 - al) * R.mu_s.fillna(0), R.mu_dc)})
        for k in order + ["mkt"]:
            v = P[k] if k in P else np.array([m if m is not None else (np.nan,) * 3 for m in R.mkt])
            D[f"{k}_1"], D[f"{k}_x"], D[f"{k}_2"] = v[:, 0], v[:, 1], v[:, 2]
        D.to_csv(a.dump, index=False)
        print(f"Probabilidades por componente -> {a.dump}")

    T = pd.DataFrame({names[k]: metrics(P[k], y) for k in order}).T
    print(f"\nPartidos evaluados: {len(R)}\n\n## 1X2 (90 minutos)\n")
    print(T.round(4).to_string())

    has_mkt = R.mkt.notna().to_numpy()
    if has_mkt.mean() >= 0.3:
        Pm = np.vstack(R.loc[has_mkt, "mkt"].to_numpy())
        M = pd.DataFrame({"Mercado (cuotas sin margen)": metrics(Pm, y[has_mkt]),
                          names[main_key]: metrics(P[main_key][has_mkt], y[has_mkt]),
                          names["base"]: metrics(P["base"][has_mkt], y[has_mkt])}).T
        print(f"\nContra el mercado ({has_mkt.sum()} partidos con cuotas, {has_mkt.mean():.0%}):")
        print(M.round(4).to_string())
        gap = M.iloc[1]["rps"] / M.iloc[0]["rps"] - 1
        print(f"El modelo tiene un RPS {gap:+.1%} {'peor' if gap > 0 else 'mejor'} que el mercado.")
        # mezcla con el mercado: ¿cuánto peso conviene dar a las cuotas cuando existen?
        wg = np.round(np.arange(0, 1.01, 0.1), 1)
        rps_mix = {w: metrics((1 - w) * P[main_key][has_mkt] + w * Pm, y[has_mkt])["rps"] for w in wg}
        best_m = min(rps_mix, key=rps_mix.get)
        print("Mezcla modelo/mercado (peso del mercado → RPS): "
              + " · ".join(f"{w}: {rps_mix[w]:.4f}" for w in wg) + f"  → mejor {best_m}")
    has_open = R.mkt_open.notna().to_numpy()
    if has_open.mean() >= 0.3:
        Po = np.vstack(R.loc[has_open, "mkt_open"].to_numpy())
        rps_o = metrics(Po, y[has_open])["rps"]
        rps_m = metrics(P[main_key][has_open], y[has_open])["rps"]
        print(f"Contra la cuota previa al cierre ({has_open.sum()} partidos): mercado RPS {rps_o:.4f}, "
              f"modelo {rps_m:.4f} ({rps_m / rps_o - 1:+.1%}). El cierre incorpora más información.")

    # Simulación sin dinero: 1 unidad cuando el valor esperado del modelo es ≥ 5% (regla fija,
    # no optimizada). Sirve para medir si el modelo encuentra valor real, no para apostar.
    def simulate(odds_col):
        profit = []
        for p, odds, yy in zip(P[main_key], R[odds_col], y):
            for k in range(3):
                o = odds[k]
                if pd.notna(o) and o > 1 and p[k] * o - 1 >= 0.05:
                    profit.append(o - 1 if yy == k else -1.0)
        if not profit:
            return None
        cum = np.cumsum(profit)
        dd = float((cum - np.maximum.accumulate(np.concatenate([[0], cum]))[1:]).min())
        return len(profit), cum[-1] / len(profit), dd
    sims = [(lab, simulate(col)) for lab, col in (("cierre", "odds"), ("previa al cierre", "odds_open"))]
    sims = [(lab, s) for lab, s in sims if s]
    if sims:
        print("\nSimulación sin dinero (1 unidad si valor esperado ≥ 5%; con margen de la casa incluido):")
        for lab, (n, roi, dd) in sims:
            print(f"  cuota de {lab}: {n} apuestas, rendimiento {roi:+.1%} por unidad, peor racha {dd:+.1f} unidades")
        print("  Un rendimiento negativo es lo esperable: el mercado de cierre es muy eficiente.")

    # pesos óptimos — reportados, no aplicados automáticamente
    grid = np.round(np.arange(0, 1.01, 0.05), 2)
    rps_w = {w: metrics(w * P["dct" if tiros else "dc"] + (1 - w) * P["elo"], y)["rps"] for w in grid}
    best_w = min(rps_w, key=rps_w.get)
    print(f"\nPeso óptimo del modelo de goles frente a Elo (por RPS): w_dc={best_w} (RPS {rps_w[best_w]:.4f}).")
    if tiros:
        ag = np.round(np.arange(0, 1.01, 0.1), 1)
        res = {al: goal_probs(al) for al in ag}
        rps_a = {al: metrics(blend_arr(res[al][0], P["elo"], a.w_dc), y)["rps"] for al in ag}
        ll_a = {al: binary_ll(res[al][1], R.o25) for al in ag}
        print("α (peso DC frente a tiros a puerta) → RPS 1X2 / log loss más-menos 2.5:")
        print("  " + " · ".join(f"{al}: {rps_a[al]:.4f}/{ll_a[al]:.4f}" for al in ag))
        print(f"  Mejor α por RPS: {min(rps_a, key=rps_a.get)}; por más/menos 2.5: {min(ll_a, key=ll_a.get)} "
              "(1 = solo goles, 0 = solo tiros a puerta).")

    print(f"\n## Mercados de goles, córners, tiros y mitades (log loss; menor es mejor)\n")
    wt = a.w_tot
    # (mercado, prob. modelo puro, prob. línea base, acierto); totales → final = mezcla con la base
    src = [("Más de 2.5 goles", o25_t if tiros else o25_dc, R.base_o25, R.o25)]
    for key, label in (("c", "Más de {} córners"), ("sot", "Más de {} tiros a puerta"),
                       ("f", "Más de {} faltas"), ("y", "Más de {} amarillas")):
        if f"{key}_hit" in R:
            s = R.dropna(subset=[f"{key}_hit"])
            src.append((label.format(s[f"{key}_line"].mode()[0]), s[f"{key}_p"], s[f"{key}_base"], s[f"{key}_hit"]))
    G = []
    if "ht_y" in R:
        s = R.dropna(subset=["ht_y"])
        yh = s.ht_y.astype(int).to_numpy()
        mh, bh = metrics(np.vstack(s.ht_p.to_numpy()), yh), metrics(np.vstack(s.ht_base.to_numpy()), yh)
        G.append(("1X2 al descanso", mh["log_loss"], mh["log_loss"], bh["log_loss"], len(s)))
        for k, label in (("1t_over_0.5", "1er tiempo más de 0.5"), ("1t_over_1.5", "1er tiempo más de 1.5"),
                         ("2t_over_1.5", "2º tiempo más de 1.5")):
            src.append((label, s[k], s[k + "_base"], s[k + "_hit"]))
    grid_t = np.round(np.arange(0, 1.01, 0.1), 1)
    ll_t = {w: [] for w in grid_t}
    for label, pm, pb, hit in src:
        pm, pb = np.asarray(pm, float), np.asarray(pb, float)
        G.append((label, binary_ll(pm, hit), binary_ll(wt * pm + (1 - wt) * pb, hit), binary_ll(pb, hit), len(pm)))
        for w in grid_t:
            ll_t[w].append(binary_ll(w * pm + (1 - w) * pb, hit) / binary_ll(pb, hit))
    Gd = pd.DataFrame(G, columns=["mercado", "modelo puro", "modelo final", "línea base", "n"]).set_index("mercado")
    Gd["final vs base"] = 1 - Gd["modelo final"] / Gd["línea base"]
    out = Gd.copy()
    for c in ("modelo puro", "modelo final", "línea base"):
        out[c] = out[c].map(lambda v: f"{v:.4f}")
    out["final vs base"] = out["final vs base"].map(lambda v: f"{v:+.1%}")
    print(out.to_string())
    best_t = min(ll_t, key=lambda w: np.mean(ll_t[w]))
    print(f"(totales: modelo final = {wt}·modelo + {1 - wt:.1f}·frecuencia de la liga; en este período el "
          f"mejor peso promedio sería {best_t}. Con mejora ≤ 0 el modelo no aporta en ese mercado: "
          "usar la frecuencia de la liga y decirlo.)")

    print("\nCalibración del modelo final — victoria local:")
    print(calibration(P[main_key][:, 0], (y == 0).astype(int)).round(3).to_string())
    print("\nCalibración del modelo final — empate:")
    print(calibration(P[main_key][:, 1], (y == 1).astype(int), bins=(0, .2, .25, .3, .35, 1)).round(3).to_string())
    skill = 1 - T.loc[names[main_key], "rps"] / T.loc[names["base"], "rps"]
    print(f"\nMejora del modelo final ({names[main_key]}) sobre la línea base (RPS): {skill:.1%}")
    if a.json:
        summary = {"liga": a.league.upper(), "fecha": date.today().isoformat(), "partidos": int(len(R)),
                   "rps_base": round(float(T.loc[names["base"], "rps"]), 4),
                   "rps_modelo": round(float(T.loc[names[main_key], "rps"]), 4),
                   "rps_mercado": round(float(M.iloc[0]["rps"]), 4) if has_mkt.mean() >= 0.3 else None}
        if sims:
            n, roi, dd = sims[0][1]
            summary.update({"sim_apuestas": n, "sim_rendimiento": round(float(roi), 4), "sim_peor_racha": round(dd, 1)})
        path = DATA_DIR / f"{a.league.upper()}_backtest.json"
        path.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"Resumen guardado en {path}")


def blend_arr(pg, pe, w):
    p = w * pg + (1 - w) * pe
    return p / p.sum(1, keepdims=True)


if __name__ == "__main__":
    main()
