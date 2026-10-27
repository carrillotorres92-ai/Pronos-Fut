#!/usr/bin/env python3
"""Genera los archivos de datos del dashboard de pronósticos (próxima jornada de cada liga).

Escribe en --out:
    partidos.json    un renglón por partido: 1X2 (modelo y ajustado por noticias), tres
                     escenarios, goles totales y estadísticas esperadas por equipo
    marcadores.json  los seis marcadores exactos más probables de cada partido
    mercados.json    todas las selecciones de cada partido (1X2, doble oportunidad, goles,
                     ambos marcan, 1er tiempo, córners, faltas, amarillas, tiros a puerta) con
                     probabilidad, frecuencia de la liga, cuota justa y la recomendada
    fiabilidad.json  RPS del modelo, la línea base y el mercado por liga (de
                     futbol_data/<LIGA>_backtest.json, que escribe backtest.py --json)

Requiere haber corrido antes: fetch_data.py --league ... --fixtures

Ajustes por noticias (opcional, --ajustes): JSON con una lista de
    {"liga": "SP1", "local": "Barcelona", "visitante": "Real Madrid",
     "delta": [2, 0, -2], "nota": "Madrid sin Vinícius (sancionado)..."}
con los nombres de equipo de football-data y `delta` en puntos porcentuales
(local, empate, visitante). Una entrada con delta [0, 0, 0] solo añade la nota.

Ejemplo:
    python scripts/dashboard_export.py --league MEX SP1 E0 --ajustes ajustes.json --out dash_out
"""
import argparse
import json
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from fd_common import DATA_DIR, league_name, load_league, played
from models import implied_probs
from predict import predict_match
from stat_models import MODEL_VERSION, W_MARKET, MatchModel, xi_for
import contexto as C
import europa
import jugadores as J

LABEL = {"MEX": "Liga MX", "SP1": "LaLiga", "E0": "Premier League", "I1": "Serie A", "D1": "Bundesliga",
         "F1": "Ligue 1", "N1": "Eredivisie", "P1": "Primeira Liga", "UCL": "Champions League", "USA": "MLS",
         "SAU": "Saudi Pro League", "BRA": "Brasileirão", "ARG": "Liga Profesional"}
NOMBRES = {
    "Club America": "América", "Guadalajara Chivas": "Chivas", "UNAM Pumas": "Pumas", "Tigres UANL": "Tigres",
    "Club Leon": "León", "Club Tijuana": "Tijuana", "Queretaro": "Querétaro", "Juarez": "Juárez",
    "Santos Laguna": "Santos", "Mazatlan FC": "Mazatlán", "Ath Madrid": "Atlético de Madrid",
    "Ath Bilbao": "Athletic Club", "Vallecano": "Rayo Vallecano", "Santander": "Racing de Santander",
    "Espanol": "Espanyol", "La Coruna": "Deportivo La Coruña", "Sociedad": "Real Sociedad",
    "Celta": "Celta de Vigo", "Alaves": "Alavés", "Malaga": "Málaga", "Nott'm Forest": "Nottingham Forest",
    "Man City": "Manchester City", "Man United": "Manchester United",
    "Paris SG": "PSG", "Bayern Munich": "Bayern Múnich", "Dortmund": "Borussia Dortmund",
    "Leverkusen": "Bayer Leverkusen", "Ein Frankfurt": "Eintracht Fráncfort", "M'gladbach": "Borussia Mönchengladbach",
    "FC Koln": "Colonia", "Inter": "Inter de Milán", "Milan": "AC Milan", "Sp Lisbon": "Sporting de Lisboa",
    "Sp Braga": "Sporting de Braga", "PSV Eindhoven": "PSV", "Club Brugge": "Brujas", "St Gilloise": "Union Saint-Gilloise",
    "Olympiakos": "Olympiacos", "Ajax": "Ajax", "Feyenoord": "Feyenoord", "AZ Alkmaar": "AZ Alkmaar",
    "Guimaraes": "Vitória de Guimarães", "Famalicao": "Famalicão", "Academico Viseu": "Académico de Viseu",
    "Maritimo": "Marítimo",
}
COPAS = ("UCL",)  # competiciones que se pronostican con el conjunto europeo de europa.py

