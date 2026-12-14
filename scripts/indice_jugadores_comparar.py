#!/usr/bin/env python3
"""Segunda parte de la prueba del índice por jugador (14-dic-2026): ¿mejora al modelo y a la cuota?

Lee lo que deja scripts/indice_jugadores.py (tabla_<nota>.csv.gz y equipos_<nota>.csv.gz) y compara, con la
logística con offset (ajuste en 2025-26, evaluación en 2026-27, IC 90% por bootstrap de partidos):
  - dh: nota media del XI habitual propio menos la del rival (calidad de plantilla según las notas)
  - dd: cuánto cambia esa diferencia por la alineación del día (ausencias y suplentes, ponderadas por nota)
  - dif_xi_aus + dif_top3_fuera_lista: los conteos de ausencias que el modelo ya usa (alineacion_impacto.py)
  - lp: el logit de la propia probabilidad base (para separar el sesgo favorito-sorpresa de la cuota)
Además: ranking actual (ranking_actual.csv) y "con y sin" por jugador frente a la cuota (con_sin.csv).

Uso: python3 scripts/indice_jugadores_comparar.py
"""
import json, sys
from pathlib import Path
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
SAL = RAIZ / "datos" / "indice_jugadores"
sys.path.insert(0, str(RAIZ / "scripts"))
from sorpresas import _ajuste, logit  # noqa: E402
import indice_jugadores as ij  # noqa: E402


def ll(y, p):
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def cargar(archivo, col):
    D = pd.read_csv(SAL / archivo, dtype={"eid": str})
    V = pd.read_csv(SAL / f"equipos_{col}.csv.gz", dtype={"eid": str})[["eid", "equipo", "nota_xi", "nota_hab"]]
    V = V.drop_duplicates(["eid", "equipo"])
    D = D.merge(V, on=["eid", "equipo"]).merge(
        V.rename(columns={"equipo": "rival", "nota_xi": "rv_nota_xi", "nota_hab": "rv_nota_hab"}), on=["eid", "rival"])
    D["dh"] = D.nota_hab - D.rv_nota_hab
    D["dd"] = (D.nota_xi - D.rv_nota_xi) - D.dh
    return D


def comparar(D, base, conjuntos, n_boot=500):
    t = D[[base, "gana", "dh", "dd", "dif_xi_aus", "dif_top3_fuera_lista", "season", "eid"]].dropna().copy()
    t["lp"] = logit(t[base].values)
    tr, te = t[t.season < t.season.max()], t[t.season == t.season.max()]

    def ajusta(xs):
        M = (lambda d: np.column_stack([d[x].values for x in xs])) if xs else (lambda d: None)
        b, se = _ajuste(tr.gana.values.astype(float), logit(tr[base].values), M(tr))
        X = np.column_stack([np.ones(len(te))] + ([M(te)] if xs else []))
        return 1 / (1 + np.exp(-(logit(te[base].values) + X @ b))), (b[1:] / se[1:]).round(1).tolist()

    p0, _ = ajusta([])
    y = te.gana.values
    u, inv = np.unique(te.eid.values, return_inverse=True)
    nn = np.bincount(inv)
    rng = np.random.default_rng(1)
    idx = [rng.integers(0, len(u), len(u)) for _ in range(n_boot)]
    out = []
    for xs in conjuntos:
        p, z = ajusta(xs)
        d = np.bincount(inv, ll(y, p0) - ll(y, p))
        bs = [d[s].sum() / nn[s].sum() * 1000 for s in idx]
        out.append({"variables": "+".join(xs), "mejora_ll_x1000": round(float(d.sum() / nn.sum() * 1000), 2),
                    "ic90": np.round(np.percentile(bs, [5, 95]), 2).tolist(), "z": z, "n_prueba": int(len(te))})
    return out


def con_sin(J, D, nota_min=7.6, min_prev=1800):
    """Por jugador de nota alta: resultado frente a la cuota cuando es titular y cuando no (desde ago-2025)."""
    JJ = J[(J.fecha >= "2025-08-01") & J.liga.isin(ij.DETALLADAS)]
    tit = JJ[JJ.titular][["eid", "pid"]]
    ult = JJ.sort_values("fecha").groupby("pid").tail(1)
    top = ult[(ult.nota >= nota_min) & (ult.min_prev >= min_prev)]
    filas = []
    for r in top.itertuples():
        eqm = D[D.equipo == r.equipo]
        st = set(tit[tit.pid == r.pid].eid)
        con, sin = eqm[eqm.eid.isin(st)], eqm[~eqm.eid.isin(st)]
        if len(con) < 10 or len(sin) < 5:
            continue
        filas.append({"jugador": r.nombre, "equipo": r.equipo, "liga": r.liga, "nota": round(r.nota, 2),
                      "con_n": len(con), "sin_n": len(sin),
                      "gana_con": round(con.gana.mean(), 3), "esperado_con": round(con.p_gana.mean(), 3),
                      "gana_sin": round(sin.gana.mean(), 3), "esperado_sin": round(sin.p_gana.mean(), 3),
                      "goles_con": round(con.gf.mean(), 2), "goles_sin": round(sin.gf.mean(), 2)})
    F = pd.DataFrame(filas)
    F["efecto_vs_cuota"] = ((F.gana_con - F.esperado_con) - (F.gana_sin - F.esperado_sin)).round(3)
    F["efecto_bruto"] = (F.gana_con - F.gana_sin).round(3)
    return F.sort_values("nota", ascending=False)


def main():
    res = {}
    conj = [["lp"], ["dif_xi_aus", "dif_top3_fuera_lista"], ["dh"], ["dh", "dd"], ["dh", "dd", "lp"],
            ["dif_xi_aus", "dif_top3_fuera_lista", "dh", "dd"]]
    for nombre, archivo, col in (("completo_12_ligas", "tabla_nota_det.csv.gz", "nota"),
                                 ("basico_23_ligas", "tabla_nota_basica.csv.gz", "nota_basica")):
        D = cargar(archivo, col)
        res[nombre] = {b: comparar(D, b, conj) for b in ("p_gana", "p_gana_open", "p_gana_mod")}
    J = pd.read_csv(SAL / "jugador_partido.csv.gz", dtype={"eid": str, "pid": str}, low_memory=False)
    R = ij.ranking(J[J.liga.isin(ij.DETALLADAS)])
    R[["nombre", "equipo", "liga", "grupo", "min_prev", "nota", "nota_basica", "fecha"]].to_csv(
        SAL / "ranking_actual.csv", index=False)
    F = con_sin(J, cargar("tabla_nota_det.csv.gz", "nota"))
    F.to_csv(SAL / "con_sin.csv", index=False)
    res["con_sin"] = {"jugadores": int(len(F)), "efecto_vs_cuota_medio": round(float(F.efecto_vs_cuota.mean()), 3),
                      "efecto_vs_cuota_ponderado": round(float(np.average(F.efecto_vs_cuota, weights=F.sin_n)), 3),
                      "efecto_bruto_medio": round(float(F.efecto_bruto.mean()), 3)}
    json.dump(res, open(SAL / "comparacion.json", "w"), ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
