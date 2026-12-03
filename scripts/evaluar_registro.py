#!/usr/bin/env python3
"""Evalúa los pronósticos publicados (registro de dashboard_export.py) contra los resultados
reales. A diferencia del backtest, aquí solo cuentan pronósticos guardados *antes* del
partido: es el rendimiento real del sistema, con las noticias y la mezcla con el mercado
tal como se publicaron.

Lee futbol_data/registro_pronosticos.csv y los resultados de cada liga (futbol_data/<LIGA>.csv)
y escribe futbol_data/dashboard/rendimiento.json (una fila por liga y una "Todas").

Ejemplo:
    python scripts/evaluar_registro.py
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from registro_util import previas

from dashboard_export import LABEL
from fd_common import DATA_DIR, load_league, played
from models import implied_probs
import noticias as NOT

REGISTRO = "registro_pronosticos.csv"
LIGAS_EXCLUIDAS: set[str] = set()  # BRA y ARG estuvieron fuera del 31-oct al 22-nov-2026; volvieron a pedido del usuario
# Fechas locales verificadas contra ESPN (24-nov-2026) para registros viejos que guardaron la fecha del Reino Unido
# o una fecha reprogramada: "liga|local|visitante|fecha_mostrada" -> fecha real en hora local.
_FL = DATA_DIR / "fechas_locales.json"
FECHAS_LOCALES: dict = json.loads(_FL.read_text(encoding="utf-8")) if _FL.exists() else {}


def rps(P, y):
    Y = np.eye(3)[y]
    return float((((np.cumsum(P, 1) - np.cumsum(Y, 1))[:, :2]) ** 2).sum(1).mean() / 2)


def logloss(P, y):
    return float(-np.log(np.clip(P[np.arange(len(y)), y], 1e-12, None)).mean())


STAT_TOT = {"tap": ("h_sot", "a_sot"), "cor": ("h_corners", "a_corners"), "fal": ("h_fouls", "a_fouls"),
            "ama": ("h_yellow", "a_yellow")}


def settle(code, r) -> float:
    """1 si la selección `code` (de dashboard_export.market_rows) se cumplió, 0 si no, NaN si
    faltan datos para liquidarla."""
    if not isinstance(code, str) or not code:
        return np.nan
    hg, ag = r.hg, r.ag
    simple = {"1": hg > ag, "X": hg == ag, "2": hg < ag, "1X": hg >= ag, "X2": hg <= ag, "12": hg != ag,
              "btts_si": hg > 0 and ag > 0, "btts_no": not (hg > 0 and ag > 0)}
    if code in simple:
        return float(simple[code])
    # mercados derivados de la matriz (15-nov-2026)
    tot = hg + ag
    if code in ("dnb_1", "dnb_2"):
        return np.nan if hg == ag else float((hg > ag) if code == "dnb_1" else (hg < ag))
    if code in ("par", "impar"):
        return float(tot % 2 == (0 if code == "par" else 1))
    if code == "gana_cero_1":
        return float(hg > ag and ag == 0)
    if code == "gana_cero_2":
        return float(hg < ag and hg == 0)
    if code.startswith("hc_"):
        side, h = code[3], float(code.split(":")[1])
        return float((hg - ag if side == "l" else ag - hg) + h > 0)
    if code.startswith("ms:"):
        a, b = code[3:].split("-")
        return float(hg == int(a) and ag == int(b))
    if code.startswith(("1t_1", "1t_X", "1t_2", "mmg_", "htft:", "2t_")):
        _v = lambda k: r.get(k, np.nan) if hasattr(r, "get") else getattr(r, k, np.nan)
        h1, a1 = _v("hthg"), _v("htag")
        if pd.isna(h1) or pd.isna(a1):
            return np.nan
        g1, g2 = h1 + a1, tot - h1 - a1
        lab = lambda x, y: "1" if x > y else "X" if x == y else "2"
        if code in ("1t_1", "1t_X", "1t_2"):
            return float(lab(h1, a1) == code[3])
        if code.startswith("mmg_"):
            return float(lab(g1, g2) == code[4])
        if code.startswith("htft:"):
            return float(f"{lab(h1, a1)}/{lab(hg, ag)}" == code[5:])
        ln = float(code.split(":")[1])
        return float(g2 > ln) if code.startswith("2t_mas") else float(g2 < ln)
    if code.startswith(("gl_", "gv_")):
        v, ln = (hg if code[1] == "l" else ag), float(code.split(":")[1])
        return float(v > ln) if "_mas:" in code else float(v < ln)
    kind, ln = code.split(":")
    pre, side = kind.rsplit("_", 1)
    if pre == "goles":
        v = hg + ag
    elif pre == "1t":
        v = r.hthg + r.htag
    else:
        a, b = STAT_TOT[pre]
        v = r[a] + r[b]
    if pd.isna(v):
        return np.nan
    return float(v > float(ln)) if side == "mas" else float(v < float(ln))


def evaluate(log: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for code, lg in log.groupby("liga"):
        try:
            res = played(load_league(code))
        except SystemExit:
            continue
        lg = previas(lg)  # solo publicaciones anteriores a la hora de inicio
        lg["fecha_partido"] = pd.to_datetime(lg["fecha_partido"])
        lg["dia_pred"] = pd.to_datetime(lg["fecha_prediccion"]).dt.normalize()
        stat_cols = [c for c in ("hthg", "htag", *sum(STAT_TOT.values(), ())) if c in res.columns]
        m = lg.merge(res[["date", "home", "away", "hg", "ag", "odds_h", "odds_d", "odds_a", *stat_cols]],
                     left_on=["local", "visitante"], right_on=["home", "away"])
        m = m[(m.date - m.fecha_partido).dt.days.abs() <= 3]
        # si hay dos resultados del mismo cruce cerca (copa y liga), cada pronóstico se queda con el más cercano
        m = m.assign(_d=(m.date - m.fecha_partido).dt.days.abs()).sort_values("_d") \
             .drop_duplicates(["local", "visitante", "fecha_prediccion", "fecha_partido"])
        m = m[m.dia_pred <= m.date.dt.normalize()]          # solo pronósticos previos al partido
        if m.empty:
            continue
        m = m.sort_values("fecha_prediccion").groupby(["local", "visitante", "date"]).tail(1)
        # línea base: frecuencias de la liga antes del primer pronóstico evaluado
        prev = res[res.date < m.date.min()]
        base = np.array([(prev.hg > prev.ag).mean(), (prev.hg == prev.ag).mean(), (prev.hg < prev.ag).mean()])
        for _, r in m.iterrows():
            # cuotas de cierre de football-data; si el resultado aún viene de ESPN (sin cuotas),
            # las que se publicaron con el pronóstico
            mk = next((implied_probs(*o) for o in ((r.odds_h, r.odds_d, r.odds_a), (r.cuota_l, r.cuota_e, r.cuota_v))
                       if all(pd.notna(x) and x > 1 for x in o)), None)
            # fecha local (24-nov-2026): football-data fecha en hora del Reino Unido, así que los partidos
            # nocturnos de América salían con el día siguiente; la del registro viene de ESPN en hora local
            fecha = r.fecha_partido if (r.date.normalize() - r.fecha_partido.normalize()).days == 1 else r.date
            fecha = pd.Timestamp(FECHAS_LOCALES.get(f"{code}|{r.local}|{r.visitante}|{fecha:%Y-%m-%d}", fecha))
            row = {"liga": LABEL.get(code, code), "date": fecha,
                   "y": 0 if r.hg > r.ag else 1 if r.hg == r.ag else 2,
                   "final": [r.p_final_l, r.p_final_e, r.p_final_v],
                   "modelo": [r.p_modelo_l, r.p_modelo_e, r.p_modelo_v],
                   "base": list(base), "mercado": list(mk) if mk else None,
                   "o25_p": r.over_2_5, "o25": int(r.hg + r.ag > 2.5),
                   "btts_p": r.get("btts", np.nan), "btts": int(r.hg > 0 and r.ag > 0),
                   "rec_ok": settle(r.get("rec_codigo"), r), "rec_prob": r.get("rec_prob", np.nan),
                   "rec_mercado": r.get("rec_mercado"),
                   "ac_ok": settle(r.get("ac_codigo"), r), "ac_prob": r.get("ac_prob", np.nan),
                   "ac_mercado": r.get("ac_mercado"), "codigo": code, "local": r.local, "visitante": r.visitante,
                   "hg": int(r.hg), "ag": int(r.ag), "fuente": r.get("fuente"), "fecha_prediccion": r.fecha_prediccion,
                   "xg": r.get("xg_l", np.nan) + r.get("xg_v", np.nan)}
            # noticias (3-dic-2026): probabilidad con y sin el delta, también en sombra con cuotas
            if pd.notna(r.get("p_con_noticias_l", np.nan)):
                row["sin_noticias"] = [r.p_sin_noticias_l, r.p_sin_noticias_e, r.p_sin_noticias_v]
                row["con_noticias"] = [r.p_con_noticias_l, r.p_con_noticias_e, r.p_con_noticias_v]
            # error absoluto de los totales esperados (columnas del registro desde 2026.10b)
            for k, (a_, b_) in STAT_TOT.items():
                if pd.notna(r.get(f"{k}_e", np.nan)) and a_ in r and pd.notna(r[a_]):
                    row[f"{k}_err"] = abs(r[f"{k}_e"] - (r[a_] + r[b_]))
                    row[f"{k}_e"], row[f"{k}_real"] = r[f"{k}_e"], r[a_] + r[b_]
            rows.append(row)
    return pd.DataFrame(rows)


def summarize(E: pd.DataFrame) -> list[dict]:
    out = []
    groups = [(liga, g) for liga, g in E.groupby("liga")] + ([("Todas", E)] if E.liga.nunique() > 1 else [])
    for liga, g in groups:
        y = g.y.to_numpy()
        P = {k: np.vstack(g[k].to_numpy()) for k in ("final", "modelo", "base")}
        mk = g.mercado.notna().to_numpy()
        row = {"liga": liga, "partidos": int(len(g)),
               "desde": g.date.min().strftime("%Y-%m-%d"), "hasta": g.date.max().strftime("%Y-%m-%d"),
               "rps_final": round(rps(P["final"], y), 4), "rps_modelo": round(rps(P["modelo"], y), 4),
               "rps_base": round(rps(P["base"], y), 4),
               "logloss_final": round(logloss(P["final"], y), 4),
               "acierto": round(float((P["final"].argmax(1) == y).mean()), 4),
               "rps_mercado": None, "rps_final_con_cuotas": None, "partidos_con_cuotas": int(mk.sum())}
        rec = g.dropna(subset=["rec_ok"]) if "rec_ok" in g else g.iloc[:0]
        row["rec_partidos"] = int(len(rec))
        row["rec_acierto"] = round(float(rec.rec_ok.mean()), 4) if len(rec) else None
        row["rec_prob_media"] = round(float(rec.rec_prob.mean()), 4) if len(rec) else None
        ac = g.dropna(subset=["ac_ok"]) if "ac_ok" in g else g.iloc[:0]  # Alta confianza (3-dic-2026)
        row["ac_partidos"] = int(len(ac))
        row["ac_acierto"] = round(float(ac.ac_ok.mean()), 4) if len(ac) else None
        row["ac_prob_media"] = round(float(ac.ac_prob.mean()), 4) if len(ac) else None
        for k in STAT_TOT:
            col = f"{k}_err"
            row[f"{k}_mae"] = round(float(g[col].mean()), 2) if col in g and g[col].notna().any() else None
        if mk.sum() >= 5:
            Pm = np.vstack(g.mercado[mk].to_numpy())
            row["rps_mercado"] = round(rps(Pm, y[mk]), 4)
            row["rps_final_con_cuotas"] = round(rps(P["final"][mk], y[mk]), 4)
        out.append(row)
    return out


def rows_export(E: pd.DataFrame) -> list[dict]:
    """Una fila por partido evaluado para el dashboard de evaluación: probabilidades
    publicadas, resultado y el error de cada pronóstico (RPS 1X2, Brier de más de 2.5 y ambos
    marcan, recomendación cumplida, error de los totales esperados)."""
    out = []
    lab = {0: "Local", 1: "Empate", 2: "Visitante"}
    num = lambda x, d=4: None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), d)
    for _, r in E.sort_values("date").iterrows():
        y = int(r.y)
        P = np.array(r.final, dtype=float)
        one = lambda p: rps(np.array(p, dtype=float)[None, :], np.array([y]))
        fav = int(P.argmax())
        row = {"partido_id": f"{r.codigo}|{r.local}|{r.visitante}|{r.date:%Y-%m-%d}", "fecha": f"{r.date:%Y-%m-%d}",
               "liga": r.liga, "partido": f"{r.local} – {r.visitante}", "marcador": f"{r.hg}-{r.ag}",
               "resultado": lab[y], "fuente": "Con cuotas" if r.fuente == "mercado" else "Sin cuotas",
               "p_local": num(P[0]), "p_empate": num(P[1]), "p_visita": num(P[2]),
               "favorito": lab[fav], "p_favorito": num(P.max()), "acierto": int(fav == y),
               "p_resultado": num(P[y]), "rps": num(one(r.final)), "rps_modelo": num(one(r.modelo)),
               "rps_base": num(one(r.base)), "rps_mercado": num(one(r.mercado)) if r.mercado is not None else None,
               "goles": int(r.hg + r.ag), "goles_esperados": num(r.xg, 2),
               "p_mas_2_5": num(r.o25_p), "mas_2_5": int(r.o25), "brier_mas_2_5": num((r.o25_p - r.o25) ** 2),
               "p_ambos": num(r.btts_p), "ambos": int(r.btts),
               "brier_ambos": num((r.btts_p - r.btts) ** 2) if pd.notna(r.btts_p) else None,
               "recomendacion": r.rec_mercado if isinstance(r.rec_mercado, str) else None,
               "p_recomendacion": num(r.rec_prob), "recomendacion_ok": None if pd.isna(r.rec_ok) else int(r.rec_ok),
               "alta_confianza": r.get("ac_mercado") if isinstance(r.get("ac_mercado"), str) else None,
               "p_alta_confianza": num(r.get("ac_prob")),
               "alta_confianza_ok": None if pd.isna(r.get("ac_ok", np.nan)) else int(r.get("ac_ok"))}
        for k in STAT_TOT:
            row[f"{k}_esperado"] = num(r.get(f"{k}_e"), 2)
            row[f"{k}_real"] = num(r.get(f"{k}_real"), 0)
            row[f"{k}_error"] = num(r.get(f"{k}_err"), 2)
        out.append(row)
    return out


REGISTRO_JUGADORES = "registro_jugadores.csv"


def evaluate_players(path: Path) -> list[dict]:
    """Pronósticos por jugador contra la alineación y las estadísticas reales de ESPN. Cuenta
    el último pronóstico publicado antes del partido; los mercados se liquidan solo si el
    jugador fue titular (así se publican). Una fila por posición y una "Todas"."""
    if not path.exists():
        return []
    import jugadores as J
    R = pd.read_csv(path)
    if "liga" in R:
        R = R[~R.liga.isin(LIGAS_EXCLUIDAS)]
    R["fecha_partido"] = pd.to_datetime(R.fecha_partido)
    R = R[pd.to_datetime(R.fecha_prediccion).dt.normalize() <= R.fecha_partido]
    R = R[R.index.isin(previas(R.assign(fecha_partido=R.fecha_partido.dt.strftime("%Y-%m-%d"))).index)]
    R = R.sort_values("fecha_prediccion").groupby(["pid", "fecha_partido"]).tail(1)
    R = R[R.fecha_partido < pd.Timestamp.now().normalize()]
    if R.empty:
        return []
    L = J.load_all(sorted(R.liga.unique()), DATA_DIR)
    if L.empty:
        return []
    L = L.assign(pid=L.pid.astype(str))
    R = R.assign(pid=R.pid.astype(str))
    # partidos del equipo cerca de la fecha (para saber si se jugó y si el jugador fue titular)
    games = L.groupby(["eid", "team_es"], as_index=False).date.first()
    m = R.merge(games, left_on="equipo_es", right_on="team_es")
    m = m[(m.date - m.fecha_partido).dt.days.abs() <= 2].drop_duplicates(["pid", "fecha_partido"])
    if m.empty:
        return []
    m = m.merge(L[["eid", "pid", "starter", "g", "sot", "sh", "sv"]], on=["eid", "pid"], how="left")
    m["titular"] = m.starter.fillna(False).astype(bool)
    out = []
    for grp, g in [("Todas", m)] + list(m.groupby("posicion")):
        t = g[g.titular]
        row = {"posicion": grp, "previstos": int(len(g)), "fue_titular": round(float(g.titular.mean()), 4),
               "p_titular_media": round(float(g.p_titular.mean()), 4), "titulares": int(len(t))}
        campo = t[t.posicion != "Portero"]
        if len(campo):
            an, sot1 = (campo.g > 0).astype(int), (campo.sot >= 1).astype(int)
            row.update(anoto=round(float(an.mean()), 4), p_anota_media=round(float(campo.p_anota.mean()), 4),
                       brier_anota=round(float(((campo.p_anota - an) ** 2).mean()), 4),
                       tiro_puerta=round(float(sot1.mean()), 4), p_tiro_puerta_media=round(float(campo.p_tiro_puerta.mean()), 4),
                       brier_tiro_puerta=round(float(((campo.p_tiro_puerta - sot1) ** 2).mean()), 4),
                       error_tiros=round(float((campo.tiros - campo.sh).abs().mean()), 2))
        por = t[t.posicion == "Portero"]
        if len(por):
            row.update(error_atajadas=round(float((por.atajadas - por.sv).abs().mean()), 2),
                       atajadas_reales=round(float(por.sv.mean()), 2), atajadas_esperadas=round(float(por.atajadas.mean()), 2))
        out.append(row)
    return out


REGISTRO_ANALISTA = "registro_analista.csv"


def evaluate_notes(path: Path) -> dict:
    """Notas del analista contra el resultado: Brier del evento que señala cada nota con la
    probabilidad publicada (estadística) y con la del analista. Cuenta la última versión de
    cada nota registrada antes del partido. Resumen total, por factor, por confianza y por
    mercado."""
    empty = {"resumen": None, "por_factor": [], "por_confianza": [], "por_mercado": [], "pendientes": 0}
    if not path.exists():
        return empty
    N = pd.read_csv(path)
    N = N.sort_values("fecha_registro").groupby("nota_id").tail(1)
    N["fecha_partido"] = pd.to_datetime(N.fecha_partido)
    rows = []
    for code, g in N.groupby("liga"):
        try:
            res = played(load_league(code))
        except SystemExit:
            continue
        cols = [c for c in ("hthg", "htag", *sum(STAT_TOT.values(), ())) if c in res.columns]
        m = g.merge(res[["date", "home", "away", "hg", "ag", *cols]], left_on=["local", "visitante"],
                    right_on=["home", "away"])
        m = m[(m.date - m.fecha_partido).dt.days.abs() <= 3]
        for _, r in m.iterrows():
            ok = settle(r.codigo, r)
            if pd.notna(ok):
                rows.append({**r.to_dict(), "ok": ok})
    E = pd.DataFrame(rows)
    out = {**empty, "pendientes": int(len(N) - len(E))}
    if E.empty:
        return out

    def agg(g, **extra):
        bm, bh = ((g.p_modelo - g.ok) ** 2).mean(), ((g.p_humano - g.ok) ** 2).mean()
        return {**extra, "notas": int(len(g)), "se_cumplio": round(float(g.ok.mean()), 4),
                "p_modelo_media": round(float(g.p_modelo.mean()), 4), "p_humano_media": round(float(g.p_humano.mean()), 4),
                "brier_modelo": round(float(bm), 4), "brier_humano": round(float(bh), 4),
                "mejora": round(float(1 - bh / bm), 4) if bm > 0 else None}
    out["resumen"] = agg(E, desde=E.date.min().strftime("%Y-%m-%d"), hasta=E.date.max().strftime("%Y-%m-%d"))
    for col, key in (("factor", "por_factor"), ("confianza", "por_confianza"), ("mercado", "por_mercado")):
        out[key] = [agg(g, **{col: v}) for v, g in E.groupby(col)]
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", help="JSON de salida (def. futbol_data/dashboard/rendimiento.json)")
    a = ap.parse_args()
    out = Path(a.out) if a.out else DATA_DIR / "dashboard" / "rendimiento.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    path = DATA_DIR / REGISTRO
    summary = []
    if path.exists():
        R0 = pd.read_csv(path)
        E = evaluate(R0[~R0.liga.isin(LIGAS_EXCLUIDAS)])  # ligas quitadas del dashboard
        if not E.empty:
            summary = summarize(E)
            (out.parent / "evaluados.json").write_text(
                json.dumps(rows_export(E), ensure_ascii=False, indent=1), encoding="utf-8")
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    ev = NOT.evaluar(E if path.exists() else pd.DataFrame())
    ev["actualizado"] = pd.Timestamp.now().isoformat(timespec="minutes")
    (DATA_DIR / NOT.ARCHIVO_EVAL).write_text(json.dumps(ev, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Noticias: {ev['detalle']}"
          + (f" (RPS con {ev['rps_con']} vs sin {ev['rps_sin']})" if ev.get("partidos") else ""))
    try:
        jug = evaluate_players(DATA_DIR / REGISTRO_JUGADORES)
    except Exception as e:  # sin ESPN no se puede liquidar; se reintenta en la siguiente corrida
        print(f"(evaluación por jugador pendiente: {e})")
        jug = []
    (out.parent / "evaluacion_jugadores.json").write_text(json.dumps(jug, ensure_ascii=False, indent=1), encoding="utf-8")
    if jug:
        t = jug[0]
        print(f"Jugadores evaluados: {t['titulares']} titulares de {t['previstos']} previstos"
              + (f" · anotó {t['anoto']:.1%} vs {t['p_anota_media']:.1%} previsto" if "anoto" in t else ""))
    an = evaluate_notes(DATA_DIR / REGISTRO_ANALISTA)
    (out.parent / "analista.json").write_text(json.dumps({"actualizado": pd.Timestamp.now().isoformat(timespec="minutes"),
                                                          **an}, ensure_ascii=False, indent=1), encoding="utf-8")
    if an["resumen"]:
        s = an["resumen"]
        print(f"Notas del analista evaluadas: {s['notas']} · Brier estadístico {s['brier_modelo']} vs "
              f"analista {s['brier_humano']} (mejora {s['mejora']:+.1%})")
    if not summary:
        print("Todavía no hay pronósticos registrados de partidos ya jugados.")
        return
    t = pd.DataFrame(summary).set_index("liga")
    print(t[["partidos", "acierto", "rps_final", "rps_modelo", "rps_base", "rps_mercado"]].to_string())
    print("RPS: menor es mejor. 'final' = lo publicado (con noticias y mezcla con el mercado).")


if __name__ == "__main__":
    main()
