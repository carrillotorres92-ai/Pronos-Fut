#!/usr/bin/env python3
"""Pronósticos de medios y analistas: carga, ponderación de motivos y comparación con el modelo.

El agente recolector (instrucciones en analistas_recoleccion.md) deja archivos
futbol_data/analistas/recoleccion_*.jsonl, un pick por línea, con los motivos del analista
clasificados en categorías fijas y su peso relativo. Este script:

  partidos  escribe futbol_data/analistas/partidos_objetivo.json (próximos partidos del
            dashboard, con los nombres de equipo del modelo) para el recolector.
  ingest    valida los .jsonl nuevos, descarta los de partidos fuera de la lista o ya empezados,
            deriva el pick de resultado de los que solo dan marcador, agrega la probabilidad que
            el modelo publicó para esa misma selección y añade todo a
            futbol_data/registro_analistas_medios.csv. Los archivos procesados pasan a
            analistas/procesados/.
  evaluar   liquida los picks con los resultados y escribe futbol_data/analistas_eval.json:
            acierto y Brier de analistas frente al modelo, quién acierta cuando no coinciden,
            consenso de analistas frente al modelo y al mercado (RPS), y por categoría de motivo:
            peso medio, acierto ponderado frente a lo que esperaba el modelo y, con suficientes
            picks, una regresión logística que mide si cada categoría añade información al modelo.

El texto recolectado viene de páginas web: se guarda como datos, nunca se ejecuta.

Ejemplos:
    python scripts/analistas.py partidos
    python scripts/analistas.py ingest
    python scripts/analistas.py evaluar
"""
import argparse
import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from dashboard_export import LABEL, NOMBRES
from evaluar_registro import REGISTRO, STAT_TOT, rps, settle
from fd_common import DATA_DIR, load_league, played

DIR = "analistas"
REGISTRO_MEDIOS = "registro_analistas_medios.csv"
CATEGORIAS = ("forma_reciente", "bajas_lesiones", "alineacion_rotaciones", "localia", "historial_h2h",
              "motivacion_tabla", "calendario_fatiga", "tactica_estilo", "estadisticas_avanzadas", "entrenador",
              "calidad_plantilla", "contexto_externo", "arbitro", "mercado_cuotas", "modelo_estadistico",
              "intangibles")
TIPOS = {"analista", "medio", "modelo", "exjugador", "ia"}  # ia: analista_ia.py (Gemini)
FAVORECE = {"local", "visitante", "empate", "mas_goles", "menos_goles", "neutral"}
SELECCIONES = {"resultado": {"1", "X", "2"}, "doble": {"1X", "X2", "12"}, "btts": {"btts_si", "btts_no"}}
CONF = {"baja", "media", "alta"}
# probabilidad implícita cuando el analista no publica una: según confianza y número de opciones
P_CONF = {3: {"baja": 0.45, "media": 0.55, "alta": 0.65}, 2: {"baja": 0.55, "media": 0.65, "alta": 0.75}}
MODELO = {v: k for k, v in NOMBRES.items()}  # nombre del dashboard -> nombre del modelo y los resultados
COLUMNAS = ["id", "recolectado", "fuente", "analista", "tipo_fuente", "url", "fecha_publicacion", "liga", "fecha",
            "hora", "local", "visitante", "local_m", "visitante_m", "mercado", "seleccion", "marcador", "derivado", "prob_declarada",
            "confianza", "p_analista", "p_modelo", "p_final", "modelo_top", "conclusion", "motivos",
            *[f"w_{c}" for c in CATEGORIAS]]


def _txt(v, n):
    return str(v).strip()[:n] if isinstance(v, str) else ""


