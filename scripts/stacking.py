#!/usr/bin/env python3
"""Pesos de la mezcla 1X2 estimados con regresión logística multinomial (stacking) frente a
los pesos fijos actuales, con validación temporal.

Lee los CSV que escribe `backtest.py --dump` (probabilidades fuera de muestra de cada
componente por partido) y compara, solo en partidos que ningún ajuste vio:

  actual        mezcla fija de producción: 65% (DC + tiros) + 35% Elo; con cuotas, 80% mercado
                + 20% esa mezcla.
  pool          "opinion pool" logarítmico: logit(resultado) = interceptos + Σ w_c·log p_c, un peso
                por componente (DC + tiros, Elo, línea base y, si hay, mercado). Pocos parámetros.
  multinomial   regresión multinomial completa con el empate de referencia: cada componente entra
                con log(p1/px) y log(p2/px) y coeficientes propios para local y visitante (L2).

Validación: los partidos se ordenan por fecha; el primer 50% solo entrena y luego se reajusta
cada `--bloque` partidos con todo lo anterior y se predice el bloque siguiente. Se ajusta por
liga y también con todas las ligas juntas (más datos, mismos pesos para todas). La diferencia
de RPS se acompaña de su error estándar por partidos emparejados.

Ejemplo:
    python scripts/stacking.py --dir <carpeta con LIGA.csv>
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

W_DC, W_MKT = 0.65, 0.8


def rps_rows(P, y):
    Y = np.eye(3)[y]
    return (((np.cumsum(P, 1) - np.cumsum(Y, 1))[:, :2]) ** 2).sum(1) / 2


def comps(D, mercado):
    """Componentes del modelo: DC con tiros si la liga los tiene, si no DC solo."""
    m = "dct" if "dct_1" in D and D["dct_1"].notna().all() else "dc"
    c = [m, "elo", "base"] + (["mkt"] if mercado else [])
    return m, c


def logp(D, c):
    return [np.log(np.clip(D[[f"{k}_1", f"{k}_x", f"{k}_2"]].to_numpy(float), 1e-6, 1)) for k in c]


def softmax(Z):
    Z = Z - Z.max(1, keepdims=True)
    E = np.exp(Z)
    return E / E.sum(1, keepdims=True)


def fit_pool(L, y, l2=1.0):
    """Interceptos (local, visitante; empate = 0) y un peso por componente."""
    k = len(L)
    Y = np.eye(3)[y]

    def f(t):
        Z = sum(w * l for w, l in zip(t[2:], L)) + np.array([t[0], 0, t[1]])
        P = softmax(Z)
        nll = -(Y * np.log(P + 1e-12)).sum() + l2 * ((t[2:] - 1 / k) ** 2).sum()
        G = P - Y
        g = np.concatenate([[G[:, 0].sum(), G[:, 2].sum()],
                            [(G * l).sum() + 2 * l2 * (w - 1 / k) for w, l in zip(t[2:], L)]])
        return nll, g
    t0 = np.concatenate([[0, 0], np.full(k, 1 / k)])
    return minimize(f, t0, jac=True, method="L-BFGS-B").x


def pred_pool(t, L):
    return softmax(sum(w * l for w, l in zip(t[2:], L)) + np.array([t[0], 0, t[1]]))


def feats(L):
    return np.column_stack([np.ones(len(L[0]))] + [x for l in L for x in (l[:, 0] - l[:, 1], l[:, 2] - l[:, 1])])


def fit_multi(L, y, l2=1.0):
    X = feats(L)
    p = X.shape[1]
    Y = np.eye(3)[y]
    pen = np.ones(p)
    pen[0] = 0

    def f(t):
        B = t.reshape(2, p)
        Z = np.column_stack([X @ B[0], np.zeros(len(X)), X @ B[1]])
        P = softmax(Z)
        nll = -(Y * np.log(P + 1e-12)).sum() + l2 * (pen * B ** 2).sum()
        G = P - Y
        g = np.vstack([X.T @ G[:, 0], X.T @ G[:, 2]]) + 2 * l2 * pen * B
        return nll, g.ravel()
    return minimize(f, np.zeros(2 * p), jac=True, method="L-BFGS-B").x.reshape(2, -1)


def pred_multi(B, L):
    X = feats(L)
    return softmax(np.column_stack([X @ B[0], np.zeros(len(X)), X @ B[1]]))


def actual(D, m, mercado):
    p = W_DC * D[[f"{m}_1", f"{m}_x", f"{m}_2"]].to_numpy(float) + (1 - W_DC) * D[["elo_1", "elo_x", "elo_2"]].to_numpy(float)
    p /= p.sum(1, keepdims=True)
    if mercado:
        p = W_MKT * D[["mkt_1", "mkt_x", "mkt_2"]].to_numpy(float) + (1 - W_MKT) * p
    return p


def walk(D, mercado, bloque, start_frac=0.5, group=None):
    """Predicciones fuera de muestra de pool y multinomial, reajustando por bloques."""
    D = D.sort_values("date").reset_index(drop=True)
    m, c = comps(D, mercado)
    L, y = logp(D, c), D.y.to_numpy()
    n0 = int(len(D) * start_frac)
    Pp, Pm = np.full((len(D), 3), np.nan), np.full((len(D), 3), np.nan)
    i, ultimo = n0, None
    while i < len(D):
        j = min(i + bloque, len(D))
        tr = slice(0, i)
        Ltr = [l[tr] for l in L]
        tp, B = fit_pool(Ltr, y[tr]), fit_multi(Ltr, y[tr])
        Lte = [l[i:j] for l in L]
        Pp[i:j], Pm[i:j] = pred_pool(tp, Lte), pred_multi(B, Lte)
        ultimo = tp
        i = j
    ev = np.arange(len(D)) >= n0
    return D[ev], Pp[ev], Pm[ev], ultimo, c, m


def comparar(D, Pp, Pm, m, mercado):
    y = D.y.to_numpy()
    ra = rps_rows(actual(D, m, mercado), y)
    out = {"n": len(D), "rps_actual": ra.mean()}
    for k, P in (("pool", Pp), ("multinomial", Pm)):
        r = rps_rows(P, y)
        d = r - ra
        out[f"rps_{k}"] = r.mean()
        out[f"dif_{k}"] = d.mean() / ra.mean()
        out[f"z_{k}"] = d.mean() / (d.std(ddof=1) / np.sqrt(len(d)))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True)
    ap.add_argument("--bloque", type=int, default=100, help="partidos entre reajustes (def. 100)")
    a = ap.parse_args()
    data = {f.stem: pd.read_csv(f, parse_dates=["date"]) for f in sorted(Path(a.dir).glob("*.csv"))}
    for mercado in (False, True):
        titulo = "CON CUOTAS (final = mercado + modelo)" if mercado else "SOLO MODELO (sin cuotas)"
        print(f"\n### {titulo}\n")
        filas, pooled, pesos = [], [], {}
        for lg, D in data.items():
            if mercado:
                D = D[D.mkt_1.notna()]
                if len(D) < 300:
                    continue
            elif len(D) < 300:
                continue
            Dv, Pp, Pm, tp, c, m = walk(D, mercado, a.bloque)
            filas.append({"liga": lg, **comparar(Dv, Pp, Pm, m, mercado)})
            pesos[lg] = dict(zip(c, np.round(tp[2:], 2)))
            pooled.append(D.assign(liga=lg, comp="dct" if m == "dct" else "dc"))
        T = pd.DataFrame(filas).set_index("liga")
        print("Por liga (pesos ajustados en cada liga):")
        print(T.round({"rps_actual": 4, "rps_pool": 4, "rps_multinomial": 4, "dif_pool": 4, "dif_multinomial": 4,
                       "z_pool": 2, "z_multinomial": 2}).to_string())
        w = T.n / T.n.sum()
        print(f"\nPromedio ponderado: actual {(w * T.rps_actual).sum():.4f} · pool {(w * T.rps_pool).sum():.4f} "
              f"· multinomial {(w * T.rps_multinomial).sum():.4f}")
        print("Pesos del pool en el último ajuste de cada liga:")
        for lg, p in pesos.items():
            print(f"  {lg}: " + ", ".join(f"{k} {v:+.2f}" for k, v in p.items()))
        # todas las ligas juntas: mismos pesos para todas; solo ligas con DC + tiros, para que
        # el componente sea el mismo
        Pd = pd.concat([d for d in pooled if d.comp.iloc[0] == "dct"], ignore_index=True)
        if len(Pd):
            Dv, Pp, Pm, tp, c, m = walk(Pd, mercado, a.bloque * 5)
            r = comparar(Dv, Pp, Pm, m, mercado)
            print(f"\nTodas las ligas con tiros juntas ({r['n']} partidos evaluados): actual {r['rps_actual']:.4f} · "
                  f"pool {r['rps_pool']:.4f} ({r['dif_pool']:+.2%}, z {r['z_pool']:.1f}) · multinomial "
                  f"{r['rps_multinomial']:.4f} ({r['dif_multinomial']:+.2%}, z {r['z_multinomial']:.1f})")
            print("  pesos: " + ", ".join(f"{k} {v:+.2f}" for k, v in zip(c, tp[2:])))
            por = pd.DataFrame({"liga": Dv.liga.to_numpy(), "y": Dv.y.to_numpy()})
            por["actual"] = rps_rows(actual(Dv, m, mercado), Dv.y.to_numpy())
            por["pool"] = rps_rows(Pp, Dv.y.to_numpy())
            g = por.groupby("liga")[["actual", "pool"]].mean()
            g["dif"] = g.pool / g.actual - 1
            print("  por liga con los pesos comunes: " + " · ".join(f"{i} {v:+.1%}" for i, v in g.dif.items()))


if __name__ == "__main__":
    main()
