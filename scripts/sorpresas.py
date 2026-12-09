"""Sorpresas: qué no ven el mercado ni el modelo (9-dic-2026, a pedido del usuario).

1. Arma una tabla de partidos 2023-2026 con cuotas de cierre y apertura (ligas europeas, copas europeas y copas
   nacionales de los pools de europa.COPAS_POOL), la probabilidad del modelo publicada en el backtest walk-forward
   (backtest_dump/bt_*.csv, columna enst_*) y, de ESPN, quién anotó primero y las rojas.
2. Calcula factores que se conocen ANTES del partido: descanso y carga, partido europeo antes o después, movimiento
   de la línea (apertura a cierre), suerte reciente (puntos y goles por encima de lo que daban cuotas y tiros a
   puerta), fase de la temporada, recién ascendidos.
3. Mide si cada factor agrega información a la probabilidad del mercado (y a la del modelo): regresión logística con
   la probabilidad como offset, ajustada en temporadas anteriores y evaluada en la última (log-loss fuera de muestra).
4. Describe las sorpresas grandes (favorito de 60%+ que no gana): cuántas llevan roja o gol temprano del débil.

Uso: python3 scripts/sorpresas.py [--salida datos/sorpresas]
"""
import argparse, glob, json, math, sys
from pathlib import Path
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
DATOS = RAIZ / "datos"
POOLS = ["UCL", "FAC", "CDR", "CIT", "SCC", "CRB"]          # contienen las ligas de cada país + copas
EXTRA = ["E1", "E2", "E3", "D2", "SP2", "I2", "F2", "SC1", "SC2", "SC3", "ARG", "BRA", "MEX", "USA"]
COPAS = {"UCL", "UEL", "UECL", "FAC", "CDR", "CIT", "SCC", "CRB"}


def cargar():
    fr = []
    for c in POOLS + EXTRA:
        p = DATOS / f"{c}.csv"
        if p.exists():
            fr.append(pd.read_csv(p, low_memory=False))
    d = pd.concat(fr, ignore_index=True)
    d = d.drop_duplicates(["date", "home", "away"]).copy()
    d["date"] = pd.to_datetime(d["date"])
    d = d[d.hg.notna() & d.ag.notna()].sort_values("date").reset_index(drop=True)
    # temporada europea (julio a junio) a partir de la fecha: las columnas season vienen con formatos distintos
    d["season"] = np.where(d.date.dt.month >= 7, d.date.dt.year, d.date.dt.year - 1)
    return d


def probs(h, x, a):
    inv = 1 / h + 1 / x + 1 / a
    return (1 / h) / inv, (1 / x) / inv, (1 / a) / inv


