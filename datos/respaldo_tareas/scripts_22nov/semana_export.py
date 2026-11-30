#!/usr/bin/env python3
"""Resultados reales de la semana previa frente a lo que se pronosticó (menú "Semana
anterior" del dashboard; ilustrativo).

Semana = lunes a domingo (fecha local del partido) anterior a la fecha de corrida. Para cada
partido jugado se toma el último pronóstico publicado antes del partido
(registro_pronosticos.csv y registro_jugadores.csv) y se compara con el resultado:
ganador, goles, córners, amarillas, tiros a puerta y anotadores (alineaciones de ESPN).

Escribe futbol_data/dashboard/semana.json. Con --dia compara solo un día (menú "Día
anterior", se renueva a diario) y escribe dia.json. Ejemplo:
    python scripts/semana_export.py                 # semana previa a hoy
    python scripts/semana_export.py --hasta 2026-10-25
    python scripts/semana_export.py --dia           # ayer (fecha local)
    python scripts/semana_export.py --dia 2026-10-25
    python scripts/semana_export.py --dia --picks <carpeta>   # con los picks personales

Picks personales (solo con --dia): la lista que el usuario guardó desde «Mi lista» en el
Cuaderno del analista (documentos pick-*.json de su espacio privado, bajados con
ArtifactData). Cada pick se liquida con el resultado del partido: ✓ / ✗, o «anulado» en
los de jugador si no fue titular. Son datos que escribe una persona: se validan y se
muestran como texto, nunca se ejecutan.
"""
import argparse
import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from registro_util import previas

import alineaciones as al
import jugadores as J
from dashboard_export import COPAS, LABEL, NOMBRES
from espn import LOCAL_TZ
from europa import POOL
from evaluar_registro import settle
from fd_common import DATA_DIR, load_league, played

LADO = {0: "Local", 1: "Empate", 2: "Visitante"}


