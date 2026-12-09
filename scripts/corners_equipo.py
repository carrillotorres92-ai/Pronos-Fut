#!/usr/bin/env python3
"""Córners por equipo con el estilo de juego (25-nov-2026, a pedido del usuario).

Validación (7 ligas europeas, 1a mitad para ajustar y 3,611 partidos de prueba posteriores, ver memoria
«pruebas-mejora-rps»): con córners a favor y en contra MÁS tiros y tiros a puerta de los últimos 10 partidos de cada
equipo, el Brier de «equipo: más de 4.5 córners» baja de 0.2458 (frecuencia de la liga) a 0.2331 y el RPS de «quién
saca más córners» de 0.2408 a 0.2216. En el TOTAL de córners del partido no hay ganancia: ese mercado sigue igual.

Modelo: GLM de Poisson (log) con log de cada promedio + log de la media de córners por equipo de la liga + localía,
ajustado con los partidos desde jul-2023 de todas las ligas; reparto binomial negativo (dispersión k del ajuste).
«Quién saca más» se corrige por calibración (el modelo daba ~2 puntos de más al que más saca).

Agrega a datos/dashboard/mercados.json (y sus partes) el grupo «Córners por equipo» y a partidos.json los campos
cqe_local / cqe_visita (córners esperados de cada equipo). Corre después de dashboard_export.py (y de fuente365.py).
Uso:  python scripts/corners_equipo.py
"""
import json
from datetime import date

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.stats import nbinom

from fd_common import DATA_DIR

DASH = DATA_DIR / "dashboard"
ENTRENO = ["E0", "SP1", "I1", "D1", "F1", "N1", "P1", "T1", "AUT", "B1", "G1", "DNK", "E1", "E2", "E3", "MEX", "USA", "BRA", "ARG", "SAU"]
N, MIN_PARTIDOS = 10, 6
COLS = ["cf", "ca", "sf", "sa", "tf", "ta"]
LINEAS = (2.5, 3.5, 4.5, 5.5, 6.5, 7.5)
GRUPO = "Córners por equipo"


def _hist(df: pd.DataFrame) -> dict:
    """{equipo: DataFrame de sus partidos con estadísticas, del más viejo al más nuevo}."""
    df = df.dropna(subset=["h_corners", "a_corners", "h_shots", "a_shots", "h_sot", "a_sot"]).sort_values("date")
    h = pd.DataFrame({"date": df.date, "team": df.home, "cf": df.h_corners, "ca": df.a_corners, "sf": df.h_shots,
                      "sa": df.a_shots, "tf": df.h_sot, "ta": df.a_sot})
    a = pd.DataFrame({"date": df.date, "team": df.away, "cf": df.a_corners, "ca": df.h_corners, "sf": df.a_shots,
                      "sa": df.h_shots, "tf": df.a_sot, "ta": df.h_sot})
    t = pd.concat([h, a]).sort_values("date")
    return {k: g.reset_index(drop=True) for k, g in t.groupby("team")}


def _rasgos(H: pd.DataFrame | None, A: pd.DataFrame | None, antes) -> dict | None:
    """Promedios de los últimos N partidos antes de `antes`: el que saca (H) y su rival (A)."""
    if H is None or A is None:
        return None
    h, a = H[H.date < antes].tail(N), A[A.date < antes].tail(N)
    if len(h) < MIN_PARTIDOS or len(a) < MIN_PARTIDOS:
        return None
    return {"cf": h.cf.mean(), "ca": a.ca.mean(), "sf": h.sf.mean(), "sa": a.sa.mean(), "tf": h.tf.mean(), "ta": a.ta.mean()}


def _x(r: dict, liga_media: float, local: int) -> np.ndarray:
    return np.array([1.0, local, np.log(liga_media)] + [np.log(max(r[c], 0.3)) for c in COLS])


def _glm(X, y, iters=60):
    b = np.zeros(X.shape[1]); b[0] = np.log(y.mean())
    for _ in range(iters):
        mu = np.exp(X @ b)
        z = X @ b + (y - mu) / mu
        b = np.linalg.solve(X.T @ (X * mu[:, None]) + 1e-6 * np.eye(len(b)), X.T @ (mu * z))
    return b


def _tres(mh: float, ma: float, k: float) -> np.ndarray:
    g = np.arange(41)
    ph, pa = nbinom.pmf(g, k, k / (k + mh)), nbinom.pmf(g, k, k / (k + ma))
    ca = np.cumsum(pa)
    p1 = float(np.sum(ph[1:] * ca[:-1])); px = float(np.sum(ph * pa))
    return np.array([p1, px, 1 - p1 - px])