# Recomendación por partido: entre las selecciones con probabilidad final de REC_MIN a
# REC_MAX, la que más se aparta de lo típico de la liga (probabilidad − frecuencia
# histórica de ese mercado). Córners y amarillas no entran: en el walk-forward de oct-2026
# sus modelos por equipo apenas superaban a la media de la liga, así que su probabilidad es
# casi la frecuencia de la liga y no dice nada propio del partido.
REC_GRUPOS = ("Resultado", "Doble oportunidad", "Goles", "Ambos marcan", "Faltas", "Tiros a puerta")
REC_MIN, REC_MAX = 0.55, 0.85
STAT_MARKETS = (("tiros_puerta", "Tiros a puerta", "tap", "sot", "tiros a puerta"),
                ("corners", "Córners", "cor", "corners", "córners"),
                ("faltas", "Faltas", "fal", "faltas", "faltas"),
                ("amarillas", "Amarillas", "ama", "amarillas", "amarillas"))


# Notas del analista (formulario "Cuaderno del analista"; la tarea programada las baja a
# datos/notas_analista.json). Cada nota dice que un evento es `magnitud` puntos más probable
# de lo que dice el pronóstico publicado. Se publican aparte: nunca cambian la probabilidad
# final ni se mezclan con las cuotas. Tope por partido y mercado: ±HUM_TOPE puntos.
NOTAS = "notas_analista.json"
REGISTRO_JUGADORES = "registro_jugadores.csv"
JUG_LIGAS = ("E0", "SP1", "I1", "D1", "F1", "N1", "P1", "MEX", "USA", "UCL")
REGISTRO_ANALISTA = "registro_analista.csv"
HUM_TOPE = 6


def load_notes(path: Path) -> dict:
    """{clave: [notas]} con clave = LIGA|local|visitante (nombres de football-data)."""
    if not path.exists():
        return {}
    out = {}
    for n in json.loads(path.read_text(encoding="utf-8-sig")):
        if n.get("clave") and n.get("mercado") and n.get("direccion"):
            out.setdefault(n["clave"], []).append(n)
    return out


def stat_line(p, key, lines):
    """Línea central y probabilidad de 'más de' de una estadística (o (None, None))."""
    if key not in p or not lines:
        return None, None
    ln = lines[1]
    return float(ln), float(p[key]["over"][ln])


def apply_notes(notes, aj, p, lines) -> tuple[dict, list]:
    """Probabilidades con criterio humano para el dashboard y una fila de registro por nota.
    `lines` = {"amarillas": (línea, p_más), "faltas": (línea, p_más)}."""
    fields, regs = {"hum_notas": len(notes)}, []
    clip = lambda x: float(min(max(x, 0.02), 0.98))
    d1x2 = np.zeros(3)
    dsum = {"goles": 0.0, "amarillas": 0.0, "faltas": 0.0}
    for n in notes:
        mag = float(min(abs(float(n.get("magnitud", 0))), HUM_TOPE))
        mer, dir_ = n["mercado"], n["direccion"]
        if mer == "resultado":
            k = {"local": 0, "empate": 1, "visitante": 2}.get(dir_)
            if k is None:
                continue
            code, p_mod = {0: "1", 1: "X", 2: "2"}[k], aj[k]
            otros = [j for j in range(3) if j != k]
            d = np.zeros(3)
            d[k] = mag
            for j in otros:
                d[j] = -mag * aj[j] / sum(aj[o] for o in otros)
            d1x2 += d
        else:
            if mer == "goles":
                ln, p_over = 2.5, float(p["over_2.5"])
                pre = "goles"
            elif mer in lines and lines[mer][0] is not None:
                ln, p_over = lines[mer]
                pre = {"amarillas": "ama", "faltas": "fal"}[mer]
            else:
                continue
            mas = dir_ == "mas"
            code = f"{pre}_{'mas' if mas else 'menos'}:{ln}"
            p_mod = p_over if mas else 1 - p_over
            dsum[mer] += mag if mas else -mag
        regs.append({"nota_id": n.get("id"), "editada": n.get("editada") or n.get("creada"),
                     "autor": n.get("autor"), "factor": n.get("factor"), "confianza": n.get("confianza"),
                     "mercado": mer, "direccion": dir_, "magnitud": mag, "codigo": code,
                     "p_modelo": float(p_mod), "p_humano": clip(p_mod + mag / 100)})
    if any(n["mercado"] == "resultado" for n in notes):
        top = np.abs(d1x2).max()
        if top > HUM_TOPE:
            d1x2 *= HUM_TOPE / top
        h = np.clip(np.array(aj) + d1x2 / 100, 0.02, None)
        h /= h.sum()
        fields.update(hum_local=float(h[0]), hum_empate=float(h[1]), hum_visita=float(h[2]))
    for mer, key, base in (("goles", "hum_over_2_5", float(p["over_2.5"])),
                           ("amarillas", "hum_ama_mas", lines.get("amarillas", (None, None))[1]),
                           ("faltas", "hum_fal_mas", lines.get("faltas", (None, None))[1])):
        if base is not None and any(n["mercado"] == mer for n in notes):
            fields[key] = clip(base + max(min(dsum[mer], HUM_TOPE), -HUM_TOPE) / 100)
    fields["hum_texto"] = " · ".join(
        f"{n.get('factor', 'Otro')} ({n.get('confianza', 'media')}): {str(n.get('justificacion', '')).strip()}"
        for n in notes)
    return fields, regs


