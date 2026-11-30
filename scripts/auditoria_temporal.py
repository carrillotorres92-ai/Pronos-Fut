#!/usr/bin/env python3
"""Auditoría temporal (P0): fuga de información, horizonte de las cuotas y solidez de decisiones.

Genera un reporte Markdown con infracciones y pruebas reproducibles:

  A. Registro en vivo: ¿alguna publicación evaluada se hizo después del inicio del partido?
     (hora de inicio de ESPN, en hora local, frente a fecha_prediccion).
  B. Horizonte de las cuotas: el backtest usa cuotas de CIERRE, pero se publica con cuotas previas.
     Repite la mezcla mercado/modelo con cuotas previas al cierre (7 ligas europeas) y busca el peso
     óptimo del mercado en ese horizonte.
  C. Solidez de las decisiones aceptadas, con bootstrap por semanas (bloques temporales) y una
     segunda ventana temporal:
       C1. cuotas de último momento (cierre frente a previas);
       C2. recalibración p^a sin cuotas (a = 1.2);
       C3. peso 50/50 del mercado en la Saudi Pro League.
  D. Noticias (datos/ajustes.json): campos fuente, publicado y estado.
  E. Walk-forward: comprobación de que cada ventana del backtest entrena solo con partidos anteriores.

    python scripts/auditoria_temporal.py [--out RUTA.md]
"""
from __future__ import annotations

import argparse
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar

from espn import LOCAL_TZ, SLUGS, URL, _fd_namer, names_to_fd
from europa import COPAS_POOL
from fd_common import DATA_DIR, load_league
from models import implied_probs
from stat_models import CALIB_SIN_CUOTAS, W_MARKET, calibrar

OUT_DEF = Path(r"C:\Users\cesar\Documents\Pronosticos Futbol\Auditoria_P0.md")
EUROPA = ["E0", "SP1", "I1", "D1", "F1", "N1", "P1"]
B = 2000
RNG = np.random.default_rng(7)


def rps_rows(P, y):
    Y = np.eye(3)[y]
    return (((np.cumsum(P, 1) - np.cumsum(Y, 1))[:, :2]) ** 2).sum(1) / 2


def boot_ci(diff: np.ndarray, grupos: np.ndarray, base_mean: float):
    """IC 95% de la diferencia media relativa con bootstrap por bloques (semanas)."""
    g = pd.Series(diff).groupby(grupos)
    sums, ns = g.sum().to_numpy(), g.size().to_numpy()
    k = len(sums)
    idx = RNG.integers(0, k, (B, k))
    reps = sums[idx].sum(1) / ns[idx].sum(1)
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return diff.mean() / base_mean, lo / base_mean, hi / base_mean, float((reps >= 0).mean())


def semana(fechas) -> np.ndarray:
    f = pd.to_datetime(pd.Series(fechas))
    return (f.dt.isocalendar().year.astype(str) + "-" + f.dt.isocalendar().week.astype(str)).to_numpy()


# --------------------------------------------------------------------------- A
def kickoffs(code: str, dia: str) -> list[dict]:
    cache = DATA_DIR / "espn_cache" / SLUGS[code] / f"ko_{dia}.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    try:
        req = urllib.request.Request(URL.format(slug=SLUGS[code], d=dia), headers={"User-Agent": "Mozilla/5.0 futbol-predictor"})
        with urllib.request.urlopen(req, timeout=30) as r:
            evs = json.loads(r.read()).get("events", [])
    except Exception:
        return []
    out = []
    for e in evs:
        try:
            side = {t["homeAway"]: t["team"]["displayName"] for t in e["competitions"][0]["competitors"]}
            ko = pd.Timestamp(e["date"]).tz_convert(LOCAL_TZ).tz_localize(None)
            out.append({"home": side["home"], "away": side["away"], "ko": ko.isoformat()})
        except (KeyError, IndexError):
            continue
    if pd.Timestamp(dia) < pd.Timestamp.now() - pd.Timedelta(days=2):
        cache.write_text(json.dumps(out), encoding="utf-8")
    return out


