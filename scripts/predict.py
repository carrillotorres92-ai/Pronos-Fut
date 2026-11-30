#!/usr/bin/env python3
"""Predice partidos con un ensamble Dixon-Coles (+ tiros a puerta) + Elo entrenado con los
datos de la liga. Si la liga tiene estadísticas, añade córners, tiros a puerta y mercados
por mitad (descanso, 1er/2º tiempo, descanso/final).

Ejemplos:
    python scripts/predict.py --league E0 --home Arsenal --away Chelsea
    python scripts/predict.py --league MEX --home America --away Guadalajara --odds 1.95 3.4 4.0
    python scripts/predict.py --league SP1 --fixtures            # próximos partidos descargados
    python scripts/predict.py --league I1 --ratings              # ranking de fuerza actual
    python scripts/predict.py --league MEX --fixtures --resumen  # solo tabla resumen
Siempre imprime primero una tabla resumen con goles, goles por mitad, tiros a puerta y
córners esperados de cada equipo.
"""
import argparse
import json
import sys

import pandas as pd

from fd_common import DATA_DIR, league_name, load_league, match_team, played
from models import implied_probs
from stat_models import ALPHA, W_TOTALS, MatchModel, xi_for


def predict_match(mm, home, away, odds=None, referee=None, contexto=None, ou_mercado=None):
    """ou_mercado: probabilidad sin margen de más 2.5 según las cuotas (si la hay); ajusta los mercados de goles."""
    r = mm.predict(home, away, referee, contexto, ou_mercado=ou_mercado)
    mk = r["goles"]
    out = {"local": home, "visitante": away, "dixon_coles": r["dixon_coles"], "goles_modelo": r["p_goles"],
           "elo": r["elo"], "final": r["final"], "xg": r["xg"], "usa_tiros": r["usa_tiros"],
           "over_1.5": mk["over_1.5"], "over_2.5": mk["over_2.5"], "over_3.5": mk["over_3.5"],
           "btts": mk["btts"], "marcadores": mk["top_scores"],
           "elo_rating": (mm.elo.rating(home), mm.elo.rating(away))}
    for k in ("tiros_puerta", "corners", "faltas", "amarillas", "mitades", "escenarios", "goles_mercado"):
        if k in r:
            out[k] = r[k]
    # goles totales: esperado y rangos (coherentes con las líneas de más/menos ya mezcladas)
    bins = {"0–1": 1 - mk["over_1.5"], "2–3": mk["over_1.5"] - mk["over_3.5"], "4+": mk["over_3.5"]}
    out["goles_totales"] = {"esperado": r["xg"][0] + r["xg"][1], "rangos": bins,
                            "mas_probable": max(bins, key=bins.get)}
    if odds:
        imp = implied_probs(*odds)
        if imp:
            out["cuotas"] = odds
            out["mercado"] = imp
            out["ventaja"] = tuple(pi * o - 1 for pi, o in zip(r["final"], odds))
    return out


def fair_odds(p):
    return f"{1 / p:.2f}" if p > 0 else "-"


def _count_block(title, unit, d, h, a) -> list[str]:
    eh, ea = d["exp"]
    L = [f"{title}: {h} {eh:.1f} – {ea:.1f} {a} (total {eh + ea:.1f})",
         "  " + " · ".join(f"más de {ln}: {p:.1%}" for ln, p in d["over"].items()),
         f"  Más {unit}: {h} {d['mas_local']:.1%} · igual {d['igual']:.1%} · {a} {d['mas_visit']:.1%}"]
    return L