def market_rows(mm, p, aj, odds, local, visita) -> list[dict]:
    """Todas las selecciones de un partido con su probabilidad final, la frecuencia de la liga
    (`base`) y la cuota del mercado cuando la hay (solo 1X2). `sel` es un código estable que
    evaluar_registro.py sabe liquidar con el resultado."""
    tr = mm._train
    res = np.sign(tr.hg - tr.ag)
    b1x2 = [float((res == 1).mean()), float((res == 0).mean()), float((res == -1).mean())]
    ok = lambda o: float(o) if o is not None and pd.notna(o) and float(o) > 1 else None
    rows = [
        ("1", "Resultado", "Gana " + local, aj[0], b1x2[0], ok(odds[0])),
        ("X", "Resultado", "Empate", aj[1], b1x2[1], ok(odds[1])),
        ("2", "Resultado", "Gana " + visita, aj[2], b1x2[2], ok(odds[2])),
        ("1X", "Doble oportunidad", local + " o empate", aj[0] + aj[1], b1x2[0] + b1x2[1], None),
        ("X2", "Doble oportunidad", visita + " o empate", aj[2] + aj[1], b1x2[2] + b1x2[1], None),
        ("12", "Doble oportunidad", local + " o " + visita, aj[0] + aj[2], b1x2[0] + b1x2[2], None),
    ]
    for ln in (1.5, 2.5, 3.5):
        po, fo = p[f"over_{ln}"], mm.freq("goles", ln)
        rows += [(f"goles_mas:{ln}", "Goles", f"Más de {ln} goles", po, fo, None),
                 (f"goles_menos:{ln}", "Goles", f"Menos de {ln} goles", 1 - po, 1 - fo, None)]
    fb = mm.freq("btts")
    rows += [("btts_si", "Ambos marcan", "Ambos marcan: sí", p["btts"], fb, None),
             ("btts_no", "Ambos marcan", "Ambos marcan: no", 1 - p["btts"], 1 - fb, None)]
    m = p.get("mitades")
    if m:
        for ln in (0.5, 1.5):
            po, fo = m[f"1t_over_{ln}"], mm.freq("1t", ln)
            rows += [(f"1t_mas:{ln}", "1er tiempo", f"Más de {ln} goles en el 1er tiempo", po, fo, None),
                     (f"1t_menos:{ln}", "1er tiempo", f"Menos de {ln} goles en el 1er tiempo", 1 - po, 1 - fo, None)]
    for key, grupo, pre, kind, unidad in STAT_MARKETS:
        if key not in p:
            continue
        for ln, po in p[key]["over"].items():
            fo = mm.freq(kind, ln)
            rows += [(f"{pre}_mas:{ln}", grupo, f"Más de {ln} {unidad}", po, fo, None),
                     (f"{pre}_menos:{ln}", grupo, f"Menos de {ln} {unidad}", 1 - po, 1 - fo, None)]
    out = [{"codigo": c, "grupo": g, "mercado": t, "prob": float(pr), "base": float(b), "cuota": cu}
           for c, g, t, pr, b, cu in rows]
    cands = [r for r in out if r["grupo"] in REC_GRUPOS and REC_MIN <= r["prob"] <= REC_MAX]
    best = max(cands, key=lambda r: (r["prob"] - r["base"], r["prob"]), default=None)
    for r in out:
        r["recomendada"] = r is best
    return out