def factores(d):
    d = d.copy()
    d["y"] = np.where(d.hg > d.ag, 0, np.where(d.hg == d.ag, 1, 2))
    ok = d.odds_h.notna() & d.odds_d.notna() & d.odds_a.notna()
    d.loc[ok, "m1"], d.loc[ok, "mx"], d.loc[ok, "m2"] = probs(d.odds_h[ok], d.odds_d[ok], d.odds_a[ok])
    ok2 = ok & d.open_h.notna() & d.open_a.notna() & d.open_d.notna()
    d.loc[ok2, "o1"], d.loc[ok2, "ox"], d.loc[ok2, "o2"] = probs(d.open_h[ok2], d.open_d[ok2], d.open_a[ok2])
    d["copa"] = d.league.isin(COPAS)

    # --- historial por equipo (todas las competiciones del pool) ---
    largo = pd.concat([
        pd.DataFrame({"i": d.index, "date": d.date, "eq": d.home, "lado": "h", "gf": d.hg, "gc": d.ag,
                      "sf": d.h_sot, "sc": d.a_sot, "pe": d.m1 * 3 + d.mx, "comp": d.league}),
        pd.DataFrame({"i": d.index, "date": d.date, "eq": d.away, "lado": "a", "gf": d.ag, "gc": d.hg,
                      "sf": d.a_sot, "sc": d.h_sot, "pe": d.m2 * 3 + d.mx, "comp": d.league})]).sort_values(["eq", "date"])
    largo["pts"] = np.where(largo.gf > largo.gc, 3, np.where(largo.gf == largo.gc, 1, 0))
    g = largo.groupby("eq", sort=False)
    largo["descanso"] = (largo.date - g.date.shift(1)).dt.days
    largo["sig"] = (g.date.shift(-1) - largo.date).dt.days
    largo["sig_copa"] = g.comp.shift(-1).isin(["UCL", "UEL", "UECL"])
    largo["ant_copa"] = g.comp.shift(1).isin(["UCL", "UEL", "UECL"])
    # suerte reciente: puntos sobre lo esperado por el mercado y goles sobre tiros a puerta (últimos 5, sin el actual)
    for col, base in (("pts", "pe"),):
        largo["lucky_pts"] = g.apply(lambda t: (t.pts - t.pe).shift(1).rolling(5, min_periods=3).sum()).reset_index(level=0, drop=True)
    largo["conv"] = g.apply(lambda t: (t.gf.shift(1).rolling(6, min_periods=4).sum() - 0.31 * t.sf.shift(1).rolling(6, min_periods=4).sum())).reset_index(level=0, drop=True)
    largo["conv_c"] = g.apply(lambda t: (t.gc.shift(1).rolling(6, min_periods=4).sum() - 0.31 * t.sc.shift(1).rolling(6, min_periods=4).sum())).reset_index(level=0, drop=True)
    largo["racha"] = g.apply(lambda t: t.pts.shift(1).rolling(5, min_periods=3).mean()).reset_index(level=0, drop=True)
    largo["carga14"] = g.apply(lambda t: t.set_index("date").pts.rolling("14D").count().values - 1).explode().astype(float).values \
        if False else np.nan
    for lado in ("h", "a"):
        s = largo[largo.lado == lado].set_index("i")
        for c in ("descanso", "sig", "sig_copa", "ant_copa", "lucky_pts", "conv", "conv_c", "racha"):
            d[f"{c}_{lado}"] = s[c]
    # fase de temporada: número de jornada aproximado por liga y temporada
    liga = ~d.copa
    d["jornada"] = np.nan
    d.loc[liga, "jornada"] = d[liga].groupby(["league", "season"]).cumcount() / d[liga].groupby(["league", "season"]).home.transform("size")
    return d


def logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def _ajuste(y, off, x=None):
    """Logística con offset por Newton: devuelve (params, errores estándar)."""
    X = np.ones((len(y), 1)) if x is None else np.column_stack([np.ones(len(y)), x])
    b = np.zeros(X.shape[1])
    for _ in range(50):
        p = 1 / (1 + np.exp(-(off + X @ b)))
        W = p * (1 - p)
        H = X.T @ (X * W[:, None]); g = X.T @ (y - p)
        paso = np.linalg.solve(H, g); b += paso
        if np.abs(paso).max() < 1e-8:
            break
    return b, np.sqrt(np.diag(np.linalg.inv(H)))


