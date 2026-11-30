#!/usr/bin/env python3
"""¿La importancia del partido (importancia.py) mejora el pronóstico del modelo?

Une las predicciones fuera de muestra del backtest (`backtest.py --dump`, con equipos y
goles esperados) con la importancia de cada equipo en cada partido y prueba:

  1X2    regresión multinomial con las log-probabilidades del modelo como offset (más
         interceptos de calibración) frente a la misma con la importancia: diferencia
         local − visitante en los logits de victoria y suma de ambas en el de empate.
  goles  regresión de Poisson de los goles de cada equipo con log(goles esperados) como
         offset frente a la misma con su importancia y la del rival.

Dos medidas: razón de verosimilitud con toda la muestra (¿hay efecto?) y validación temporal
(primer 50% entrena, reajuste cada `--bloque` partidos) comparada con la versión sin
importancia ajustada del mismo modo (¿mejora el pronóstico?). Así lo único que cambia es la
importancia.

Ejemplo:
    python scripts/probar_importancia.py --dir <carpeta con bt_LIGA.csv e imp_LIGA.csv>
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import chi2, poisson

from stacking import rps_rows, softmax


def unir(carpeta: Path, base: str = "modelo") -> pd.DataFrame:
    out = []
    for f in sorted(carpeta.glob("bt_*.csv")):
        lg = f.stem[3:]
        fi = carpeta / f"imp_{lg}.csv"
        if not fi.exists():
            continue
        B = pd.read_csv(f, parse_dates=["date"])
        I = pd.read_csv(fi, parse_dates=["date"])
        m = B.merge(I[["date", "home", "away", "imp_h", "imp_a"]], on=["date", "home", "away"], how="inner")
        k = "enst" if "enst_1" in m and m.enst_1.notna().all() else "ens"
        if base == "mercado":                   # probabilidades de las cuotas en lugar del modelo
            m, k = m[m.mkt_1.notna()], "mkt"
        m[["p1", "px", "p2"]] = m[[f"{k}_1", f"{k}_x", f"{k}_2"]].to_numpy()
        out.append(m.dropna(subset=["imp_h", "imp_a"]).assign(liga=lg))
    return pd.concat(out, ignore_index=True).sort_values("date").reset_index(drop=True)


def X1x2(D, con):
    L = np.log(np.clip(D[["p1", "px", "p2"]].to_numpy(float), 1e-6, 1))
    if not con:
        return L, np.zeros((len(D), 0))
    dif, suma = (D.imp_h - D.imp_a).to_numpy(), (D.imp_h + D.imp_a).to_numpy()
    return L, np.column_stack([dif, suma])


def fit_1x2(L, F, y, l2=1.0):
    """logit_k = log p_k + a_k + (F·b_k); empate de referencia en a. Parámetros: a1, a2 y
    coeficientes de F para local, empate y visitante (el de empate solo para la suma)."""
    k = F.shape[1]
    Y = np.eye(3)[y]

    def f(t):
        P = softmax(_logits(t, L, F, k))
        return -(Y * np.log(P + 1e-12)).sum() + l2 * (t[2:] ** 2).sum()
    t = minimize(f, np.zeros(2 + 3 * k), method="L-BFGS-B").x
    return t, -f(t) + l2 * (t[2:] ** 2).sum()


def _logits(t, L, F, k):
    Z = L.copy()
    Z[:, 0] += t[0]
    Z[:, 2] += t[1]
    if k:
        Z[:, 0] += F @ t[2:2 + k]
        Z[:, 1] += F @ t[2 + k:2 + 2 * k]
        Z[:, 2] += F @ t[2 + 2 * k:2 + 3 * k]
    return Z


def goles_largo(D, con):
    """Una fila por equipo y partido: goles, log(esperados) y covariables."""
    off = np.log(np.concatenate([D.lam, D.mu]))
    g = np.concatenate([D.hg, D.ag]).astype(float)
    X = [np.ones(len(off)), np.concatenate([np.ones(len(D)), np.zeros(len(D))])]
    if con:
        X += [np.concatenate([D.imp_h, D.imp_a]), np.concatenate([D.imp_a, D.imp_h])]
    return np.column_stack(X), off, g


def fit_pois(X, off, g, l2=0.5):
    def f(b):
        eta = off + X @ b
        mu = np.exp(eta)
        pen = l2 * (b[1:] ** 2).sum()
        return -(g * eta - mu).sum() + pen, -(X.T @ (g - mu)) + 2 * l2 * np.r_[0, b[1:]]
    b = minimize(f, np.zeros(X.shape[1]), jac=True, method="L-BFGS-B").x
    mu = np.exp(off + X @ b)
    H = X.T @ (X * mu[:, None])
    se = np.sqrt(np.diag(np.linalg.inv(H)))
    ll = (poisson.logpmf(g, mu)).sum()
    return b, se, ll


def walk(D, bloque, fn):
    n0 = len(D) // 2
    out = []
    i = n0
    while i < len(D):
        j = min(i + bloque, len(D))
        out.append(fn(D.iloc[:i], D.iloc[i:j]))
        i = j
    return np.concatenate(out)


def evaluar(D, bloque, titulo):
    y = D.y.to_numpy()
    print(f"\n## {titulo}: {len(D)} partidos ({D.date.min():%Y-%m} a {D.date.max():%Y-%m})")
    print(f"Importancia media {D[['imp_h', 'imp_a']].stack().mean():.3f}; "
          f"partidos con algún equipo sin nada en juego (<0.01): {((D.imp_h < .01) | (D.imp_a < .01)).mean():.1%}")
    # --- 1X2, muestra completa
    L0, F0 = X1x2(D, False)
    L1, F1 = X1x2(D, True)
    t0, ll0 = fit_1x2(L0, F0, y)
    t1, ll1 = fit_1x2(L1, F1, y)
    lr = 2 * (ll1 - ll0)
    print(f"1X2  · razón de verosimilitud {lr:.2f} (4 gl, p = {chi2.sf(lr, 4):.3f}); "
          f"coef. (local−visita) en victoria local {t1[2]:+.2f}, visita {t1[6]:+.2f}; suma en empate {t1[5]:+.2f}")

    # --- 1X2, fuera de muestra
    def pred(con):
        def fn(tr, te):
            L, F = X1x2(tr, con)
            t, _ = fit_1x2(L, F, tr.y.to_numpy())
            L2, F2 = X1x2(te, con)
            return softmax(_logits(t, L2, F2, F.shape[1]))
        return fn
    P0, P1 = walk(D, bloque, pred(False)), walk(D, bloque, pred(True))
    ye = y[len(D) // 2:]
    r_mod = rps_rows(D[["p1", "px", "p2"]].to_numpy(float)[len(D) // 2:], ye)
    r0, r1 = rps_rows(P0, ye), rps_rows(P1, ye)
    d = r1 - r0
    print(f"     · fuera de muestra ({len(ye)}): RPS modelo {r_mod.mean():.4f} · calibrado {r0.mean():.4f} · "
          f"con importancia {r1.mean():.4f} ({d.mean() / r0.mean():+.2%}, z {d.mean() / d.std(ddof=1) * np.sqrt(len(d)):.2f})")
    # --- goles, muestra completa
    X0, off, g = goles_largo(D, False)
    X1, _, _ = goles_largo(D, True)
    b0, _, gl0 = fit_pois(X0, off, g)
    b1, se1, gl1 = fit_pois(X1, off, g)
    lr = 2 * (gl1 - gl0)
    print(f"Goles· razón de verosimilitud {lr:.2f} (2 gl, p = {chi2.sf(lr, 2):.3f}); "
          f"importancia propia {np.expm1(b1[2] * 0.1):+.1%} goles por +0.1 (z {b1[2] / se1[2]:.1f}), "
          f"del rival {np.expm1(b1[3] * 0.1):+.1%} (z {b1[3] / se1[3]:.1f})")

    # --- goles, fuera de muestra (log-verosimilitud media por equipo y partido)
    def predg(con):
        def fn(tr, te):
            X, o, gg = goles_largo(tr, con)
            b, _, _ = fit_pois(X, o, gg)
            X2, o2, g2 = goles_largo(te, con)
            return poisson.logpmf(g2, np.exp(o2 + X2 @ b))
        return fn
    lg0, lg1 = walk(D, bloque, predg(False)), walk(D, bloque, predg(True))
    dd = lg1 - lg0
    print(f"     · fuera de muestra: log-verosimilitud media {lg0.mean():.4f} → {lg1.mean():.4f} "
          f"(z {dd.mean() / dd.std(ddof=1) * np.sqrt(len(dd)):.2f}; positivo = mejora)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True)
    ap.add_argument("--bloque", type=int, default=300)
    ap.add_argument("--base", choices=["modelo", "mercado"], default="modelo",
                    help="probabilidades de partida: las del modelo o las de las cuotas")
    a = ap.parse_args()
    D = unir(Path(a.dir), a.base)
    print("Partidos por liga con importancia:", D.groupby("liga").size().to_dict())
    dom = D[D.liga != "UCL"]
    evaluar(dom, a.bloque, "Ligas (todas juntas)")
    tard = dom[(dom.imp_h < 0.01) | (dom.imp_a < 0.01) | (dom.imp_h > 0.3) | (dom.imp_a > 0.3)]
    if len(tard) > 400:
        evaluar(tard, a.bloque // 2, "Solo partidos con importancia extrema (<0.01 o >0.3 para algún equipo)")
    for lg in ("MEX", "USA", "BRA"):
        if (D.liga == lg).sum() > 400:
            evaluar(D[D.liga == lg], a.bloque // 2, lg)
    if a.base == "modelo" and (D.liga == "UCL").sum() > 150:
        evaluar(D[D.liga == "UCL"], 60, "Champions (fase de liga)")


if __name__ == "__main__":
    main()