def next_round(fx: pd.DataFrame, today: date, max_days: int) -> pd.DataFrame:
    """El próximo partido pendiente de cada equipo: entra un partido si es el siguiente para
    los dos (con jornadas entre semana, cortar al primer equipo repetido dejaba fuera casi
    toda la jornada siguiente)."""
    fx = fx.copy()
    fx["date"] = pd.to_datetime(fx["date"])
    fx = fx[(fx.date.dt.date >= today) & (fx.date.dt.date <= today + pd.Timedelta(days=max_days))]
    fx = fx.sort_values(["date", "hora"] if "hora" in fx else "date", na_position="last")
    seen, keep = set(), []
    for i, r in fx.iterrows():
        if r.home not in seen and r.away not in seen:
            keep.append(i)
        seen |= {r.home, r.away}
    return fx.loc[keep]


def round_number(df: pd.DataFrame, code: str, today: date) -> int:
    """Jornada estimada: mediana de partidos jugados por equipo en el torneo actual + 1.
    Liga MX tiene dos torneos por temporada (Apertura desde julio, Clausura desde enero)."""
    if code == "MEX":
        start = pd.Timestamp(today.year, 7 if today.month >= 7 else 1, 1)
        cur = df[df.date >= start]
    elif code in COPAS:
        cur = df[(df.league == code) & (df.season == df.season.iloc[-1])]
    else:
        cur = df[df.season == df.season.iloc[-1]]
    counts = pd.concat([cur.home, cur.away]).value_counts()
    return int(np.median(counts)) + 1 if len(counts) else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--league", nargs="+", required=True)
    ap.add_argument("--ajustes", help="JSON con ajustes por noticias")
    ap.add_argument("--out", required=True)
    ap.add_argument("--days", type=int, default=14, help="Horizonte máximo en días (def. 14)")
    ap.add_argument("--no-registro", action="store_true",
                    help="No añadir los pronósticos a registro_pronosticos.csv (pruebas)")
    ap.add_argument("--notas", help=f"JSON con las notas del analista (def. futbol_data/{NOTAS})")
    ap.add_argument("--no-jugadores", action="store_true", help="Sin pronósticos por jugador (más rápido)")
    a = ap.parse_args()

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    today = date.today()
    ajustes = {}
    if a.ajustes and Path(a.ajustes).exists():
        for e in json.loads(Path(a.ajustes).read_text(encoding="utf-8")):
            ajustes[(e["liga"].upper(), e["local"], e["visitante"])] = (e.get("delta", [0, 0, 0]), e.get("nota", ""))

    partidos, marcadores, fiab, registro, mercados = [], [], [], [], []
    form, registro_hum = [], []
    notas = load_notes(Path(a.notas) if a.notas else DATA_DIR / NOTAS)
    # jugadores: un estado con las alineaciones de todas las competiciones (ESPN)
    jugadores, registro_jug, st_j = [], [], None
    if not a.no_jugadores:
        try:
            Lj = J.load_all(JUG_LIGAS, DATA_DIR)
            st_j = J.build_state(Lj) if len(Lj) else None
        except Exception as e:
            print(f"(sin pronósticos por jugador: {e})")
    now = datetime.now().isoformat(timespec="minutes")
    for code in (lg.upper() for lg in a.league):
        nombre = LABEL.get(code, league_name(code))
        df = played(load_league(code))
        fx_path = DATA_DIR / f"{code}_fixtures.csv"
        if not fx_path.exists():
            print(f"{code}: sin próximos partidos (corre fetch_data.py --fixtures)")
            continue
        fx = next_round(pd.read_csv(fx_path), today, a.days)
        if fx.empty:
            print(f"{code}: sin partidos en los próximos {a.days} días")
            continue
        cup = code in COPAS
        mm = MatchModel(xi=xi_for(code)).fit(df, freq_df=df[df.league == code] if cup else None)
        to_es = J.fd_to_espn(code, DATA_DIR, europa.POOL if cup else ())
        tr_ = mm._train.dropna(subset=["h_shots", "a_shots", "h_sot", "a_sot"])
        r_sh = float((tr_.h_shots + tr_.a_shots).sum() / (tr_.h_sot + tr_.a_sot).sum()) if len(tr_) else 2.9
        tr_ = mm._train.dropna(subset=["h_sot", "a_sot"])
        r_sot = float((tr_.h_sot + tr_.a_sot).sum() / (tr_.hg + tr_.ag).sum()) if len(tr_) else 3.2
        teams = set(mm.dc.teams)
        jornada = f"Jornada {round_number(df, code, today)}"
        if cup:  # sin liga doméstica en los datos = solo partidos europeos
            dom = df[df.league != code]
            dom_teams = set(dom.home) | set(dom.away)
            pocos = lambda t: t not in dom_teams or int(((df.home == t) | (df.away == t)).sum()) < 10
        else:
            pocos = lambda t: int(((df.home == t) | (df.away == t)).sum()) < 10
        n = 0
        for r in fx.itertuples():
            if r.home not in teams or r.away not in teams:
                print(f"  (omitido {r.home} vs {r.away}: equipo sin historial)")
                continue
            n += 1
            arbitro = getattr(r, "referee", None)
            arbitro = arbitro if isinstance(arbitro, str) and arbitro.strip() else None
            clasico = bool(C.es_clasico(code, r.home, r.away))
            nec_h, nec_a = (1, 1) if cup else C.necesidad_proxima(df, code, r.home, r.away)
            ctx = {"clasico": clasico, "nada": nec_h == 0 or nec_a == 0}
            p = predict_match(mm, r.home, r.away, referee=arbitro, contexto=ctx)
            ref_info = p.get("faltas", {}).get("arbitro")
            pid = f"{code}-{n:02d}"
            delta, nota = ajustes.get((code, r.home, r.away), ([0, 0, 0], ""))
            odds = tuple(getattr(r, c, np.nan) for c in ("odds_h", "odds_d", "odds_a"))
            mkt = implied_probs(*odds) if all(pd.notna(o) for o in odds) else None
            if mkt:  # con cuotas: 80% mercado; las noticias ya están en las cuotas
                aj = [W_MARKET * mkt[k] + (1 - W_MARKET) * p["final"][k] for k in range(3)]
                fuente, delta = "mercado", [0, 0, 0]
            else:
                aj = [max(p["final"][k] + delta[k] / 100, 0.01) for k in range(3)]
                fuente = "modelo+noticias" if any(delta) else "modelo"
            aj = [v / sum(aj) for v in aj]
            m, gt = p.get("mitades"), p["goles_totales"]["rangos"]
            nuevo = [t for t in (r.home, r.away) if pocos(t)]
            g = lambda k, i: p[k]["exp"][i] if k in p else None
            row = {
                "id": pid, "liga": nombre, "jornada": jornada, "fecha": r.date.strftime("%Y-%m-%d"),
                "hora": hora if isinstance(hora := getattr(r, "hora", None), str) else "",
                "local": NOMBRES.get(r.home, r.home), "visitante": NOMBRES.get(r.away, r.away),
                "p_local": p["final"][0], "p_empate": p["final"][1], "p_visita": p["final"][2],
                "p_local_aj": aj[0], "p_empate_aj": aj[1], "p_visita_aj": aj[2],
                "ajustado": any(delta), "nota": nota, "fuente": fuente,
                "p_mercado_local": mkt[0] if mkt else None, "p_mercado_empate": mkt[1] if mkt else None,
                "p_mercado_visita": mkt[2] if mkt else None,
                "cuota_local": float(odds[0]) if mkt else None, "cuota_empate": float(odds[1]) if mkt else None,
                "cuota_visita": float(odds[2]) if mkt else None,
                "ascendido": ", ".join(NOMBRES.get(t, t) for t in nuevo),
                "goles_local": p["xg"][0], "goles_visita": p["xg"][1], "goles_total": p["xg"][0] + p["xg"][1],
                "g1t_local": m["xg_1t"][0] if m else None, "g1t_visita": m["xg_1t"][1] if m else None,
                "g2t_local": m["xg_2t"][0] if m else None, "g2t_visita": m["xg_2t"][1] if m else None,
                "tap_local": g("tiros_puerta", 0), "tap_visita": g("tiros_puerta", 1),
                "cor_local": g("corners", 0), "cor_visita": g("corners", 1),
                "fal_local": g("faltas", 0), "fal_visita": g("faltas", 1),
                "ama_local": g("amarillas", 0), "ama_visita": g("amarillas", 1),
                "tot_0_1": gt["0–1"], "tot_2_3": gt["2–3"], "tot_4_mas": gt["4+"],
                "over_1_5": p["over_1.5"], "over_2_5": p["over_2.5"], "over_3_5": p["over_3.5"],
                "ambos_marcan": p["btts"],
                "ht_local": m["ht_1x2"][0] if m else None, "ht_empate": m["ht_1x2"][1] if m else None,
                "ht_visita": m["ht_1x2"][2] if m else None,
                "elo_local": p["elo_rating"][0], "elo_visita": p["elo_rating"][1],
                "arbitro": arbitro or "",
                "arbitro_faltas": ref_info["factor"] if ref_info else None,
                "arbitro_partidos": ref_info["partidos"] if ref_info else None,
                "clave": f"{code}|{r.home}|{r.away}",
                "clasico": clasico, "nec_local": nec_h, "nec_visita": nec_a,
                "ctx_amarillas": p.get("amarillas", {}).get("contexto"), "ctx_faltas": p.get("faltas", {}).get("contexto"),
            }
            lines = {"amarillas": stat_line(p, "amarillas", getattr(mm, "yellow_lines", None)),
                     "faltas": stat_line(p, "faltas", getattr(mm, "foul_lines", None))}
            row.update(ama_linea=lines["amarillas"][0], ama_mas=lines["amarillas"][1],
                       fal_linea=lines["faltas"][0], fal_mas=lines["faltas"][1])
            mis_notas = notas.get(row["clave"], [])
            if mis_notas:
                hum, regs = apply_notes(mis_notas, aj, p, lines)
                row.update(hum)
                for rg in regs:
                    registro_hum.append({"fecha_registro": now, "liga": code, "fecha_partido": row["fecha"],
                                         "local": r.home, "visitante": r.away, "fuente": fuente, **rg})
            else:
                row["hum_notas"] = 0
            form.append({k: row[k] for k in ("clave", "id", "liga", "fecha", "hora", "local", "visitante", "fuente",
                                             "p_local_aj", "p_empate_aj", "p_visita_aj", "over_2_5",
                                             "ama_linea", "ama_mas", "fal_linea", "fal_mas")})
            # escenarios con la probabilidad final de cada resultado, de menos a más probable
            idx = {"Gana local": 0, "Empate": 1, "Gana visitante": 2}
            esc = sorted(p["escenarios"], key=lambda e: aj[idx[e["escenario"]]])
            for k, e in enumerate(esc, 1):
                row[f"esc{k}_resultado"] = e["escenario"]
                row[f"esc{k}_marcador"] = e["marcador"]
                row[f"esc{k}_prob"] = aj[idx[e["escenario"]]]
                row[f"esc{k}_prob_marcador"] = e["prob_marcador"]
            partidos.append({k: (round(v, 4) if isinstance(v, float) else v) for k, v in row.items()})
            sels = market_rows(mm, p, aj, odds if mkt else (None,) * 3, row["local"], row["visitante"])
            for s in sels:
                mercados.append({"sel": f"{pid}|{s['codigo']}", "id": pid, "liga": nombre, "fecha": row["fecha"],
                                 "hora": row["hora"],
                                 "partido": f"{row['local']} – {row['visitante']}", "grupo": s["grupo"],
                                 "mercado": s["mercado"], "prob": round(s["prob"], 4), "base": round(s["base"], 4),
                                 "cuota_justa": round(1 / s["prob"], 2) if s["prob"] > 0 else None,
                                 "cuota": s["cuota"], "recomendada": s["recomendada"]})
            if st_j is not None:
                e_sot = p["tiros_puerta"]["exp"] if "tiros_puerta" in p else (p["xg"][0] * r_sot, p["xg"][1] * r_sot)
                for lado, team, pretty, eg, es, opp in ((0, r.home, row["local"], p["xg"][0], e_sot[0], e_sot[1]),
                                                        (1, r.away, row["visitante"], p["xg"][1], e_sot[1], e_sot[0])):
                    for x in J.team_players(st_j, to_es.get(team, team), eg, es, es * r_sh, opp):
                        jr = {"jid": f"{pid}|{x['pid']}", "id": pid, "liga": nombre, "fecha": row["fecha"], "hora": row["hora"],
                              "partido": f"{row['local']} – {row['visitante']}", "equipo": pretty,
                              "lado": "Local" if lado == 0 else "Visitante", "jugador": x["jugador"],
                              "posicion": x["posicion"], "duda": bool(x["duda"]), "p_titular": x["p_titular"],
                              **{k: x.get(k) for k in ("tiros", "tiros_puerta", "p_tiro_puerta", "p_2_tiros_puerta",
                                                       "p_anota", "atajadas", "p_atajadas_mas_2_5", "p_atajadas_mas_3_5")}}
                        jugadores.append({k: (round(v, 4) if isinstance(v, float) else v) for k, v in jr.items()})
                        registro_jug.append({"fecha_prediccion": now, "liga": code, "fecha_partido": row["fecha"],
                                             "local": r.home, "visitante": r.away, "equipo": team,
                                             "equipo_es": to_es.get(team, team), "pid": x["pid"], "jugador": x["jugador"],
                                             "posicion": x["posicion"], "duda": x["duda"], "p_titular": x["p_titular"],
                                             **{k: x.get(k) for k in ("tiros", "tiros_puerta", "p_tiro_puerta", "p_anota",
                                                                      "atajadas", "p_atajadas_mas_2_5")}})
                        # selecciones por jugador para "Arma tu lista" (si es titular)
                        nm = x["jugador"]
                        opts = ([("anota", f"{nm} anota (si es titular)", x["p_anota"]),
                                 ("sot1", f"{nm}: 1 o más tiros a puerta (si es titular)", x["p_tiro_puerta"]),
                                 ("sot2", f"{nm}: 2 o más tiros a puerta (si es titular)", x["p_2_tiros_puerta"])]
                                if x["posicion"] != "Portero" else
                                [("sv_mas:2.5", f"{nm}: más de 2.5 atajadas (si es titular)", x["p_atajadas_mas_2_5"]),
                                 ("sv_menos:2.5", f"{nm}: menos de 2.5 atajadas (si es titular)", 1 - x["p_atajadas_mas_2_5"]),
                                 ("sv_mas:3.5", f"{nm}: más de 3.5 atajadas (si es titular)", x["p_atajadas_mas_3_5"])])
                        for cod, txt, pr in opts:
                            mercados.append({"sel": f"{pid}|j:{x['pid']}:{cod}", "id": pid, "liga": nombre,
                                             "fecha": row["fecha"], "hora": row["hora"],
                                             "partido": f"{row['local']} – {row['visitante']}", "grupo": "Jugadores",
                                             "mercado": txt, "prob": round(float(pr), 4), "base": None,
                                             "cuota_justa": round(1 / pr, 2) if pr > 0 else None, "cuota": None,
                                             "recomendada": False})
            rec = next((s for s in sels if s["recomendada"]), None)
            tot = lambda k: sum(p[k]["exp"]) if k in p else None
            registro.append({
                "fecha_prediccion": now, "version_modelo": MODEL_VERSION, "liga": code,
                "fecha_partido": row["fecha"], "local": r.home, "visitante": r.away,
                "p_modelo_l": p["final"][0], "p_modelo_e": p["final"][1], "p_modelo_v": p["final"][2],
                "p_final_l": aj[0], "p_final_e": aj[1], "p_final_v": aj[2], "fuente": fuente,
                "xg_l": p["xg"][0], "xg_v": p["xg"][1], "over_2_5": p["over_2.5"], "btts": p["btts"],
                "cuota_l": odds[0], "cuota_e": odds[1], "cuota_v": odds[2],
                "rec_codigo": rec["codigo"] if rec else None, "rec_mercado": rec["mercado"] if rec else None,
                "rec_prob": rec["prob"] if rec else None, "rec_base": rec["base"] if rec else None,
                "tap_e": tot("tiros_puerta"), "cor_e": tot("corners"), "fal_e": tot("faltas"),
                "ama_e": tot("amarillas"), "g1t_e": sum(m["xg_1t"]) if m else None,
                "arbitro": arbitro, "arbitro_faltas": ref_info["factor"] if ref_info else None,
                "clasico": clasico, "nec_local": nec_h, "nec_visita": nec_a,
            })
            for rank, (sc, pr) in enumerate(p["marcadores"], 1):
                marcadores.append({"partido": pid, "orden": rank, "marcador": sc, "prob": round(pr, 4)})
        print(f"{code}: {n} partidos ({jornada})")
        bt = DATA_DIR / f"{code}_backtest.json"
        if bt.exists():
            b = json.loads(bt.read_text(encoding="utf-8"))
            fiab.append({"liga": nombre, "rps_base": b["rps_base"], "rps_modelo": b["rps_modelo"],
                         "rps_mercado": b.get("rps_mercado"), "partidos": b["partidos"], "fecha": b.get("fecha")})

    if registro_jug and not a.no_registro:
        rp = DATA_DIR / REGISTRO_JUGADORES
        new = pd.DataFrame(registro_jug)
        if rp.exists():
            new = pd.concat([pd.read_csv(rp), new], ignore_index=True)
        new.to_csv(rp, index=False)
    for name, data in (("partidos.json", partidos), ("marcadores.json", marcadores), ("fiabilidad.json", fiab),
                       ("mercados.json", mercados), ("jugadores.json", jugadores)):
        compact = name == "mercados.json"  # ~40 filas por partido
        (out / name).write_text(json.dumps(data, ensure_ascii=False, indent=None if compact else 1,
                                           separators=(",", ":") if compact else None), encoding="utf-8")
    # lista de partidos para el Cuaderno del analista (la sube la tarea programada)
    (out / "partidos_form.json").write_text(json.dumps(
        {"actualizado": now, "partidos": [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in f.items()}
                                          for f in form]}, ensure_ascii=False), encoding="utf-8")
    if registro_hum and not a.no_registro:
        # una fila por versión de cada nota: la primera vez que se vio esa versión (antes del partido)
        rp = DATA_DIR / REGISTRO_ANALISTA
        new = pd.DataFrame(registro_hum)
        if rp.exists():
            old = pd.read_csv(rp)
            seen = set(zip(old.nota_id.astype(str), old.editada.astype(str)))
            new = new[[(str(i), str(e)) not in seen for i, e in zip(new.nota_id, new.editada)]]
            new = pd.concat([old, new], ignore_index=True)
        new.to_csv(rp, index=False)
        print(f"{len(registro_hum)} notas del analista aplicadas -> {rp}")
    if registro and not a.no_registro:
        reg_path = DATA_DIR / "registro_pronosticos.csv"
        new = pd.DataFrame(registro)
        if reg_path.exists():  # reescribir entero: las columnas nuevas no rompen las filas viejas
            new = pd.concat([pd.read_csv(reg_path), new], ignore_index=True)
        new.to_csv(reg_path, index=False)
        print(f"{len(registro)} pronósticos añadidos a {reg_path}")
    print(f"Listo: {len(partidos)} partidos -> {out.resolve()}")


if __name__ == "__main__":
    main()