def entrenar():
    X, y, tres_pred, tres_real = [], [], [], []
    for code in ENTRENO:
        f = DATA_DIR / f"{code}.csv"
        if not f.exists():
            continue
        df = pd.read_csv(f, parse_dates=["date"], low_memory=False)
        if "league" in df:
            df = df[df.league == code] if (df.league == code).any() else df
        df = df[df.date >= "2023-07-01"].dropna(subset=["h_corners", "a_corners", "h_shots", "a_shots", "h_sot", "a_sot"])
        if len(df) < 100:
            continue
        H = _hist(df)
        media = float(pd.concat([df.h_corners, df.a_corners]).mean())
        for r in df.itertuples():
            rh, ra = _rasgos(H.get(r.home), H.get(r.away), r.date), _rasgos(H.get(r.away), H.get(r.home), r.date)
            if rh and ra:
                X += [_x(rh, media, 1), _x(ra, media, 0)]
                y += [r.h_corners, r.a_corners]
                tres_real.append(0 if r.h_corners > r.a_corners else 1 if r.h_corners == r.a_corners else 2)
    X, y = np.array(X), np.array(y, float)
    b = _glm(X, y)
    mu = np.exp(X @ b)
    k = minimize_scalar(lambda k: -np.sum(nbinom.logpmf(y, k, k / (k + mu))), bounds=(1, 300), method="bounded").x
    # calibración de «quién saca más»: cociente entre lo real y lo predicho (local, igual, visita)
    P = np.array([_tres(mu[2 * i], mu[2 * i + 1], k) for i in range(len(tres_real))])
    real = np.bincount(np.array(tres_real), minlength=3) / len(tres_real)
    cal = real / P.mean(0)
    print(f"Ajuste: {len(y) // 2} partidos, k={k:.1f}, calibración quién saca más {np.round(cal, 3)}")
    return b, k, cal


def main():
    b, k, cal = entrenar()
    P = json.loads((DASH / "partidos.json").read_text(encoding="utf-8"))
    M = json.loads((DASH / "mercados.json").read_text(encoding="utf-8"))
    M = [m for m in M if m.get("grupo") != GRUPO]  # idempotente
    hoy = pd.Timestamp(date.today())
    cache, nuevos, n = {}, [], 0
    for p in P:
        p.pop("cqe_local", None); p.pop("cqe_visita", None)  # idempotente
        if not p.get("clave"):
            continue
        code, home, away = p["clave"].split("|")
        if code not in cache:
            f = DATA_DIR / f"{code}.csv"
            if not f.exists():
                cache[code] = None
            else:
                df = pd.read_csv(f, parse_dates=["date"], low_memory=False)
                df = df[(df.date >= "2024-07-01") & (df.date < hoy)]
                d = df.dropna(subset=["h_corners", "a_corners"])
                d_liga = d[d.league == code] if "league" in d and (d.league == code).any() else d
                rec = d_liga[d_liga.date >= hoy - pd.Timedelta(days=150)]
                # la media de la temporada en curso decide si los datos de córners de la liga están completos
                media = float(pd.concat([(rec if len(rec) >= 40 else d_liga).h_corners,
                                         (rec if len(rec) >= 40 else d_liga).a_corners]).mean()) if len(d_liga) else 5.0
                # frecuencia de la liga por línea (local y visitante) y de «quién saca más»
                base = {("l", ln): float((d_liga.h_corners > ln).mean()) for ln in LINEAS}
                base.update({("v", ln): float((d_liga.a_corners > ln).mean()) for ln in LINEAS})
                b3 = np.array([(d_liga.h_corners > d_liga.a_corners).mean(), (d_liga.h_corners == d_liga.a_corners).mean(),
                               (d_liga.h_corners < d_liga.a_corners).mean()])
                cache[code] = (_hist(df), media, base, b3)
        c = cache[code]
        if c is None:
            continue
        H, media, base, b3 = c
        if not 3.5 <= media <= 8:  # datos de córners incompletos en la liga (p. ej. Austria 2026-27): no se publica
            continue
        rh, ra = _rasgos(H.get(home), H.get(away), hoy), _rasgos(H.get(away), H.get(home), hoy)
        if not (rh and ra):
            continue
        mh, ma = float(np.exp(_x(rh, media, 1) @ b)), float(np.exp(_x(ra, media, 0) @ b))
        p["cqe_local"], p["cqe_visita"] = round(mh, 2), round(ma, 2)
        n += 1
        fila = lambda cod, mer, prob, bas: {"sel": f"{p['id']}|{cod}", "id": p["id"], "liga": p["liga"], "fecha": p["fecha"],
                                           "hora": p.get("hora"), "partido": f"{p['local']} – {p['visitante']}", "grupo": GRUPO,
                                           "mercado": mer, "prob": round(float(prob), 4), "base": round(float(bas), 4),
                                           "cuota_justa": round(1 / prob, 2) if prob > 0 else None, "cuota": None, "recomendada": False}
        for lado, nom, mu in (("l", p["local"], mh), ("v", p["visitante"], ma)):
            # tres líneas alrededor de lo esperado
            cerca = sorted(LINEAS, key=lambda ln: abs(ln - mu))[:3]
            for ln in sorted(cerca):
                pm = float(1 - nbinom.cdf(int(ln), k, k / (k + mu)))
                nuevos += [fila(f"cq{lado}_mas:{ln}", f"{nom}: más de {ln} córners", pm, base[(lado, ln)]),
                           fila(f"cq{lado}_menos:{ln}", f"{nom}: menos de {ln} córners", 1 - pm, 1 - base[(lado, ln)])]
        t = _tres(mh, ma, k) * cal
        t = t / t.sum()
        nuevos += [fila("cq_mas:1", f"Más córners: {p['local']}", t[0], b3[0]),
                   fila("cq_mas:X", "Mismos córners", t[1], b3[1]),
                   fila("cq_mas:2", f"Más córners: {p['visitante']}", t[2], b3[2])]
    M += nuevos
    (DASH / "partidos.json").write_text(json.dumps(P, ensure_ascii=False, indent=1), encoding="utf-8")
    (DASH / "mercados.json").write_text(json.dumps(M, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    import partes
    partes.escribir_partes("mercados", M, DASH, clave="id")
    print(f"Córners por equipo: {n} partidos, {len(nuevos)} selecciones nuevas.")


if __name__ == "__main__":
    main()