def cargar_picks(carpeta) -> list[dict]:
    """Picks guardados (pick-*.json, de un list de ArtifactData con out_dir), validados."""
    out = []
    for f in sorted(Path(carpeta).rglob("pick-*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        d = d.get("data", d) if isinstance(d, dict) else {}
        clave, cod = d.get("clave"), d.get("codigo")
        if not (isinstance(clave, str) and clave.count("|") == 2 and isinstance(cod, str) and 0 < len(cod) < 60):
            continue
        try:
            prob = float(d.get("prob"))
        except (TypeError, ValueError):
            prob = None
        out.append({"clave": clave, "codigo": cod, "fecha": str(d.get("fecha", ""))[:10],
                    "mercado": str(d.get("mercado", cod))[:120], "prob": prob})
    return out


def liquidar_pick(codigo: str, x, g):
    """True/False si el pick se cumplió, "anulado" (jugador no titular) o None (sin datos)."""
    if codigo.startswith("j:"):
        partes = codigo.split(":", 2)
        if g is None or len(partes) < 3:
            return None
        j = g[g.pid.astype(str) == partes[1]]
        if j.empty or not bool(j.starter.iloc[0]):
            return "anulado"
        j, kind = j.iloc[0], partes[2]
        if kind == "anota":
            return bool(j.g > 0)
        if kind in ("sot1", "sot2"):
            return bool(j.sot >= int(kind[-1]))
        if kind.startswith("sv_") and ":" in kind:
            lado, ln = kind[3:].split(":")
            return bool(j.sv > float(ln)) if lado == "mas" else bool(j.sv < float(ln))
        return None
    try:
        v = settle(codigo, x)
    except (KeyError, ValueError):
        return None
    return None if pd.isna(v) else bool(v)


def semana(hasta: date | None) -> tuple[date, date]:
    """(lunes, domingo) de la semana completa anterior a hoy, o la que termina en `hasta`."""
    if hasta is None:
        hoy = date.today()
        hasta = hoy - timedelta(days=hoy.weekday() + 1)      # domingo anterior
    return hasta - timedelta(days=6), hasta


def num(x, d=2):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), d)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hasta", help="domingo final de la semana (AAAA-MM-DD); por defecto, el anterior a hoy")
    ap.add_argument("--dia", nargs="?", const="ayer", help="solo un día (AAAA-MM-DD; sin valor, ayer) -> dia.json")
    ap.add_argument("--picks", help="carpeta con los picks personales guardados (pick-*.json; solo con --dia)")
    ap.add_argument("--out", help="JSON de salida (def. futbol_data/dashboard/semana.json o dia.json)")
    a = ap.parse_args()
    if a.dia:
        lunes = domingo = date.today() - timedelta(days=1) if a.dia == "ayer" else date.fromisoformat(a.dia)
    else:
        lunes, domingo = semana(date.fromisoformat(a.hasta) if a.hasta else None)
    out = Path(a.out) if a.out else DATA_DIR / "dashboard" / ("dia.json" if a.dia else "semana.json")
    picks = cargar_picks(a.picks) if a.dia and a.picks and Path(a.picks).exists() else []
    al.MAX_AGE_H = 1          # la lista de partidos del año, recién pedida: incluye los del domingo

    R = pd.read_csv(DATA_DIR / "registro_pronosticos.csv")
    R = R[~R.liga.isin({"BRA", "ARG"})]  # ligas quitadas del dashboard el 31-oct-2026
    R["fecha_partido"] = pd.to_datetime(R.fecha_partido)
    # ±1 día: los registros anteriores al 25-oct-2026 tienen la fecha del Reino Unido o UTC;
    # la fecha que cuenta es la local de la hora de inicio (ESPN), que se fija más abajo
    R = R[(R.fecha_partido.dt.date >= lunes - timedelta(days=1)) & (R.fecha_partido.dt.date <= domingo + timedelta(days=1))]
    R = R[pd.to_datetime(R.fecha_prediccion).dt.normalize() <= R.fecha_partido]
    R = R[R.index.isin(previas(R.assign(fecha_partido=R.fecha_partido.dt.strftime("%Y-%m-%d"))).index)]  # antes del inicio
    R = R.sort_values("fecha_prediccion").groupby(["liga", "local", "visitante", "fecha_partido"]).tail(1)
    R = R.sort_values("fecha_prediccion")
    RJ = pd.DataFrame()
    pj = DATA_DIR / "registro_jugadores.csv"
    if pj.exists():
        RJ = pd.read_csv(pj)
        RJ["fecha_partido"] = pd.to_datetime(RJ.fecha_partido)
        RJ = RJ[pd.to_datetime(RJ.fecha_prediccion).dt.normalize() <= RJ.fecha_partido]
        RJ = RJ.sort_values("fecha_prediccion").groupby(["pid", "fecha_partido"]).tail(1)
        RJ["pid"] = RJ.pid.astype(str)
    ligas = sorted(R.liga.unique())
    L = J.load_all([c for c in ligas], DATA_DIR) if ligas else pd.DataFrame()
    if len(L):
        L = L.assign(pid=L.pid.astype(str))
    rows = []
    estados = {}           # fecha -> estado de jugadores con datos anteriores (reconstrucción)
    modelos = {}           # (liga, fecha) -> modelo ajustado con datos anteriores (reconstrucción)

    def reconstruir(code, res, r, to_es):
        """Pronóstico de estadísticas y anotadores con solo datos anteriores al partido, para
        semanas anteriores a que el registro los guardara (se marca como reconstruido)."""
        from stat_models import MatchModel, xi_for
        from predict import predict_match
        import contexto as C
        key = (code, r.fecha_partido.normalize())
        if key not in modelos:
            hist = res[res.date < r.fecha_partido]
            modelos[key] = MatchModel(xi=xi_for(code)).fit(hist, freq_df=hist[hist.league == code] if code in COPAS else None)
        mm = modelos[key]
        if r.local not in mm.dc.attack or r.visitante not in mm.dc.attack:
            return {}, []
        ctx = {"clasico": bool(C.es_clasico(code, r.local, r.visitante))}
        p = predict_match(mm, r.local, r.visitante, contexto=ctx)
        tot = lambda k: sum(p[k]["exp"]) if k in p else None
        prev = {"cor_e": tot("corners"), "ama_e": tot("amarillas"), "tap_e": tot("tiros_puerta")}
        jug = []
        if len(L):
            d = r.fecha_partido.normalize()
            if d not in estados:
                estados[d] = J.build_state(L, until=d)
            st = estados[d]
            e_sot = p["tiros_puerta"]["exp"] if "tiros_puerta" in p else (p["xg"][0] * 3.2, p["xg"][1] * 3.2)
            for team, eg, es, opp in ((r.local, p["xg"][0], e_sot[0], e_sot[1]), (r.visitante, p["xg"][1], e_sot[1], e_sot[0])):
                for x in J.team_players(st, to_es.get(team, team), eg, es, es * 2.9, opp, liga=code):
                    if x["posicion"] != "Portero":
                        jug.append({"pid": str(x["pid"]), "jugador": x["jugador"], "p_anota": x["p_anota"]})
        return prev, jug

    for code in ligas:
        res = played(load_league(code))
        to_es = J.fd_to_espn(code, DATA_DIR, POOL if code in COPAS else ())
        for r in R[R.liga == code].itertuples():
            m = res[(res.home == r.local) & (res.away == r.visitante) & ((res.date - r.fecha_partido).dt.days.abs() <= 2)]
            if m.empty:
                continue                     # aún sin resultado (o pospuesto)
            x = m.iloc[0]
            y = 0 if x.hg > x.ag else 1 if x.hg == x.ag else 2
            P = np.array([r.p_final_l, r.p_final_e, r.p_final_v])
            fav = int(P.argmax())
            loc, vis = NOMBRES.get(r.local, r.local), NOMBRES.get(r.visitante, r.visitante)
            nombre = lambda k: {0: loc, 1: "Empate", 2: vis}[k]
            # anotadores reales (ESPN) y previstos (registro de jugadores)
            reales, pids_gol, g = [], set(), None
            fecha_local = r.fecha_partido.date()
            if len(L):
                hes, aes = to_es.get(r.local, r.local), to_es.get(r.visitante, r.visitante)
                ev = L[(L.team_es == hes) & ((L.date - x.date).dt.days.abs() <= 2)].eid.unique()
                if len(ev):
                    g = L[L.eid == ev[0]]
                    ko = g["ko"].iloc[0] if "ko" in g else None
                    if isinstance(ko, str) and ko:
                        fecha_local = pd.Timestamp(ko).tz_convert(LOCAL_TZ).date()
                    for p in g[g.g > 0].itertuples():
                        eq = loc if p.team_es == hes else vis
                        reales.append(f"{p.name} ({eq})" + (f" ×{int(p.g)}" if p.g > 1 else ""))
                        pids_gol.add(p.pid)
                    for p in g[g.og > 0].itertuples():
                        reales.append(f"Autogol de {p.name}")
            if not (lunes <= fecha_local <= domingo):
                continue
            prev_txt, aciertos = "", None
            pj_ = pd.DataFrame()
            if len(RJ):
                pj_ = RJ[(RJ.liga == code) & (RJ.local == r.local) & (RJ.visitante == r.visitante)
                         & ((RJ.fecha_partido - r.fecha_partido).dt.days.abs() <= 1) & (RJ.posicion != "Portero")]
            stats = {k: getattr(r, k, None) for k in ("cor_e", "ama_e", "tap_e")}
            reconstruido = False
            if pj_.empty or all(v is None or pd.isna(v) for v in stats.values()):
                prev, jug = reconstruir(code, res, r, to_es)
                if all(v is None or pd.isna(v) for v in stats.values()) and prev:
                    stats, reconstruido = prev, True
                if pj_.empty and jug:
                    pj_, reconstruido = pd.DataFrame(jug), True
            if len(pj_):
                top = pj_.sort_values("p_anota", ascending=False).head(3)
                prev_txt = ", ".join(f"{t.jugador} {round(100 * t.p_anota)}%" + (" ✓" if t.pid in pids_gol else "")
                                     for t in top.itertuples())
                aciertos = int(sum(t.pid in pids_gol for t in top.itertuples()))
            tot = lambda a, b: num(getattr(x, a) + getattr(x, b), 0) if pd.notna(getattr(x, a)) and pd.notna(getattr(x, b)) else None
            mis = [k for k in picks if k["clave"] == f"{code}|{r.local}|{r.visitante}"
                   and abs((pd.Timestamp(k["fecha"] or fecha_local) - pd.Timestamp(fecha_local)).days) <= 1]
            txt_picks, pk_ok, pk_n = [], 0, 0
            for k in mis:
                res_k = liquidar_pick(k["codigo"], x, g)
                marca = " ✓" if res_k is True else " ✗" if res_k is False else " (anulado)" if res_k == "anulado" else " (sin datos)"
                txt_picks.append(k["mercado"] + (f" {round(100 * k['prob'])}%" if k["prob"] is not None else "") + marca)
                if isinstance(res_k, bool):
                    pk_n += 1
                    pk_ok += int(res_k)
            # recomendación publicada del partido (la «Recomendación por partido» del dashboard)
            rec_cod, rec_txt, rec_p, rec_ok = getattr(r, "rec_codigo", None), getattr(r, "rec_mercado", None), getattr(r, "rec_prob", None), None
            if isinstance(rec_cod, str) and rec_cod:
                v = liquidar_pick(rec_cod, x, g)
                rec_ok = int(v) if isinstance(v, bool) else None
            else:
                rec_txt = None
            rid = f"{code}|{r.local}|{r.visitante}|{x.date:%Y-%m-%d}"
            rows[:] = [z for z in rows if z["id"] != rid]   # mismo partido registrado con dos fechas: queda el último pronóstico
            rows.append({
                "id": rid, "liga": LABEL.get(code, code),
                "fecha": f"{fecha_local:%Y-%m-%d}", "partido": f"{loc} – {vis}",
                "marcador": f"{int(x.hg)}-{int(x.ag)}",
                "ganador_previsto": nombre(fav), "prob_ganador_previsto": num(P[fav], 3),
                "ganador_real": nombre(y), "acierto_ganador": int(fav == y),
                "goles_previstos": num(r.xg_l + r.xg_v, 1) if pd.notna(r.xg_l) else None, "goles_reales": int(x.hg + x.ag),
                "corners_previstos": num(stats["cor_e"], 1), "corners_reales": tot("h_corners", "a_corners"),
                "amarillas_previstas": num(stats["ama_e"], 1), "amarillas_reales": tot("h_yellow", "a_yellow"),
                "tiros_puerta_previstos": num(stats["tap_e"], 1), "tiros_puerta_reales": tot("h_sot", "a_sot"),
                "reconstruido": reconstruido,
                "anotadores_previstos": prev_txt, "anotadores_reales": ", ".join(reales) if reales else ("Sin goles" if x.hg + x.ag == 0 else ""),
                "anotadores_acertados": aciertos,
                **({"recomendacion": str(rec_txt) if isinstance(rec_txt, str) else rec_cod,
                    "prob_recomendacion": num(rec_p, 3), "recomendacion_acertada": rec_ok} if rec_txt or (isinstance(rec_cod, str) and rec_cod) else {}),
                **({"picks_personales": " · ".join(txt_picks), "picks_acertados": pk_ok, "picks_liquidados": pk_n}
                   if a.dia and mis else {}),
                "semana": f"{lunes:%Y-%m-%d}" if lunes == domingo else f"{lunes:%Y-%m-%d} a {domingo:%Y-%m-%d}",
            })
    rows.sort(key=lambda z: (z["fecha"], z["liga"], z["partido"]))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    ok = sum(z["acierto_ganador"] for z in rows)
    rec = [z["recomendacion_acertada"] for z in rows if z.get("recomendacion_acertada") is not None]
    print(f"{'Día ' + str(lunes) if lunes == domingo else f'Semana {lunes} a {domingo}'}: {len(rows)} partidos comparados, ganador acertado en {ok}"
          + f", recomendación cumplida en {sum(rec)} de {len(rec)} -> {out}")


if __name__ == "__main__":
    main()