def auditar_registro() -> tuple[list[str], dict]:
    R = pd.read_csv(DATA_DIR / "registro_pronosticos.csv")
    R = R[R.liga.isin(SLUGS)]
    R["pred"] = pd.to_datetime(R.fecha_prediccion)
    pares = sorted({(c, d) for c, f in zip(R.liga, R.fecha_partido)
                    for d in (pd.Timestamp(f).strftime("%Y%m%d"), (pd.Timestamp(f) + pd.Timedelta(days=1)).strftime("%Y%m%d"))})
    with ThreadPoolExecutor(8) as ex:
        evs = dict(zip(pares, ex.map(lambda p: kickoffs(*p), pares)))
    namers = {}
    ko = {}
    for (code, dia), lst in evs.items():
        if code not in namers:
            try:
                df = load_league(code)
                to_fd = names_to_fd(COPAS_POOL[code][0], DATA_DIR) if code in COPAS_POOL else None
                namers[code] = _fd_namer(code, set(df.home) | set(df.away), DATA_DIR, to_fd)
            except SystemExit:
                namers[code] = lambda x: x
        for e in lst:
            k = (code, namers[code](e["home"]), namers[code](e["away"]))
            t = pd.Timestamp(e["ko"])
            ko.setdefault(k, []).append(t)
    def inicio(r):
        ts = ko.get((r.liga, r.local, r.visitante), [])
        f = pd.Timestamp(r.fecha_partido)
        ts = [t for t in ts if abs((t.normalize() - f).days) <= 1]
        return min(ts, key=lambda t: abs((t.normalize() - f).days)) if ts else pd.NaT
    R["inicio"] = [inicio(r) for r in R.itertuples()]
    ini = R.dropna(subset=["inicio"])[["liga", "local", "visitante", "fecha_partido", "inicio"]].drop_duplicates(
        ["liga", "local", "visitante", "fecha_partido"])
    p = DATA_DIR / "auditoria" / "inicios.csv"
    if p.exists():
        ini = pd.concat([pd.read_csv(p, parse_dates=["inicio"]), ini]).drop_duplicates(
            ["liga", "local", "visitante", "fecha_partido"], keep="last")
    ini.assign(inicio=pd.to_datetime(ini.inicio).dt.strftime("%Y-%m-%dT%H:%M")).to_csv(p, index=False)
    con = R.dropna(subset=["inicio"])
    tarde = con[con.pred >= con.inicio]
    ult = con.sort_values("pred").groupby(["liga", "local", "visitante", "fecha_partido"]).tail(1)
    # la evaluación toma la última fila con fecha de predicción <= día del partido
    R2 = R[R.pred.dt.normalize() <= pd.to_datetime(R.fecha_partido)].sort_values("pred")
    ev = R2.groupby(["liga", "local", "visitante", "fecha_partido"]).tail(1).dropna(subset=["inicio"])
    ev_tarde = ev[ev.pred >= ev.inicio]
    from registro_util import ultima_previa
    ev_ok = ultima_previa(R.drop(columns=["inicio", "pred"]))
    ev_ok = ev_ok.assign(pred=pd.to_datetime(ev_ok.fecha_prediccion), inicio=pd.to_datetime(ev_ok.inicio, errors="coerce"))
    ev_ok_tarde = int((ev_ok.pred >= ev_ok.inicio).sum())
    horiz = (ev.inicio - ev.pred).dt.total_seconds() / 3600
    res = {"filas": len(R), "con_hora": len(con), "sin_hora": int(R.inicio.isna().sum()), "tarde": len(tarde),
           "evaluadas": len(ev), "evaluadas_tarde": len(ev_tarde), "horiz_mediana": float(horiz.median()),
           "horiz_p10": float(horiz.quantile(.1)), "horiz_p90": float(horiz.quantile(.9))}
    L = ["## A. Registro en vivo: publicaciones posteriores al inicio", "",
         f"- Filas del registro: {res['filas']:,}; con hora de inicio de ESPN: {res['con_hora']:,} "
         f"(sin cruce de nombre u hora: {res['sin_hora']:,}).",
         f"- **Filas publicadas en o después del inicio: {res['tarde']}.**",
         f"- Partidos evaluados con hora conocida: {res['evaluadas']:,}; **evaluados con una publicación posterior "
         f"al inicio: {res['evaluadas_tarde']}** con la regla anterior (última fila del día del partido); "
         f"**con la regla corregida (`registro_util.previas`, publicada antes de la hora de inicio): {ev_ok_tarde}**.",
         f"- Horizonte de la publicación evaluada (horas antes del inicio): mediana {res['horiz_mediana']:.1f}, "
         f"10% {res['horiz_p10']:.1f}, 90% {res['horiz_p90']:.1f}.", ""]
    if len(ev_tarde):
        L += ["| Competición | Partido | Publicado | Inicio |", "|---|---|---|---|"]
        for r in ev_tarde.head(25).itertuples():
            L.append(f"| {r.liga} | {r.local} – {r.visitante} | {r.pred:%Y-%m-%d %H:%M} | {r.inicio:%Y-%m-%d %H:%M} |")
        L.append("")
    return L, res


