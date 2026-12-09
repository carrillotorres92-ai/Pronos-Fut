#!/usr/bin/env python3
"""Cuotas de último momento: refresca la probabilidad final de los partidos que empiezan pronto.

Las cuotas de cierre fueron más precisas que las previas en 7,667 partidos de las 7 ligas europeas
(RPS −0.5%, z −3.9): incorporan alineaciones y noticias de última hora. La actualización completa
corre cada 6 horas, así que un partido puede publicarse con cuotas de hasta 6 horas antes. Este
script, pensado para correr cada hora, toma para cada partido que empieza en los próximos
`--ventana` minutos la línea 1X2 más reciente de ESPN (DraftKings) y recalcula solo la mezcla
mercado/modelo (w_market de stat_models; el modelo no se reentrena). Actualiza:

    datos/dashboard/partidos.json   p_mercado_*, cuota_*, p_*_aj, fuente, cuotas_hora
    datos/dashboard/mercados.json   resultado y doble oportunidad de esos partidos
    datos/registro_pronosticos.csv  una fila nueva por partido (fuente "mercado-cierre"), que pasa
                                    a ser la evaluada por ser la última antes del partido

Alineación confirmada (15-nov-2026): en las ligas de alineaciones.LIGAS_ALINEACION, si ESPN ya publicó
los titulares, ajusta los goles esperados del modelo con alineaciones.factores_goles (validado fuera de
muestra: log loss del 1X2 del modelo −0.26%) y con ellos el 1X2 del modelo, los mercados de goles y los
derivados de la matriz (hándicap, empate no válido, goles por equipo, marcador exacto, par/impar). Un
partido sin cuotas también se actualiza si tiene alineación. Campos nuevos en partidos.json:
alineacion_hora, alin_factor_local, alin_factor_visita.

Bajas de la alineación (9-dic-2026): en todas las ligas de JUG_LIGAS, con la alineación confirmada se cuentan,
por equipo, los jugadores del top 3 ofensivo que no están en la lista y los del XI habitual que no son titulares
(alineaciones.bajas_equipo) y se mueve el 1X2 del modelo (alineaciones.ajustar_1x2). En las 7 ligas con ajuste de goles, el 1X2 del modelo se mueve
solo por las bajas (no se suma el de la matriz de goles, que mide casi lo mismo). La cuota no se toca (frente al
cierre no mejoró fuera de muestra); con cuotas, lo publicado solo cambia en la parte del modelo (w_market < 1).
Campos nuevos: alin_bajas_local/visita, alin_xi_aus_local/visita, alin_fuera_lista, alin_logit_modelo y
alin_logit_mercado_sombra (lo que movería la cuota; solo para medirlo).

No hace nada si la actualización completa escribió partidos.json hace menos de 25 minutos (para no
cruzarse con ella) o si ningún partido entra en la ventana. Sale con código 0 y dice si hay algo
que subir ("ACTUALIZADOS: n").

    python scripts/cuotas_previas.py [--ventana-min 5 --ventana 75]
    python scripts/cuotas_previas.py --evaluar     compara, con partidos ya jugados, la publicación
                                                   anterior frente a la de último momento
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from espn import SLUGS, URL, _fd_namer, _odds_scoreboard, _odds_summary, names_to_fd
from europa import COPAS_POOL
from fd_common import DATA_DIR, load_league
from models import implied_probs, score_matrix_from
from stat_models import W_TOTALS, a_sin_cuotas, calibrar, w_market
import alineaciones as AL

JUG_LIGAS = ("E0", "SP1", "I1", "D1", "F1", "N1", "P1", "MEX", "USA", "UCL", "UEL", "UECL", "SAU",
             "T1", "B1", "AUT", "BRA", "ARG", "G1", "DNK", "E1", "E2", "E3")


def _mk(lam, mu):
    """Probabilidades crudas de la matriz (sin ρ: solo se usan diferencias entre dos matrices)."""
    M = score_matrix_from(lam, mu, 0.0)
    i, j = np.indices(M.shape)
    return M, {"p1x2": (float(M[i > j].sum()), float(np.trace(M)), float(M[i < j].sum())),
               "over": {ln: float(M[(i + j) > ln].sum()) for ln in (1.5, 2.5, 3.5)},
               "btts": float(M[1:, 1:].sum()), "tot01": float(M[(i + j) <= 1].sum())}


def _derivado(code, M, aj):
    """Probabilidad de un código derivado de la matriz reescalada al 1X2 final (como dashboard_export.derivados)."""
    i, j = np.indices(M.shape)
    M = M.copy()
    for mask, obj in ((i > j, aj[0]), (i == j, aj[1]), (i < j, aj[2])):
        t = M[mask].sum()
        if t > 0:
            M = np.where(mask, M * obj / t, M)
    M = M / M.sum()
    d = i - j
    if code.startswith("hc_"):
        h = float(code.split(":")[1])
        return float(M[(d if code[3] == "l" else -d) + h > 0].sum())
    if code in ("dnb_1", "dnb_2"):
        nd = aj[0] + aj[2]
        return (aj[0] if code == "dnb_1" else aj[2]) / nd if nd > 0 else None
    if code.startswith(("gl_", "gv_")):
        ln = float(code.split(":")[1])
        marg = M.sum(axis=1 if code[1] == "l" else 0)
        k = np.arange(len(marg))
        po = float(marg[k > ln].sum())
        return po if "_mas:" in code else 1 - po
    if code == "gana_cero_1":
        return float(M[(i > j) & (j == 0)].sum())
    if code == "gana_cero_2":
        return float(M[(i < j) & (i == 0)].sum())
    if code in ("par", "impar"):
        pp = float(M[(i + j) % 2 == 0].sum())
        return pp if code == "par" else 1 - pp
    if code.startswith("ms:"):
        a, b = map(int, code[3:].split("-"))
        return float(M[a, b]) if a < M.shape[0] and b < M.shape[1] else None
    return None

DASH = DATA_DIR / "dashboard"
REGISTRO = DATA_DIR / "registro_pronosticos.csv"
FUENTE = "mercado-cierre"


def eventos(code: str, dia: str) -> list[dict]:
    """Partidos de ESPN de ese día (AAAAMMDD) con su id, estado y nombres."""
    import urllib.request
    req = urllib.request.Request(URL.format(slug=SLUGS[code], d=dia), headers={"User-Agent": "Mozilla/5.0 futbol-predictor"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            evs = json.loads(r.read()).get("events", [])
    except Exception:
        return []
    out = []
    for e in evs:
        try:
            c = e["competitions"][0]
            side = {t["homeAway"]: t["team"]["displayName"] for t in c["competitors"]}
            out.append({"id": e["id"], "home": side["home"], "away": side["away"], "comp": c,
                        "estado": c["status"]["type"].get("state", "pre")})
        except (KeyError, IndexError):
            continue
    return out


def namer(code: str):
    df = load_league(code)
    teams = set(df.home) | set(df.away)
    to_fd = names_to_fd(COPAS_POOL[code][0], DATA_DIR) if code in COPAS_POOL else None
    return _fd_namer(code, teams, DATA_DIR, to_fd)


def refrescar(vmin: int, vmax: int) -> int:
    pf = DASH / "partidos.json"
    edad = (time.time() - pf.stat().st_mtime) / 60
    if edad < 25:
        print(f"La actualización completa escribió partidos.json hace {edad:.0f} min: no se toca. ACTUALIZADOS: 0")
        return 0
    P = json.loads(pf.read_text(encoding="utf-8"))
    ahora = datetime.now()
    sel = []
    for p in P:
        if not p.get("hora") or not p.get("clave"):
            continue
        ko = datetime.strptime(f"{p['fecha']} {p['hora']}", "%Y-%m-%d %H:%M")
        if timedelta(minutes=vmin) <= ko - ahora <= timedelta(minutes=vmax):
            sel.append(p)
    if not sel:
        print(f"Ningún partido empieza entre {vmin} y {vmax} minutos. ACTUALIZADOS: 0")
        return 0
    cambios = []
    cache_ev, cache_nm = {}, {}
    L = None   # alineaciones históricas: se cargan solo si algún partido ya tiene titulares
    for p in sel:
        code, home, away = p["clave"].split("|")
        if code not in SLUGS:
            continue
        dia = p["fecha"].replace("-", "")
        # ESPN usa la fecha UTC: un partido nocturno local puede estar en el día siguiente
        for d in (dia, (datetime.strptime(dia, "%Y%m%d") + timedelta(days=1)).strftime("%Y%m%d")):
            if (code, d) not in cache_ev:
                cache_ev[(code, d)] = eventos(code, d)
        if code not in cache_nm:
            cache_nm[code] = namer(code)
        fd = cache_nm[code]
        ev = next((e for d in (dia, (datetime.strptime(dia, "%Y%m%d") + timedelta(days=1)).strftime("%Y%m%d"))
                   for e in cache_ev[(code, d)] if fd(e["home"]) == home and fd(e["away"]) == away), None)
        if ev is None or ev["estado"] != "pre":
            continue
        odds = _odds_scoreboard(ev["comp"])
        if not np.isfinite(odds[0]):
            odds = _odds_summary(SLUGS[code], ev["id"])
        con_cuotas = bool(np.isfinite(odds[0]))
        # alineación confirmada: goles (7 ligas) y bajas del 1X2 (todas las ligas con alineaciones)
        fh = fa = None
        s_mod = None
        if code in JUG_LIGAS and not p.get("alineacion_hora"):
            al = AL.alineacion_confirmada(SLUGS[code], ev["id"])
            if al:
                if L is None:
                    import jugadores as J
                    L = J.load_all(JUG_LIGAS, DATA_DIR)
                ko = f"{p['fecha']} {p['hora']}"
                if code in AL.LIGAS_ALINEACION:
                    ih = AL.indices_partido(L, al["home"]["team"], al["home"]["titulares"], ko)
                    ia = AL.indices_partido(L, al["away"]["team"], al["away"]["titulares"], ko)
                    if ih and ia:
                        fh, fa = AL.factores_goles(ih, ia)
                bh, ba = (AL.bajas_equipo(L, al[k]["team"], [t for t, _ in al[k]["titulares"]], al[k]["convocados"],
                                          ko, comp=code) for k in ("home", "away"))
                if bh and ba:
                    s_mod = AL.desplazamiento(bh, ba)
                    p.update({"alin_bajas_local": bh["top3_fuera_lista"], "alin_bajas_visita": ba["top3_fuera_lista"],
                              "alin_xi_aus_local": bh["xi_aus"], "alin_xi_aus_visita": ba["xi_aus"],
                              "alin_fuera_lista": ", ".join(bh["fuera_lista"] + ba["fuera_lista"]),
                              "alin_logit_modelo": round(s_mod, 4),
                              "alin_logit_mercado_sombra": round(AL.desplazamiento(bh, ba, sombra_mercado=True), 4)})
                    if fh is None:
                        p["alineacion_hora"] = ahora.strftime("%H:%M")
        if not con_cuotas and fh is None and s_mod is None:
            continue
        antes = [p["p_local_aj"], p["p_empate_aj"], p["p_visita_aj"]]
        model = [float(p["p_local"]), float(p["p_empate"]), float(p["p_visita"])]
        m_old = model
        if s_mod is not None:   # bajas de la alineación (en las 7 ligas sustituye al 1X2 de la matriz de goles)
            model = AL.ajustar_1x2(model, s_mod)
        lam0, mu0 = float(p["goles_local"]), float(p["goles_visita"])
        lam1, mu1 = lam0, mu0
        M1 = None
        if fh is not None:
            lam1, mu1 = lam0 * fh, mu0 * fa
            M0, r0 = _mk(lam0, mu0)
            M1, r1 = _mk(lam1, mu1)
            if s_mod is None:   # sin ajuste por bajas, el 1X2 del modelo se mueve con la matriz de goles
                model = [max(model[k] + r1["p1x2"][k] - r0["p1x2"][k], 0.01) for k in range(3)]
                model = [v / sum(model) for v in model]
            # totales publicados (40% modelo + 60% frecuencia): se mueven con el peso del modelo
            dlt = lambda a, b: W_TOTALS * (a - b)
            for ln, f in ((1.5, "over_1_5"), (2.5, "over_2_5"), (3.5, "over_3_5")):
                if p.get(f) is not None:
                    p[f] = float(np.clip(p[f] + dlt(r1["over"][ln], r0["over"][ln]), 0.01, 0.99))
            if p.get("ambos_marcan") is not None:
                p["ambos_marcan"] = float(np.clip(p["ambos_marcan"] + dlt(r1["btts"], r0["btts"]), 0.01, 0.99))
            if all(p.get(f) is not None for f in ("over_1_5", "over_3_5")):
                p["tot_0_1"], p["tot_4_mas"] = 1 - p["over_1_5"], p["over_3_5"]
                p["tot_2_3"] = p["over_1_5"] - p["over_3_5"]
            p.update({"p_local": model[0], "p_empate": model[1], "p_visita": model[2],
                      "goles_local": lam1, "goles_visita": mu1, "goles_total": lam1 + mu1,
                      "alineacion_hora": ahora.strftime("%H:%M"), "alin_factor_local": round(fh, 4),
                      "alin_factor_visita": round(fa, 4)})
            p["_delta_tot"] = {"goles": {ln: dlt(r1["over"][ln], r0["over"][ln]) for ln in (1.5, 2.5, 3.5)},
                               "btts": dlt(r1["btts"], r0["btts"])}
        if s_mod is not None and fh is None:
            p.update({"p_local": model[0], "p_empate": model[1], "p_visita": model[2]})
        if con_cuotas:
            mkt = implied_probs(*odds)
            wm = w_market(code)
            aj = [wm * mkt[k] + (1 - wm) * model[k] for k in range(3)]
            p.update({"p_mercado_local": mkt[0], "p_mercado_empate": mkt[1], "p_mercado_visita": mkt[2],
                      "cuota_local": float(odds[0]), "cuota_empate": float(odds[1]), "cuota_visita": float(odds[2]),
                      "fuente": "mercado", "ajustado": False, "cuotas_hora": ahora.strftime("%H:%M")})
        elif p.get("fuente") == "mercado":   # cuota anterior: misma mezcla con el modelo nuevo
            mkt = [float(p["p_mercado_local"]), float(p["p_mercado_empate"]), float(p["p_mercado_visita"])]
            wm = w_market(code)
            aj = [wm * mkt[k] + (1 - wm) * model[k] for k in range(3)]
        else:                                # sin cuotas: se conserva el ajuste por noticias
            c0, c1 = calibrar(m_old, a_sin_cuotas(code)), calibrar(model, a_sin_cuotas(code))
            aj = [max(antes[k] + c1[k] - c0[k], 0.01) for k in range(3)]
        s_ = sum(aj)
        aj = [v / s_ for v in aj]
        p.update({"p_local_aj": aj[0], "p_empate_aj": aj[1], "p_visita_aj": aj[2]})
        # escenarios con la probabilidad final de cada resultado (como dashboard_export), de menos a más probable;
        # antes del 24-nov-2026 quedaban con el 1X2 anterior a la cuota de último momento
        idx = {"Gana local": 0, "Empate": 1, "Gana visitante": 2}
        esc = [{c: p.get(f"esc{n}_{c}") for c in ("resultado", "marcador", "prob_marcador")} for n in (1, 2, 3)]
        if all(e["resultado"] in idx for e in esc):
            for n, e in enumerate(sorted(esc, key=lambda e: aj[idx[e["resultado"]]]), 1):
                p.update({f"esc{n}_resultado": e["resultado"], f"esc{n}_marcador": e["marcador"],
                          f"esc{n}_prob": aj[idx[e["resultado"]]], f"esc{n}_prob_marcador": e["prob_marcador"]})
        cambios.append((p, code, home, away, odds if con_cuotas else (np.nan,) * 3, aj, antes, M1))
    if not cambios:
        print(f"{len(sel)} partidos en la ventana, ninguno con línea nueva ni alineación en ESPN. ACTUALIZADOS: 0")
        return 0
    deltas = {c[0]["id"]: c[0].pop("_delta_tot", None) for c in cambios}
    pf.write_text(json.dumps(P, ensure_ascii=False, indent=1), encoding="utf-8")
    # mercados: resultado y doble oportunidad
    mf = DASH / "mercados.json"
    M = json.loads(mf.read_text(encoding="utf-8"))
    por_id = {c[0]["id"]: c for c in cambios}
    for r in M:
        c = por_id.get(r["id"])
        if not c:
            continue
        _, _, _, _, odds, aj, _, M1 = c
        k = r["sel"].split("|", 1)[1]
        v = {"1": aj[0], "X": aj[1], "2": aj[2], "1X": aj[0] + aj[1], "X2": aj[1] + aj[2], "12": aj[0] + aj[2]}.get(k)
        if v is None and k in ("dnb_1", "dnb_2"):
            v = _derivado(k, np.ones((2, 2)), aj)
        if v is None and M1 is not None:
            dt = deltas.get(r["id"]) or {}
            if k.startswith(("goles_mas:", "goles_menos:")):
                ln = float(k.split(":")[1])
                d = dt.get("goles", {}).get(ln, 0.0)
                v = float(np.clip(r["prob"] + (d if "_mas:" in k else -d), 0.01, 0.99))
            elif k in ("btts_si", "btts_no"):
                d = dt.get("btts", 0.0)
                v = float(np.clip(r["prob"] + (d if k == "btts_si" else -d), 0.01, 0.99))
            else:
                v = _derivado(k, M1, aj)
        if v is None:
            continue
        r["prob"] = round(v, 4)
        r["cuota_justa"] = round(1 / v, 2) if v > 0 else None
        if k in ("1", "X", "2") and np.isfinite(odds[0]):
            r["cuota"] = float(odds["1X2".index(k)])
    mf.write_text(json.dumps(M, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    import partes  # partes < 1 MB que sube la tarea (19-nov-2026)
    partes.escribir_partes("mercados", M, DASH, clave="id")
    # registro: copia de la última fila de cada partido con las probabilidades nuevas
    R = pd.read_csv(REGISTRO)
    nuevas = []
    for p, code, home, away, odds, aj, _, _ in cambios:
        prev = R[(R.liga == code) & (R.local == home) & (R.visitante == away) & (R.fecha_partido == p["fecha"])]
        if prev.empty:
            continue
        f = prev.sort_values("fecha_prediccion").iloc[-1].copy()
        f["fecha_prediccion"] = ahora.strftime("%Y-%m-%dT%H:%M")
        f["p_final_l"], f["p_final_e"], f["p_final_v"] = aj
        if np.isfinite(odds[0]):
            f["cuota_l"], f["cuota_e"], f["cuota_v"] = odds
        if p.get("alineacion_hora") or p.get("alin_logit_modelo") is not None:
            f["p_modelo_l"], f["p_modelo_e"], f["p_modelo_v"] = p["p_local"], p["p_empate"], p["p_visita"]
            f["xg_l"], f["xg_v"] = p["goles_local"], p["goles_visita"]
            f["over_2_5"], f["btts"] = p.get("over_2_5", f["over_2_5"]), p.get("ambos_marcan", f["btts"])
        f["fuente"] = FUENTE if np.isfinite(odds[0]) else "modelo-alineacion"
        ini = pd.Timestamp(f"{p['fecha']} {p['hora']}")
        f["inicio"] = ini.strftime("%Y-%m-%dT%H:%M")
        f["horizonte_min"] = round((ini - pd.Timestamp(ahora)).total_seconds() / 60)
        nuevas.append(f)
    if nuevas:
        pd.concat([R, pd.DataFrame(nuevas)], ignore_index=True).to_csv(REGISTRO, index=False)
    for p, code, *_, aj, antes, M1 in cambios:
        al = f"  · alineación: goles ×{p['alin_factor_local']:.2f} / ×{p['alin_factor_visita']:.2f}" if M1 is not None else ""
        if p.get("alin_logit_modelo") is not None:
            al += (f"  · bajas top 3 {p['alin_bajas_local']}-{p['alin_bajas_visita']}, XI {p['alin_xi_aus_local']}-"
                   f"{p['alin_xi_aus_visita']}" + (f" ({p['alin_fuera_lista']})" if p.get("alin_fuera_lista") else ""))
        print(f"  {p['liga']}: {p['local']} – {p['visitante']} {p['hora']}  "
              f"{'/'.join(f'{x:.0%}' for x in antes)} → {'/'.join(f'{x:.0%}' for x in aj)}{al}")
    print(f"ACTUALIZADOS: {len(cambios)}")
    return len(cambios)


def evaluar():
    """Para partidos jugados con fila de último momento: RPS de esa fila frente a la anterior."""
    R = pd.read_csv(REGISTRO)
    tard = R[R.fuente == FUENTE]
    if tard.empty:
        print("Todavía no hay partidos con cuotas de último momento.")
        return
    filas = []
    for (code, home, away, fecha), g in R[R.set_index(["liga", "local", "visitante", "fecha_partido"]).index.isin(
            list(zip(tard.liga, tard.local, tard.visitante, tard.fecha_partido)))].groupby(
            ["liga", "local", "visitante", "fecha_partido"]):
        g = g.sort_values("fecha_prediccion")
        late, early = g[g.fuente == FUENTE].iloc[-1], g[g.fuente != FUENTE]
        if early.empty:
            continue
        early = early.iloc[-1]
        df = load_league(code).dropna(subset=["hg", "ag"])
        m = df[(df.home == home) & (df.away == away) & ((df.date - pd.Timestamp(fecha)).dt.days.abs() <= 1)]
        if m.empty:
            continue
        hg, ag = m.iloc[0].hg, m.iloc[0].ag
        y = 0 if hg > ag else 1 if hg == ag else 2
        Y = np.eye(3)[y]
        rps = lambda P: float((((np.cumsum(P) - np.cumsum(Y))[:2]) ** 2).sum() / 2)
        filas.append({"liga": code, "partido": f"{home} – {away}",
                      "rps_antes": rps(np.array([early.p_final_l, early.p_final_e, early.p_final_v])),
                      "rps_cierre": rps(np.array([late.p_final_l, late.p_final_e, late.p_final_v]))})
    if not filas:
        print("Aún no hay partidos jugados con ambas versiones.")
        return
    E = pd.DataFrame(filas)
    d = E.rps_cierre - E.rps_antes
    z = d.mean() / d.std(ddof=1) * np.sqrt(len(d)) if len(d) > 1 and d.std(ddof=1) > 0 else float("nan")
    print(f"{len(E)} partidos · RPS publicación anterior {E.rps_antes.mean():.4f} · último momento "
          f"{E.rps_cierre.mean():.4f} ({d.mean() / E.rps_antes.mean():+.2%}, z {z:.2f}; negativo = mejora)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ventana-min", type=int, default=5)
    ap.add_argument("--ventana", type=int, default=75, help="minutos máximos antes del inicio")
    ap.add_argument("--evaluar", action="store_true")
    a = ap.parse_args()
    if a.evaluar:
        evaluar()
    else:
        refrescar(a.ventana_min, a.ventana)


if __name__ == "__main__":
    main()