def render(r) -> str:
    h, a = r["local"], r["visitante"]
    ph, pdr, pa = r["final"]
    goal_col = "DC+tiros" if r["usa_tiros"] else "Dixon-Coles"
    L = [f"### {h} vs {a}",
         f"Goles esperados: {h} {r['xg'][0]:.2f} – {r['xg'][1]:.2f} {a}   "
         f"(Elo {r['elo_rating'][0]:.0f} vs {r['elo_rating'][1]:.0f})", "",
         f"| Resultado | {goal_col} | Elo | **Final** | Cuota justa |",
         "|---|---|---|---|---|"]
    names = [f"Gana {h}", "Empate", f"Gana {a}"]
    for i, n in enumerate(names):
        L.append(f"| {n} | {r['goles_modelo'][i]:.1%} | {r['elo'][i]:.1%} | **{r['final'][i]:.1%}** "
                 f"| {fair_odds(r['final'][i])} |")
    L += ["", f"Doble oportunidad: 1X {ph + pdr:.1%} · X2 {pdr + pa:.1%} · 12 {ph + pa:.1%}",
          f"Más de 1.5: {r['over_1.5']:.1%} · Más de 2.5: {r['over_2.5']:.1%} · "
          f"Más de 3.5: {r['over_3.5']:.1%} · Ambos marcan: {r['btts']:.1%}",
          "Marcadores más probables: " + ", ".join(f"{s} ({p:.1%})" for s, p in r["marcadores"])]
    if "tiros_puerta" in r:
        L += [""] + _count_block("Tiros a puerta esperados", "tiros a puerta", r["tiros_puerta"], h, a)
    if "corners" in r:
        L += [""] + _count_block("Córners esperados", "córners", r["corners"], h, a)
    if "faltas" in r:
        L += [""] + _count_block("Faltas esperadas", "faltas", r["faltas"], h, a)
        ar = r["faltas"].get("arbitro")
        if ar:
            L.append(f"  Árbitro: {ar['nombre']} ({ar['partidos']} partidos en los datos): "
                     f"faltas ×{ar['factor']:.2f} frente a su promedio esperado")
    if "amarillas" in r:
        L += [""] + _count_block("Tarjetas amarillas esperadas", "amarillas", r["amarillas"], h, a)
    if "escenarios" in r:
        L += ["", "Escenarios (de menos a más probable): " + " → ".join(
            f"{s['escenario']} {s['marcador']} ({s['prob']:.1%}; ese marcador exacto {s['prob_marcador']:.1%})"
            for s in r["escenarios"])]
    gt = r["goles_totales"]
    L.append(f"Goles totales: {gt['esperado']:.2f} esperados · " +
             " · ".join(f"{k} goles {v:.1%}" for k, v in gt["rangos"].items()))
    if "mitades" in r:
        m = r["mitades"]
        x1, x2 = m["xg_1t"], m["xg_2t"]
        top = list(m["ht_ft"].items())[:4]
        L += ["", f"Por mitades — goles esperados 1T {x1[0]:.2f}–{x1[1]:.2f} · 2T {x2[0]:.2f}–{x2[1]:.2f}",
              f"  Al descanso: {h} {m['ht_1x2'][0]:.1%} · empate {m['ht_1x2'][1]:.1%} · {a} {m['ht_1x2'][2]:.1%}",
              f"  1er tiempo más de 0.5: {m['1t_over_0.5']:.1%} · más de 1.5: {m['1t_over_1.5']:.1%} · "
              f"2º tiempo más de 0.5: {m['2t_over_0.5']:.1%} · más de 1.5: {m['2t_over_1.5']:.1%}",
              f"  Mitad con más goles: 1ª {m['mitad_mas_goles'][0]:.1%} · igual {m['mitad_mas_goles'][1]:.1%} · "
              f"2ª {m['mitad_mas_goles'][2]:.1%}",
              "  Descanso/final más probables: " + ", ".join(f"{k} ({p:.1%})" for k, p in top)]
    if "ventaja" in r:
        L += ["", "| | Cuota | Prob. mercado | Prob. modelo | Ventaja |", "|---|---|---|---|---|"]
        for i, n in enumerate(names):
            e = r["ventaja"][i]
            flag = " ⚠ posible valor" if e > 0.05 else ""
            L.append(f"| {n} | {r['cuotas'][i]:.2f} | {r['mercado'][i]:.1%} | {r['final'][i]:.1%} "
                     f"| {e:+.1%}{flag} |")
        L.append("_Ventajas aparentes suelen reflejar información que el modelo no ve "
                 "(lesiones, rotaciones, motivación). El mercado de cierre es muy eficiente._")
    return "\n".join(L)