def _hash(*parts):
    return hashlib.sha1("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:16]


def _marcador(v):
    try:
        a, b = (int(x) for x in str(v).replace("–", "-").split("-"))
        return (a, b) if 0 <= a <= 15 and 0 <= b <= 15 else None
    except (ValueError, TypeError):
        return None


def validar(d: dict, objetivo: dict):
    """Pick limpio o (None, motivo del descarte)."""
    if not isinstance(d, dict):
        return None, "no es un objeto"
    clave = (d.get("liga"), str(d.get("fecha", ""))[:10], d.get("local"), d.get("visitante"))
    fx = objetivo.get(clave)
    if fx is None:
        return None, "partido fuera de la lista"
    mercado, sel = d.get("mercado"), _txt(d.get("seleccion"), 20)
    marc = None
    if mercado == "marcador":
        marc = _marcador(d.get("marcador"))
        if marc is None:
            return None, "marcador inválido"
        sel = ""
    elif mercado == "goles":
        try:
            kind, ln = sel.split(":")
            if kind not in ("goles_mas", "goles_menos") or float(ln) % 1 != 0.5:
                raise ValueError
        except ValueError:
            return None, "selección de goles inválida"
    elif sel not in SELECCIONES.get(mercado, ()):
        return None, "mercado o selección inválidos"
    motivos = []
    for m in (d.get("motivos") or [])[:6]:
        if not isinstance(m, dict) or m.get("categoria") not in CATEGORIAS:
            continue
        try:
            w = float(m.get("peso"))
        except (TypeError, ValueError):
            continue
        if w > 0:
            motivos.append({"categoria": m["categoria"], "peso": w,
                            "favorece": m.get("favorece") if m.get("favorece") in FAVORECE else "neutral",
                            "resumen": _txt(m.get("resumen"), 200)})
    if not motivos:
        return None, "sin motivos válidos"
    tot = sum(m["peso"] for m in motivos)
    for m in motivos:
        m["peso"] = round(m["peso"] / tot, 4)
    p = d.get("prob_declarada")
    p = float(p) if isinstance(p, (int, float)) and 0 < p < 1 else None
    return {"fuente": _txt(d.get("fuente"), 80), "analista": _txt(d.get("analista"), 80) or _txt(d.get("fuente"), 80),
            "tipo_fuente": d.get("tipo_fuente") if d.get("tipo_fuente") in TIPOS else "medio",
            "url": _txt(d.get("url"), 400), "fecha_publicacion": _txt(d.get("fecha_publicacion"), 10),
            "liga": clave[0], "fecha": clave[1], "hora": fx.get("hora") or "", "local": clave[2], "visitante": clave[3],
            "local_m": MODELO.get(clave[2], clave[2]), "visitante_m": MODELO.get(clave[3], clave[3]),
            "mercado": mercado, "seleccion": sel, "marcador": f"{marc[0]}-{marc[1]}" if marc else "",
            "prob_declarada": p, "confianza": d.get("confianza") if d.get("confianza") in CONF else "media",
            "conclusion": _txt(d.get("conclusion"), 300), "motivos": motivos}, None


def prob_modelo(sel: str, r) -> float:
    """Probabilidad publicada por el modelo para la selección (NaN si el registro no la tiene)."""
    if r is None:
        return np.nan
    l, e, v = r.p_final_l, r.p_final_e, r.p_final_v
    tabla = {"1": l, "X": e, "2": v, "1X": l + e, "X2": e + v, "12": l + v,
             "btts_si": r.btts, "btts_no": 1 - r.btts if pd.notna(r.btts) else np.nan,
             "goles_mas:2.5": r.over_2_5, "goles_menos:2.5": 1 - r.over_2_5 if pd.notna(r.over_2_5) else np.nan}
    return float(tabla.get(sel, np.nan))


def top_modelo(mercado: str, r) -> str:
    """Selección que el modelo veía más probable en ese mercado."""
    if r is None or mercado not in ("resultado", "doble", "btts", "goles"):
        return ""
    opciones = {"resultado": ["1", "X", "2"], "doble": ["1X", "X2", "12"], "btts": ["btts_si", "btts_no"],
                "goles": ["goles_mas:2.5", "goles_menos:2.5"]}[mercado]
    ps = [prob_modelo(o, r) for o in opciones]
    return "" if any(pd.isna(p) for p in ps) else opciones[int(np.argmax(ps))]


def cmd_partidos(a):
    inv = {v: k for k, v in LABEL.items()}
    P = json.loads((DATA_DIR / "dashboard" / "partidos.json").read_text(encoding="utf-8"))
    hoy = pd.Timestamp.now().normalize()
    out = [{"liga": inv.get(p["liga"], p["liga"]), "liga_nombre": p["liga"], "fecha": p["fecha"][:10],
            "hora": p.get("hora"), "local": p["local"], "visitante": p["visitante"]}
           for p in P if (pd.Timestamp(p["fecha"][:10]) - hoy).days <= a.dias]
    out.sort(key=lambda x: (x["fecha"], x["hora"] or "", x["liga"]))
    (DATA_DIR / DIR).mkdir(parents=True, exist_ok=True)
    f = DATA_DIR / DIR / "partidos_objetivo.json"
    f.write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{len(out)} partidos objetivo -> {f}")


def cmd_ingest(a):
    base = DATA_DIR / DIR
    objetivo = {(x["liga"], x["fecha"], x["local"], x["visitante"]): x for x in
                json.loads((base / "partidos_objetivo.json").read_text(encoding="utf-8"))}
    files = [Path(f) for f in a.file] if a.file else sorted(base.glob("recoleccion_*.jsonl"))
    if not files:
        print("No hay recolecciones nuevas.")
        return
    reg_path = DATA_DIR / REGISTRO_MEDIOS
    prev = pd.read_csv(reg_path) if reg_path.exists() else pd.DataFrame(columns=COLUMNAS)
    vistos = set(prev.id)
    log = pd.read_csv(DATA_DIR / REGISTRO)
    log["fp"] = pd.to_datetime(log.fecha_partido)
    nuevos, descartes = [], {}
    for f in files:
        recolectado = datetime.fromtimestamp(f.stat().st_mtime).isoformat(timespec="minutes")
        for linea in f.read_text(encoding="utf-8").splitlines():
            if not linea.strip():
                continue
            try:
                d = json.loads(linea)
            except ValueError:
                descartes["JSON inválido"] = descartes.get("JSON inválido", 0) + 1
                continue
            pk, motivo = validar(d, objetivo)
            if pk is None:
                descartes[motivo] = descartes.get(motivo, 0) + 1
                continue
            inicio = pd.Timestamp(f"{pk['fecha']} {pk['hora'] or '00:00'}")
            if inicio <= pd.Timestamp(recolectado):
                descartes["partido ya empezado"] = descartes.get("partido ya empezado", 0) + 1
                continue
            picks = [pk]
            if pk["mercado"] == "marcador":       # el marcador implica un resultado
                h, v = _marcador(pk["marcador"])
                picks.append({**pk, "mercado": "resultado", "seleccion": "1" if h > v else "X" if h == v else "2",
                              "marcador": "", "derivado": True})
            for p in picks:
                p.setdefault("derivado", False)
                p["id"] = _hash(p["fuente"], p["analista"], p["liga"], p["fecha"], p["local"], p["visitante"],
                                p["mercado"], p["seleccion"], p["marcador"])
                if p["id"] in vistos:
                    continue
                vistos.add(p["id"])
                g = log[(log.liga == p["liga"]) & (log.local == p["local_m"]) & (log.visitante == p["visitante_m"])
                        & ((log.fp - pd.Timestamp(p["fecha"])).dt.days.abs() <= 3)
                        & (pd.to_datetime(log.fecha_prediccion) <= max(pd.Timestamp(recolectado), inicio))]
                r = g.sort_values("fecha_prediccion").iloc[-1] if len(g) else None
                n_op = 3 if p["mercado"] == "resultado" else 2
                p["p_analista"] = (p["prob_declarada"] if p["prob_declarada"] is not None
                                   else np.nan if p["mercado"] == "marcador" else P_CONF[n_op][p["confianza"]])
                p["p_final"] = prob_modelo(p["seleccion"], r)
                p["p_modelo"] = (float({"1": r.p_modelo_l, "X": r.p_modelo_e, "2": r.p_modelo_v}[p["seleccion"]])
                                 if r is not None and p["seleccion"] in ("1", "X", "2") else p["p_final"])
                p["modelo_top"] = top_modelo(p["mercado"], r)
                p["recolectado"] = recolectado
                for c in CATEGORIAS:
                    p[f"w_{c}"] = sum(m["peso"] for m in p["motivos"] if m["categoria"] == c)
                p["motivos"] = json.dumps(p["motivos"], ensure_ascii=False)
                nuevos.append(p)
    if nuevos:
        df = pd.concat([prev, pd.DataFrame(nuevos)[COLUMNAS]], ignore_index=True)
        df.to_csv(reg_path, index=False, encoding="utf-8")
    if not a.file and not a.keep:
        (base / "procesados").mkdir(exist_ok=True)
        for f in files:
            shutil.move(str(f), base / "procesados" / f.name)
    print(f"{len(nuevos)} picks nuevos -> {reg_path} (total {len(prev) + len(nuevos)})")
    for k, v in sorted(descartes.items(), key=lambda kv: -kv[1]):
        print(f"  descartados por {k}: {v}")


def _resultados(R: pd.DataFrame) -> pd.DataFrame:
    """Picks del registro unidos a su resultado real (solo los partidos ya jugados)."""
    out = []
    for code, g in R.groupby("liga"):
        try:
            res = played(load_league(code))
        except SystemExit:
            continue
        cols = [c for c in ("hthg", "htag", *sum(STAT_TOT.values(), ())) if c in res.columns]
        res = res[["date", "home", "away", "hg", "ag", "odds_h", "odds_d", "odds_a", *cols]]
        m = g.merge(res, left_on=["local_m", "visitante_m"], right_on=["home", "away"])
        m = m[(m.date - pd.to_datetime(m.fecha)).dt.days.abs() <= 3]
        out.append(m)
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def _logit(X, y, l2=1.0, it=50):
    """Regresión logística con penalización L2 (IRLS); devuelve coeficientes y errores estándar."""
    w = np.zeros(X.shape[1])
    P = np.eye(X.shape[1]) * l2
    P[0, 0] = 0
    for _ in range(it):
        p = 1 / (1 + np.exp(-X @ w))
        H = X.T @ (X * (p * (1 - p))[:, None]) + P
        step = np.linalg.solve(H, X.T @ (y - p) - P @ w)
        w += step
        if np.abs(step).max() < 1e-8:
            break
    se = np.sqrt(np.diag(np.linalg.inv(H)))
    return w, se


def cmd_evaluar(a):
    reg_path = DATA_DIR / REGISTRO_MEDIOS
    if not reg_path.exists():
        print("Todavía no hay picks de analistas registrados.")
        return
    R = pd.read_csv(reg_path)
    M = _resultados(R)
    out = {"actualizado": datetime.now().isoformat(timespec="minutes"), "picks": int(len(R)),
           "picks_originales": int((~R.derivado.astype(bool)).sum()), "pendientes": int(len(R) - len(M)),
           "resumen": None, "por_fuente": [], "por_tipo": [], "por_mercado": [], "por_liga": [],
           "desacuerdos": None, "consenso_1x2": None, "categorias": [], "regresion": None}
    # peso declarado de cada categoría (todos los picks originales, jugados o no)
    orig = R[~R.derivado.astype(bool)]
    W = orig[[f"w_{c}" for c in CATEGORIAS]]
    for c in CATEGORIAS:
        out["categorias"].append({"categoria": c, "peso_medio": round(float(W[f"w_{c}"].mean()), 4),
                                  "frecuencia": round(float((W[f"w_{c}"] > 0).mean()), 4)})
    if M.empty:
        _escribir(out, a)
        return
    M["ok"] = [float(r.hg == int(r.marcador.split("-")[0]) and r.ag == int(r.marcador.split("-")[1]))
               if r.mercado == "marcador" else settle(r.seleccion, r) for r in M.itertuples()]
    M = M[M.ok.notna()].copy()
    M["ok_modelo_top"] = [settle(t, r) if isinstance(t, str) and t else np.nan for t, (_, r) in zip(M.modelo_top, M.iterrows())]

    def agg(g, **extra):
        gm = g[g.p_final.notna() & g.p_analista.notna()]
        bh = float(((gm.p_analista - gm.ok) ** 2).mean()) if len(gm) else None
        bm = float(((gm.p_final - gm.ok) ** 2).mean()) if len(gm) else None
        return {**extra, "picks": int(len(g)), "acierto": round(float(g.ok.mean()), 4),
                "p_modelo_media": round(float(g.p_final.mean()), 4) if g.p_final.notna().any() else None,
                "brier_analista": round(bh, 4) if bh is not None else None,
                "brier_modelo": round(bm, 4) if bm is not None else None,
                "coincide_con_modelo": round(float((g.seleccion == g.modelo_top).mean()), 4) if g.modelo_top.notna().any() else None}

    ev = M[~M.derivado.astype(bool)]
    # el marcador exacto se mide aparte (por_mercado): mezclado bajaría el acierto sin decir nada
    out["resumen"] = agg(ev[ev.mercado != "marcador"], desde=str(M.date.min().date()), hasta=str(M.date.max().date()),
                         partidos=int(M.groupby(["liga", "local", "visitante"]).ngroups))
    for col, key in (("fuente", "por_fuente"), ("tipo_fuente", "por_tipo"), ("mercado", "por_mercado")):
        out[key] = sorted((agg(g, **{col: v}) for v, g in ev.groupby(col)), key=lambda x: -x["picks"])
    out["por_liga"] = [agg(g, liga=LABEL.get(v, v)) for v, g in ev.groupby("liga")]
    # cuando el analista y el modelo eligen distinto en el mismo mercado, ¿quién acierta?
    d = M[(M.modelo_top.fillna("") != "") & (M.seleccion != M.modelo_top) & M.ok_modelo_top.notna()]
    if len(d):
        out["desacuerdos"] = {"picks": int(len(d)), "acierta_analista": round(float(d.ok.mean()), 4),
                              "acierta_modelo": round(float(d.ok_modelo_top.mean()), 4)}
    # consenso 1X2 de los analistas (votos con suavizado) frente al modelo y al mercado
    r1 = M[M.mercado == "resultado"]
    if len(r1):
        filas, reg = [], pd.read_csv(DATA_DIR / REGISTRO)
        for (lg, lo, vi, dt), g in r1.groupby(["liga", "local", "visitante", "date"]):
            votos = np.array([(g.seleccion == s).sum() for s in ("1", "X", "2")], float)
            cons = (votos + np.array([0.45, 0.27, 0.28])) / (votos.sum() + 1)
            x = g.iloc[0]
            mk = [x.odds_h, x.odds_d, x.odds_a]
            mk = (np.array([1 / o for o in mk]) / sum(1 / o for o in mk)) if all(pd.notna(o) and o > 1 for o in mk) else None
            rr = reg[(reg.liga == lg) & (reg.local == x.local_m) & (reg.visitante == x.visitante_m)].sort_values("fecha_prediccion")
            rr = rr[pd.to_datetime(rr.fecha_prediccion).dt.normalize() <= dt]
            if rr.empty:
                continue
            q = rr.iloc[-1]
            filas.append({"y": 0 if x.hg > x.ag else 1 if x.hg == x.ag else 2, "cons": cons,
                          "final": [q.p_final_l, q.p_final_e, q.p_final_v], "mk": mk, "votos": votos.sum()})
        if filas:
            y = np.array([f["y"] for f in filas])
            res = {"partidos": len(filas), "votos_por_partido": round(float(np.mean([f["votos"] for f in filas])), 2),
                   "rps_consenso": round(rps(np.array([f["cons"] for f in filas]), y), 4),
                   "rps_modelo": round(rps(np.array([f["final"] for f in filas], float), y), 4)}
            con_mk = [i for i, f in enumerate(filas) if f["mk"] is not None]
            if con_mk:
                res["partidos_con_cuotas"] = len(con_mk)
                res["rps_mercado"] = round(rps(np.array([filas[i]["mk"] for i in con_mk]), y[con_mk]), 4)
            out["consenso_1x2"] = res
    # categorías: acierto ponderado por peso frente a lo que esperaba el modelo
    cm = ev[ev.p_final.notna()]
    for item in out["categorias"]:
        w = cm[f"w_{item['categoria']}"]
        if w.sum() >= 3:
            item["acierto_ponderado"] = round(float((w * cm.ok).sum() / w.sum()), 4)
            item["esperado_modelo"] = round(float((w * cm.p_final).sum() / w.sum()), 4)
            item["ventaja_sobre_modelo"] = round(item["acierto_ponderado"] - item["esperado_modelo"], 4)
            item["picks_jugados"] = int((w > 0).sum())
    # ¿cada categoría añade información a la probabilidad del modelo? (con picks suficientes)
    if len(cm) >= a.min_regresion:
        p = cm.p_final.clip(0.02, 0.98)
        usar = [c for c in CATEGORIAS if (cm[f"w_{c}"] > 0).sum() >= 15]
        X = np.column_stack([np.ones(len(cm)), np.log(p / (1 - p)), *[cm[f"w_{c}"] for c in usar]])
        w, se = _logit(X, cm.ok.to_numpy(float))
        out["regresion"] = {"picks": int(len(cm)), "coef_modelo": round(float(w[1]), 3),
                            "categorias": [{"categoria": c, "coef": round(float(w[i + 2]), 3),
                                            "z": round(float(w[i + 2] / se[i + 2]), 2)} for i, c in enumerate(usar)]}
    _escribir(out, a)


def _escribir(out, a):
    f = Path(a.out) if a.out else DATA_DIR / "analistas_eval.json"
    f.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Picks registrados: {out['picks']} ({out['picks_originales']} originales), pendientes de jugarse: {out['pendientes']}")
    if out["resumen"]:
        r = out["resumen"]
        print(f"Liquidados: {r['picks']} · acierto analistas {r['acierto']:.1%}"
              + (f" · Brier analistas {r['brier_analista']:.4f} vs modelo {r['brier_modelo']:.4f}" if r["brier_modelo"] else ""))
    if out["desacuerdos"]:
        d = out["desacuerdos"]
        print(f"Desacuerdos con el modelo: {d['picks']} · acierta analista {d['acierta_analista']:.1%}, modelo {d['acierta_modelo']:.1%}")
    if out["consenso_1x2"]:
        c = out["consenso_1x2"]
        print(f"Consenso 1X2 ({c['partidos']} partidos): RPS consenso {c['rps_consenso']:.4f} · modelo {c['rps_modelo']:.4f}"
              + (f" · mercado {c['rps_mercado']:.4f}" if "rps_mercado" in c else ""))
    print("Peso medio de cada categoría en los argumentos:")
    for c in sorted(out["categorias"], key=lambda x: -x["peso_medio"]):
        extra = (f"  acierto pond. {c['acierto_ponderado']:.1%} vs esperado {c['esperado_modelo']:.1%}"
                 if "acierto_ponderado" in c else "")
        print(f"  {c['categoria']:<24}{c['peso_medio']:>6.1%}  (aparece en {c['frecuencia']:.0%}){extra}")
    print(f"-> {f}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("partidos", help="lista de partidos objetivo para el recolector")
    s.add_argument("--dias", type=int, default=7, help="horizonte en días (def. 7)")
    s = sub.add_parser("ingest", help="valida y registra las recolecciones nuevas")
    s.add_argument("--file", nargs="*", help="archivos concretos (no se mueven a procesados/)")
    s.add_argument("--keep", action="store_true", help="no mover los archivos a procesados/")
    s = sub.add_parser("evaluar", help="liquida y compara con el modelo")
    s.add_argument("--out", help="JSON de salida (def. futbol_data/analistas_eval.json)")
    s.add_argument("--min-regresion", type=int, default=150, help="picks liquidados para la regresión (def. 150)")
    a = ap.parse_args()
    {"partidos": cmd_partidos, "ingest": cmd_ingest, "evaluar": cmd_evaluar}[a.cmd](a)


if __name__ == "__main__":
    main()