def prueba(df, prob, y, x, nombre):
    """y binaria, prob la probabilidad base (mercado o modelo), x el factor. Ajusta en temporadas < última y evalúa
    en la última: devuelve coef (con z) y la mejora de log-loss fuera de muestra por 1000 partidos."""
    t = df[[prob, y, x, "season"]].dropna()
    if len(t) < 400:
        return None
    ult = t.season.max()
    tr, te = t[t.season < ult], t[t.season == ult]
    if len(te) < 150 or len(tr) < 300:
        return None
    mu, sd = tr[x].mean(), tr[x].std()
    if not sd or not np.isfinite(sd) or tr[x].nunique() < 2:
        return None
    xtr, xte = ((tr[x] - mu) / sd).values, ((te[x] - mu) / sd).values
    b, se = _ajuste(tr[y].values.astype(float), logit(tr[prob].values), xtr)
    b0, _ = _ajuste(tr[y].values.astype(float), logit(tr[prob].values))
    pe = 1 / (1 + np.exp(-(logit(te[prob].values) + b[0] + b[1] * xte)))
    p0 = 1 / (1 + np.exp(-(logit(te[prob].values) + b0[0])))
    yy = te[y].values
    ll = lambda p: -np.mean(yy * np.log(p) + (1 - yy) * np.log(1 - p))
    return {"factor": nombre, "n": len(t), "coef": round(float(b[1]), 3), "z": round(float(b[1] / se[1]), 1),
            "mejora_ll_x1000": round(float((ll(p0) - ll(pe)) * 1000), 2)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=str(DATOS / "sorpresas"))
    a = ap.parse_args()
    out = Path(a.salida); out.mkdir(parents=True, exist_ok=True)
    d = factores(cargar())
    d = d[d.m1.notna()].copy()

    # modelo publicado en el backtest walk-forward
    bt = []
    for f in glob.glob(str(DATOS / "backtest_dump" / "bt_*.csv")):
        b = pd.read_csv(f)
        if "enst_1" in b:
            bt.append(b[["date", "home", "away", "enst_1", "enst_x", "enst_2"]])
    bt = pd.concat(bt).drop_duplicates(["date", "home", "away"])
    bt["date"] = pd.to_datetime(bt.date)
    d = d.merge(bt, on=["date", "home", "away"], how="left")

    # ESPN: primer gol y rojas
    try:
        sys.path.insert(0, "/home/user/pronos/herramientas")
        import eventos_espn as ee
        cr = ee.Cruce(DATOS, ee.eventos(DATOS, {2023, 2024, 2025, 2026}))
        ev = [cr.buscar(r.league, r.date.strftime("%Y-%m-%d"), r.home, r.away, int(r.hg), int(r.ag)) if r.league in ee.SLUG else None
              for r in d.itertuples()]
        d["pg"] = [x["pg"] if x else None for x in ev]
        d["rl"] = [x["rl"] if x else np.nan for x in ev]
        d["rv"] = [x["rv"] if x else np.nan for x in ev]
    except Exception as e:
        print("sin eventos ESPN:", e)
        d["pg"], d["rl"], d["rv"] = None, np.nan, np.nan

    # favorito según el mercado (local o visita)
    fav_local = d.m1 >= d.m2
    d["p_fav"] = np.where(fav_local, d.m1, d.m2)
    d["p_fav_mod"] = np.where(fav_local, d.enst_1, d.enst_2)
    d["p_fav_open"] = np.where(fav_local, d.o1, d.o2)
    d["fav_gana"] = np.where(fav_local, d.y == 0, d.y == 2).astype(int)
    pick = lambda c: np.where(fav_local, d[f"{c}_h"], d[f"{c}_a"])
    pick_d = lambda c: np.where(fav_local, d[f"{c}_a"], d[f"{c}_h"])
    d["deriva"] = d.p_fav - d.p_fav_open                       # >0: el dinero entró al favorito
    d["descanso_dif"] = np.clip(pick("descanso"), 0, 14) - np.clip(pick_d("descanso"), 0, 14)
    d["fav_poco_descanso"] = (pick("descanso") <= 3).astype(float)
    d["fav_copa_despues"] = ((pick("sig") <= 4) & pick("sig_copa").astype(bool) & ~d.copa).astype(float)
    d["fav_copa_antes"] = ((pick("descanso") <= 4) & pick("ant_copa").astype(bool) & ~d.copa).astype(float)
    d["fav_suerte_pts"] = pick("lucky_pts")
    d["deb_suerte_pts"] = pick_d("lucky_pts")
    d["fav_conv"] = pick("conv")              # goles a favor por encima de lo que dan sus tiros a puerta
    d["fav_conv_c"] = pick("conv_c")          # goles en contra por encima de lo que dan los tiros que recibe
    d["deb_racha"] = pick_d("racha")
    d["fav_racha"] = pick("racha")
    d["final_temporada"] = (d.jornada >= 0.8).astype(float).where(d.jornada.notna())
    d["inicio_temporada"] = (d.jornada <= 0.12).astype(float).where(d.jornada.notna())
    d["fav_visita"] = (~fav_local).astype(float)
    d["copa_f"] = d.copa.astype(float)
    d["roja_fav"] = np.where(fav_local, d.rl, d.rv)
    d["roja_deb"] = np.where(fav_local, d.rv, d.rl)
    d["deb_primero"] = np.where(d.pg.isna(), np.nan, np.where(fav_local, d.pg == "V", d.pg == "L")).astype(float)

    # ---------- 1) sorpresas grandes y cómo pasaron ----------
    gr = d[d.p_fav >= 0.60]
    sor = gr[gr.fav_gana == 0]
    con_ev = gr[gr.deb_primero.notna()]
    res = {"partidos": int(len(d)), "con_modelo": int(d.enst_1.notna().sum()),
           "favoritos_60": int(len(gr)), "fav60_no_gana": int(len(sor)),
           "fav60_no_gana_pct": round(100 * len(sor) / len(gr), 1),
           "esperado_pct": round(100 * (1 - gr.p_fav.mean()), 1)}
    if len(con_ev):
        s2 = con_ev[con_ev.fav_gana == 0]; g2 = con_ev[con_ev.fav_gana == 1]
        res["mecanismos"] = {
            "debil_anota_primero_en_sorpresas_pct": round(100 * s2.deb_primero.mean(), 1),
            "debil_anota_primero_cuando_gana_fav_pct": round(100 * g2.deb_primero.mean(), 1),
            "roja_al_favorito_en_sorpresas_pct": round(100 * (s2.roja_fav > 0).mean(), 1),
            "roja_al_favorito_cuando_gana_pct": round(100 * (g2.roja_fav > 0).mean(), 1),
            "fav_gana_si_anota_primero_pct": round(100 * con_ev[con_ev.deb_primero == 0].fav_gana.mean(), 1),
            "fav_gana_si_el_debil_anota_primero_pct": round(100 * con_ev[con_ev.deb_primero == 1].fav_gana.mean(), 1),
            "fav_gana_con_roja_propia_pct": round(100 * con_ev[con_ev.roja_fav > 0].fav_gana.mean(), 1),
            "n": int(len(con_ev))}
    # calibración del mercado por tramo (sesgo favorito / no favorito)
    d["tramo"] = pd.cut(d.p_fav, [0.33, 0.45, 0.55, 0.65, 0.75, 0.85, 1.0])
    cal = d.groupby("tramo", observed=True).agg(n=("fav_gana", "size"), p_media=("p_fav", "mean"), real=("fav_gana", "mean"),
                                                 p_modelo=("p_fav_mod", "mean")).round(3)
    res["calibracion_mercado"] = cal.reset_index().astype({"tramo": str}).to_dict("records")
    # ---------- 2) factores previos: ¿agregan información al mercado / al modelo? ----------
    facts = ["deriva", "descanso_dif", "fav_poco_descanso", "fav_copa_despues", "fav_copa_antes", "fav_suerte_pts",
             "deb_suerte_pts", "fav_conv", "fav_conv_c", "fav_racha", "deb_racha", "final_temporada", "inicio_temporada",
             "fav_visita", "copa_f"]
    print({f: (round(float(d[f].mean()), 3), int(d[f].notna().sum())) for f in facts})
    filas = []
    for f in facts:
        for base, col in (("mercado", "p_fav"), ("modelo", "p_fav_mod")):
            try:
                r = prueba(d, col, "fav_gana", f, f)
            except np.linalg.LinAlgError:
                r = None
            if r:
                r["base"] = base; filas.append(r)
    res["factores"] = filas
    # ---------- 3) empates: el resultado que más sorprende ----------
    d["empate"] = (d.y == 1).astype(int)
    filas_x = []
    for f in ["deriva", "fav_copa_despues", "final_temporada", "fav_poco_descanso", "copa_f"]:
        try:
            r = prueba(d, "mx", "empate", f, f)
        except np.linalg.LinAlgError:
            r = None
        if r:
            r["base"] = "mercado (empate)"; filas_x.append(r)
    res["factores_empate"] = filas_x
    json.dump(res, open(out / "resumen.json", "w"), ensure_ascii=False, indent=1, default=str)
    d.to_csv(out / "tabla.csv.gz", index=False)
    print(json.dumps(res, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