def summary_table(results) -> str:
    """Dos tablas con una fila por partido.
    Resultado: 1X2, tres escenarios de marcador (de menos a más probable) y goles totales.
    Estadísticas: cantidades esperadas por equipo (local–visitante): goles por mitad, tiros a
    puerta, córners, faltas y tarjetas amarillas."""
    has = lambda k: any(k in r for r in results)
    pair = lambda x: f"{x[0]:.1f}–{x[1]:.1f} ({x[0] + x[1]:.1f})"
    row_of = lambda cells: "| " + " | ".join(cells) + " |"

    head = ["Partido", "1 / X / 2", "Escenarios (de menos a más probable)", "Goles totales"]
    L = ["### Resultado", "", row_of(head), "|" + "---|" * len(head)]
    for r in results:
        f, gt = r["final"], r["goles_totales"]
        esc = " → ".join(f"{s['escenario'].replace('Gana local', 'Local').replace('Gana visitante', 'Visita')} "
                         f"{s['marcador']} ({s['prob']:.0%})" for s in r["escenarios"])
        rng = gt["rangos"]
        L.append(row_of([f"{r['local']} vs {r['visitante']}", f"{f[0]:.0%} / {f[1]:.0%} / {f[2]:.0%}", esc,
                         f"{gt['esperado']:.1f} esperados · 0–1: {rng['0–1']:.0%}, 2–3: {rng['2–3']:.0%}, "
                         f"4+: {rng['4+']:.0%}"]))
    L.append("_Escenario = resultado (local/empate/visita) con su probabilidad y el marcador más "
             "probable dentro de él._")

    cols = [("mitades", "Goles 1T", lambda r: pair(r["mitades"]["xg_1t"])),
            ("mitades", "Goles 2T", lambda r: pair(r["mitades"]["xg_2t"])),
            ("tiros_puerta", "Tiros a puerta", lambda r: pair(r["tiros_puerta"]["exp"])),
            ("corners", "Córners", lambda r: pair(r["corners"]["exp"])),
            ("faltas", "Faltas", lambda r: pair(r["faltas"]["exp"])),
            ("amarillas", "Amarillas", lambda r: pair(r["amarillas"]["exp"]))]
    cols = [c for c in cols if has(c[0])]
    if cols:
        head = ["Partido", "Goles"] + [c[1] for c in cols]
        L += ["", "### Estadísticas esperadas (local–visitante, total)", "", row_of(head), "|" + "---|" * len(head)]
        for r in results:
            L.append(row_of([f"{r['local']} vs {r['visitante']}", pair(r["xg"])]
                            + [fn(r) if k in r else "-" for k, _, fn in cols]))
    L.append("_Son promedios: el resultado real varía bastante alrededor de ellos (p. ej. 4 amarillas "
             "esperadas terminan con frecuencia entre 2 y 7)._")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--league", required=True)
    ap.add_argument("--home")
    ap.add_argument("--away")
    ap.add_argument("--odds", nargs=3, type=float, metavar=("L", "E", "V"),
                    help="Cuotas decimales 1X2 para calcular ventaja")
    ap.add_argument("--fixtures", action="store_true", help="Predecir futbol_data/<LIGA>_fixtures.csv")
    ap.add_argument("--fixtures-file", help="CSV propio con columnas home,away")
    ap.add_argument("--ratings", action="store_true", help="Mostrar ranking de fuerza")
    ap.add_argument("--w-dc", type=float, default=0.65, help="Peso del modelo de goles frente a Elo")
    ap.add_argument("--alpha", type=float, default=ALPHA,
                    help="Peso de Dixon-Coles frente a tiros a puerta (1 = ignorar tiros)")
    ap.add_argument("--w-tot", type=float, default=W_TOTALS,
                    help="Peso del modelo frente a la frecuencia de la liga en mercados de totales")
    ap.add_argument("--xi", type=float, default=None, help="Decaimiento temporal por día (def. el de la liga)")
    ap.add_argument("--json", help="Guardar predicciones en JSON")
    ap.add_argument("--resumen", action="store_true",
                    help="Solo la tabla resumen (sin el detalle de cada partido)")
    a = ap.parse_args()
    if a.xi is None:
        a.xi = xi_for(a.league)

    df = played(load_league(a.league))
    cup = a.league.upper() == "UCL"  # conjunto europeo: totales con la frecuencia de la Champions
    mm = MatchModel(xi=a.xi, w_dc=a.w_dc, alpha=a.alpha, w_totals=a.w_tot).fit(
        df, freq_df=df[df.league == "UCL"] if cup else None)
    dc, elo = mm.dc, mm.elo
    teams = set(dc.teams)
    extras = [n for n, m in (("tiros a puerta", mm.sot), ("córners", mm.corners), ("mitades", mm.h1)) if m is not None]
    print(f"Modelo entrenado: {a.league.upper()} {league_name(a.league)} — {len(df)} partidos hasta "
          f"{df.date.max():%Y-%m-%d}. Ventaja local DC {dc.home_adv:+.2f} (log), rho {dc.rho:+.3f}"
          + (f". Con {', '.join(extras)}" if extras else ". Sin estadísticas de partido (solo goles)")
          + ("" if dc.converged else "  [AVISO: el ajuste no convergió del todo]") + "\n")

    if a.ratings:
        rt = dc.ratings()
        rt["elo"] = rt["equipo"].map(elo.rating)
        if mm.sot is not None:
            rt["tiros_puerta_a_favor"] = rt["equipo"].map(lambda t: mm.sot.expected(t, "__media__")[0])
            rt["tiros_puerta_en_contra"] = rt["equipo"].map(lambda t: mm.sot.expected(t, "__media__")[1])
        if mm.corners is not None:
            rt["córners_a_favor"] = rt["equipo"].map(lambda t: mm.corners.expected(t, "__media__")[0])
        print("## Ranking de fuerza (Dixon-Coles, ponderado por recencia)\n")
        if mm.sot is not None:
            print("(tiros a puerta / córners: esperados como local ante un rival promedio)\n")
        print(rt.round(3).to_string(index=False))
        print()

    pairs = []
    if a.home and a.away:
        pairs.append((match_team(a.home, teams), match_team(a.away, teams), a.odds))
    if a.fixtures or a.fixtures_file:
        path = a.fixtures_file or DATA_DIR / f"{a.league.upper()}_fixtures.csv"
        try:
            fx = pd.read_csv(path)
        except FileNotFoundError:
            sys.exit(f"No existe {path}. Ejecuta: python scripts/fetch_data.py --league {a.league} --fixtures")
        for r in fx.itertuples():
            if r.home not in teams or r.away not in teams:
                print(f"(omitido {r.home} vs {r.away}: equipo sin historial en los datos)")
                continue
            o = None
            if {"odds_h", "odds_d", "odds_a"} <= set(fx.columns) and pd.notna(r.odds_h):
                o = (r.odds_h, r.odds_d, r.odds_a)
            pairs.append((r.home, r.away, o))

    if not pairs and not a.ratings:
        sys.exit("Indica --home y --away, --fixtures o --ratings")

    results = [predict_match(mm, h, aw, o) for h, aw, o in pairs]
    if results:
        if not extras:
            print("(Esta liga no tiene tiros a puerta, córners ni goles al descanso en los datos: "
                  "el resumen solo incluye goles.)\n")
        print("## Resumen\n\n" + summary_table(results) + "\n")
        if not extras:
            pass
        elif mm.fouls is None or mm.yellows is None:
            print("(Esta liga no tiene faltas o tarjetas en los datos.)\n")
    if not a.resumen:
        for r in results:
            print(render(r) + "\n")

    if a.json and results:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2, default=float)
        print(f"JSON guardado en {a.json}")


if __name__ == "__main__":
    main()