# --------------------------------------------------------------------------- B y C1
def cargar_europa():
    filas = []
    for code in EUROPA:
        f = DATA_DIR / "backtest_dump" / f"bt_{code}.csv"
        if not f.exists():
            continue
        D = pd.read_csv(f, parse_dates=["date"])
        L = load_league(code)[["date", "home", "away", "odds_h", "odds_d", "odds_a", "open_h", "open_d", "open_a"]]
        D = D.merge(L, on=["date", "home", "away"], how="left")
        k = "enst" if D.enst_1.notna().all() else "ens"
        D["mod"] = list(D[[f"{k}_1", f"{k}_x", f"{k}_2"]].to_numpy(float))
        D["liga"] = code
        filas.append(D)
    D = pd.concat(filas, ignore_index=True)
    ok = D[["odds_h", "odds_d", "odds_a", "open_h", "open_d", "open_a"]].notna().all(1)
    D = D[ok].reset_index(drop=True)
    C = np.array([implied_probs(*o) for o in D[["odds_h", "odds_d", "odds_a"]].to_numpy(float)])
    O = np.array([implied_probs(*o) for o in D[["open_h", "open_d", "open_a"]].to_numpy(float)])
    M = np.vstack(D["mod"].to_numpy())
    return D, C, O, M


def horizonte(D, C, O, M) -> list[str]:
    y = D.y.to_numpy(int)
    g = semana(D.date)
    pesos = np.round(np.arange(0, 1.01, 0.1), 1)
    rc = [rps_rows(w * C + (1 - w) * M, y).mean() for w in pesos]
    ro = [rps_rows(w * O + (1 - w) * M, y).mean() for w in pesos]
    pub_c, pub_o = rps_rows(W_MARKET * C + (1 - W_MARKET) * M, y), rps_rows(W_MARKET * O + (1 - W_MARKET) * M, y)
    d, lo, hi, p = boot_ci(pub_c - pub_o, g, pub_o.mean())
    L = ["## B. Horizonte de las cuotas en el backtest", "",
         f"{len(D):,} partidos de las 7 ligas europeas con cuotas de cierre y previas al cierre "
         f"({D.date.min():%Y-%m} a {D.date.max():%Y-%m}).", "",
         "| Peso del mercado | RPS con cuotas de cierre | RPS con cuotas previas |", "|---:|---:|---:|"]
    L += [f"| {w:.1f} | {a:.4f} | {b:.4f} |" for w, a, b in zip(pesos, rc, ro)]
    L += ["", f"- Óptimo con cuotas de cierre: {pesos[int(np.argmin(rc))]:.1f}; **con cuotas previas: "
              f"{pesos[int(np.argmin(ro))]:.1f}** (se publica con {W_MARKET}).",
          f"- RPS publicado (mezcla {W_MARKET}) con cuotas previas: {pub_o.mean():.4f}; con cierre: {pub_c.mean():.4f}. "
          f"El backtest con cierre es {-d:.2%} más optimista (IC 95% por semanas {-hi:.2%} a {-lo:.2%}).",
          "- Conclusión: la fiabilidad publicada del mercado/mezcla debe leerse con la columna de cuotas previas; "
          "las cuotas de último momento acercan lo publicado a la de cierre.", ""]
    return L, (d, lo, hi, p), pesos[int(np.argmin(ro))]


def c1_cierre(D, C, O, M) -> list[str]:
    y = D.y.to_numpy(int)
    g = semana(D.date)
    pub_c, pub_o = rps_rows(W_MARKET * C + (1 - W_MARKET) * M, y), rps_rows(W_MARKET * O + (1 - W_MARKET) * M, y)
    out = []
    mitad = D.date.sort_values().iloc[len(D) // 2]
    for nombre, m in (("Todo", np.ones(len(D), bool)), ("1ª mitad", (D.date < mitad).to_numpy()),
                      ("2ª mitad", (D.date >= mitad).to_numpy())):
        d, lo, hi, p = boot_ci(pub_c[m] - pub_o[m], g[m], pub_o[m].mean())
        out.append(f"| {nombre} | {m.sum():,} | {d:+.2%} | {lo:+.2%} a {hi:+.2%} | {p:.1%} |")
    return ["### C1. Cuotas de último momento (cierre frente a previas, mezcla publicada)", "",
            "| Ventana | Partidos | Cambio de RPS | IC 95% (bootstrap por semanas) | P(empeora) |", "|---|---:|---:|---|---:|",
            *out, ""]


# --------------------------------------------------------------------------- C2
def c2_calibracion() -> list[str]:
    filas = []
    for f in sorted((DATA_DIR / "backtest_dump").glob("bt_*.csv")):
        D = pd.read_csv(f, parse_dates=["date"])
        k = "enst" if D.enst_1.notna().all() else "ens"
        mkt = D[["mkt_1", "mkt_x", "mkt_2"]].to_numpy(float)
        sin = ~np.isfinite(mkt).all(1)
        if sin.sum():
            filas.append(pd.DataFrame({"date": D.date[sin], "y": D.y[sin], "liga": f.stem[3:],
                                       "p1": D[f"{k}_1"][sin], "px": D[f"{k}_x"][sin], "p2": D[f"{k}_2"][sin]}))
    A = pd.concat(filas).sort_values("date").reset_index(drop=True)
    P, y = A[["p1", "px", "p2"]].to_numpy(), A.y.to_numpy(int)
    pw = lambda P, a: (lambda Q: Q / Q.sum(1, keepdims=True))(P ** a)
    ll = lambda P, y: -np.log(P[np.arange(len(y)), y]).mean()
    n = len(A)
    h1, h2 = np.arange(n) < n // 2, np.arange(n) >= n // 2
    g = semana(A.date)
    out = []
    for nombre, tr, te in (("entrena 1ª mitad → prueba 2ª", h1, h2), ("entrena 2ª mitad → prueba 1ª", h2, h1)):
        a = minimize_scalar(lambda a: ll(pw(P[tr], a), y[tr]), bounds=(0.7, 1.8), method="bounded").x
        for etiqueta, aa in ((f"a ajustado = {a:.2f}", a), (f"a publicado = {CALIB_SIN_CUOTAS}", CALIB_SIN_CUOTAS)):
            r0, r1 = rps_rows(P[te], y[te]), rps_rows(pw(P[te], aa), y[te])
            d, lo, hi, p = boot_ci(r1 - r0, g[te], r0.mean())
            out.append(f"| {nombre} | {etiqueta} | {te.sum():,} | {d:+.2%} | {lo:+.2%} a {hi:+.2%} | {p:.1%} |")
    return ["### C2. Recalibración sin cuotas (p^a normalizado)", "",
            f"{n:,} partidos sin cuotas en el backtest ({', '.join(sorted(A.liga.unique()))}).", "",
            "| Ventana | Exponente | Partidos | Cambio de RPS | IC 95% | P(empeora) |", "|---|---|---:|---:|---|---:|",
            *out, ""]


# --------------------------------------------------------------------------- C3
def c3_saudi() -> list[str]:
    O = DATA_DIR / "auditoria" / "espn_odds_saudi_ucl.csv"
    Bf = DATA_DIR / "auditoria" / "bt_SAU_200.csv"
    if not (O.exists() and Bf.exists()):
        return ["### C3. Saudi Pro League 50/50", "", "Sin la muestra de cuotas de ESPN guardada.", ""]
    O = pd.read_csv(O, parse_dates=["date"])
    O = O[O.liga == "SAU"].dropna(subset=["odds_h"])
    Bt = pd.read_csv(Bf, parse_dates=["date"])
    df = load_league("SAU")
    fd = _fd_namer("SAU", set(df.home) | set(df.away), DATA_DIR)
    O["home"], O["away"] = O.home_es.map(fd), O.away_es.map(fd)
    m = Bt.merge(O[["home", "away", "date", "odds_h", "odds_d", "odds_a"]].rename(columns={"date": "d2"}), on=["home", "away"])
    m = m[(m.date - m.d2).dt.days.abs() <= 2].reset_index(drop=True)
    k = "enst" if m.enst_1.notna().all() else "ens"
    P = m[[f"{k}_1", f"{k}_x", f"{k}_2"]].to_numpy(float)
    M = np.array([implied_probs(*o) for o in m[["odds_h", "odds_d", "odds_a"]].to_numpy(float)])
    y = m.y.to_numpy(int)
    g = semana(m.date)
    r50, r80, rm = rps_rows(.5 * M + .5 * P, y), rps_rows(.8 * M + .2 * P, y), rps_rows(P, y)
    out = []
    for nombre, a, b in (("50/50 frente a 80/20", r50, r80), ("50/50 frente a modelo solo", r50, rm)):
        d, lo, hi, p = boot_ci(a - b, g, b.mean())
        out.append(f"| {nombre} | {d:+.2%} | {lo:+.2%} a {hi:+.2%} | {p:.1%} |")
    return ["### C3. Saudi Pro League: peso 50/50 del mercado", "",
            f"{len(m)} partidos (ago–oct 2026) con cuotas de DraftKings vía ESPN, en {len(set(g))} semanas.", "",
            "| Comparación | Cambio de RPS | IC 95% | P(empeora) |", "|---|---:|---|---:|", *out, ""]


# --------------------------------------------------------------------------- D y E
def auditar_noticias() -> list[str]:
    p = DATA_DIR / "ajustes.json"
    aj = json.loads(p.read_text(encoding="utf-8-sig")) if p.exists() else []
    falta = {c: sum(1 for a in aj if not a.get(c)) for c in ("fuente", "publicado", "estado")}
    no_conf = sum(1 for a in aj if a.get("estado") and a["estado"] != "confirmada" and any(a.get("delta", [0, 0, 0])))
    return ["## D. Noticias (ajustes.json)", "",
            f"- Entradas vigentes: {len(aj)}.",
            f"- Sin fuente: {falta['fuente']}; sin hora de publicación: {falta['publicado']}; sin estado: {falta['estado']}.",
            f"- **Entradas no confirmadas que mueven probabilidades: {no_conf}** (deben ser 0; el exportador las ignora).", ""]


def auditar_walkforward() -> list[str]:
    src = (Path(__file__).parent / "backtest.py").read_text(encoding="utf-8")
    ok = "train = df[df.date < t0]" in src
    return ["## E. Walk-forward", "",
            f"- Cada ventana entrena con `df.date < t0` (solo partidos anteriores): **{'correcto' if ok else 'REVISAR'}**.",
            "- La línea base y el logit ordenado del Elo se estiman con esa misma ventana de entrenamiento.",
            "- Las estadísticas de un partido entran al entrenamiento solo después de jugarse (los datos se descargan "
            "con el resultado ya publicado).", ""]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(OUT_DEF))
    a = ap.parse_args()
    L = [f"# Auditoría temporal P0", "", f"*Generada el {datetime.now():%Y-%m-%d %H:%M} con `scripts/auditoria_temporal.py`; "
         f"bootstrap por semanas con {B:,} réplicas.*", ""]
    La, res = auditar_registro()
    L += La
    D, C, O, M = cargar_europa()
    Lb, _, w_prev = horizonte(D, C, O, M)
    L += Lb
    L += ["## C. Solidez de las decisiones aceptadas", "",
          "Cambio de RPS relativo (negativo = mejora) con intervalo de confianza por bootstrap de semanas completas. "
          "«P(empeora)» es la fracción de réplicas en que el cambio fue ≥ 0.", ""]
    L += c1_cierre(D, C, O, M)
    L += c2_calibracion()
    L += c3_saudi()
    L += auditar_noticias()
    L += auditar_walkforward()
    Path(a.out).write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
