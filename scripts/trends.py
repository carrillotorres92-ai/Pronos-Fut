#!/usr/bin/env python3
"""Análisis de tendencias: resumen de liga por temporada, comparativa entre ligas,
tabla y forma de equipos, y ficha detallada de un equipo (con H2H opcional).

Ejemplos:
    python scripts/trends.py --league E0
    python scripts/trends.py --league E0 SP1 I1 D1 MEX          # comparativa entre ligas
    python scripts/trends.py --league SP1 --team "Real Madrid" --vs Barcelona
    python scripts/trends.py --league E0 --form 6 --json salida.json
"""
import argparse
import json

import numpy as np
import pandas as pd

from fd_common import has_stats, league_name, load_league, match_team, played


def pct(x):
    return f"{100 * x:.1f}%"


def league_summary(df: pd.DataFrame) -> pd.DataFrame:
    g = df.assign(tot=df.hg + df.ag)
    rows = []
    for s, d in g.groupby("season", sort=False):
        rows.append({
            "temporada": s, "partidos": len(d),
            "goles/p": d.tot.mean(),
            "gol_local": d.hg.mean(), "gol_visit": d.ag.mean(),
            "local%": (d.hg > d.ag).mean(), "empate%": (d.hg == d.ag).mean(),
            "visit%": (d.hg < d.ag).mean(),
            "over2.5%": (d.tot > 2.5).mean(), "btts%": ((d.hg > 0) & (d.ag > 0)).mean(),
            "0-0%": ((d.hg == 0) & (d.ag == 0)).mean(),
        })
        if has_stats(d, ("h_sot", "a_sot"), 0.5):
            rows[-1]["tiros_p"] = (d.h_shots + d.a_shots).mean()
            rows[-1]["a_puerta_p"] = (d.h_sot + d.a_sot).mean()
            rows[-1]["conversión%"] = d.tot.sum() / (d.h_sot + d.a_sot).sum()
        if has_stats(d, ("h_corners", "a_corners"), 0.5):
            rows[-1]["córners_p"] = (d.h_corners + d.a_corners).mean()
        if has_stats(d, ("h_fouls", "a_fouls"), 0.5):
            rows[-1]["faltas_p"] = (d.h_fouls + d.a_fouls).mean()
        if has_stats(d, ("h_yellow", "a_yellow"), 0.5):
            rows[-1]["amarillas_p"] = (d.h_yellow + d.a_yellow).mean()
        if has_stats(d, ("hthg", "htag"), 0.5):
            h = d.dropna(subset=["hthg", "htag"])
            rows[-1]["goles_1T%"] = (h.hthg + h.htag).sum() / (h.hg + h.ag).sum()
            rows[-1]["1T_over0.5%"] = ((h.hthg + h.htag) > 0.5).mean()
    return pd.DataFrame(rows)


STAT_PCT = ["conversión%", "goles_1T%", "1T_over0.5%"]
STAT_FLOAT = ["tiros_p", "a_puerta_p", "córners_p", "faltas_p", "amarillas_p"]


def team_long(df: pd.DataFrame) -> pd.DataFrame:
    """Una fila por equipo y partido."""
    def side(us, them, team, opp, venue):
        g = lambda c: df[c] if c in df else np.nan
        return pd.DataFrame({"date": df.date, "season": df.season, "team": df[team], "opp": df[opp],
                             "gf": df[f"{us}g"], "ga": df[f"{them}g"], "venue": venue,
                             "sot_f": g(f"{us}_sot"), "sot_c": g(f"{them}_sot"),
                             "cor_f": g(f"{us}_corners"), "cor_c": g(f"{them}_corners"),
                             "g1_f": g(f"{us}thg" if us == "h" else "htag"),
                             "g1_c": g("htag" if us == "h" else "hthg"),
                             "fal_f": g(f"{us}_fouls"), "fal_c": g(f"{them}_fouls"),
                             "ama_f": g(f"{us}_yellow")})
    h = side("h", "a", "home", "away", "L")
    a = side("a", "h", "away", "home", "V")
    t = pd.concat([h, a]).sort_values("date").reset_index(drop=True)
    t["res"] = np.where(t.gf > t.ga, "G", np.where(t.gf == t.ga, "E", "P"))
    t["pts"] = t.res.map({"G": 3, "E": 1, "P": 0})
    return t


def streak(results: list[str]) -> str:
    """Racha actual a partir del último partido."""
    if not results:
        return "-"
    rev = results[::-1]
    unbeaten = next((i for i, r in enumerate(rev) if r == "P"), len(rev))
    winless = next((i for i, r in enumerate(rev) if r == "G"), len(rev))
    if rev[0] == "G":
        n = next((i for i, r in enumerate(rev) if r != "G"), len(rev))
        return _pl(n, "victoria", "victorias") + (f" ({unbeaten} sin perder)" if unbeaten > n else "")
    if rev[0] == "E":
        return f"{unbeaten} sin perder"
    n = next((i for i, r in enumerate(rev) if r != "P"), len(rev))
    return _pl(n, "derrota", "derrotas") + (f" ({winless} sin ganar)" if winless > n else "")


def _pl(n, sing, plur):
    return f"{n} {sing if n == 1 else plur}"


def team_table(df: pd.DataFrame, form_n: int = 5) -> pd.DataFrame:
    season = df.season.iloc[-1]
    t = team_long(df[df.season == season])
    rows = []
    for team, d in t.groupby("team"):
        last = d.tail(form_n)
        hd, ad = d[d.venue == "L"], d[d.venue == "V"]
        ppg = d.pts.mean()
        rows.append({
            "equipo": team, "PJ": len(d), "G": (d.res == "G").sum(), "E": (d.res == "E").sum(),
            "P": (d.res == "P").sum(), "GF": int(d.gf.sum()), "GC": int(d.ga.sum()),
            "DG": int(d.gf.sum() - d.ga.sum()), "Pts": int(d.pts.sum()),
            "PPG": ppg, "PPG_local": hd.pts.mean() if len(hd) else np.nan,
            "PPG_visit": ad.pts.mean() if len(ad) else np.nan,
            "forma": "".join(last.res), f"PPG_ult{form_n}": last.pts.mean(),
            "momento": last.pts.mean() - ppg,
            "over2.5%": ((d.gf + d.ga) > 2.5).mean(), "btts%": ((d.gf > 0) & (d.ga > 0)).mean(),
            "porteria0%": (d.ga == 0).mean(), "racha": streak(list(d.res)),
        })
    tab = pd.DataFrame(rows).sort_values(["Pts", "DG", "GF"], ascending=False).reset_index(drop=True)
    tab.index += 1
    return tab


def stats_table(df: pd.DataFrame) -> pd.DataFrame | None:
    """Estadísticas de juego por equipo en la temporada actual (por partido)."""
    cur = df[df.season == df.season.iloc[-1]]
    if not has_stats(cur, ("h_sot", "a_sot"), 0.5):
        return None
    t = team_long(cur)
    rows = []
    for team, d in t.groupby("team"):
        s = d.dropna(subset=["sot_f"])
        r = {"equipo": team, "a_puerta_F": s.sot_f.mean(), "a_puerta_C": s.sot_c.mean(),
             "conv%": s.gf.sum() / max(s.sot_f.sum(), 1), "paradas%": 1 - s.ga.sum() / max(s.sot_c.sum(), 1)}
        c = d.dropna(subset=["cor_f"])
        if len(c):
            r["córners_F"], r["córners_C"] = c.cor_f.mean(), c.cor_c.mean()
        fo = d.dropna(subset=["fal_f"])
        if len(fo):
            r["faltas_hechas"], r["faltas_recibidas"] = fo.fal_f.mean(), fo.fal_c.mean()
        am = d.dropna(subset=["ama_f"])
        if len(am):
            r["amarillas"] = am.ama_f.mean()
        h = d.dropna(subset=["g1_f"])
        if len(h):
            r["gol_1T_F"], r["gol_1T_C"] = h.g1_f.mean(), h.g1_c.mean()
            r["gol_2T_F"], r["gol_2T_C"] = (h.gf - h.g1_f).mean(), (h.ga - h.g1_c).mean()
        rows.append(r)
    tab = pd.DataFrame(rows)
    tab["dif_a_puerta"] = tab.a_puerta_F - tab.a_puerta_C
    return tab.sort_values("dif_a_puerta", ascending=False).reset_index(drop=True)


def fmt_table(df: pd.DataFrame, pct_cols=(), float_cols=()) -> str:
    d = df.copy()
    for c in pct_cols:
        if c in d:
            d[c] = d[c].map(lambda v: "-" if pd.isna(v) else pct(v))
    for c in float_cols:
        if c in d:
            d[c] = d[c].map(lambda v: "-" if pd.isna(v) else f"{v:+.2f}" if c in ("momento", "dif_a_puerta")
                            else f"{v:.2f}")
    return d.to_markdown() if hasattr(d, "to_markdown") and _has_tabulate() else d.to_string()


def _has_tabulate():
    try:
        import tabulate  # noqa: F401
        return True
    except ImportError:
        return False


def team_report(df: pd.DataFrame, team: str, vs: str | None, last_n: int = 10) -> str:
    t = team_long(df)
    d = t[t.team == team]
    cur = d[d.season == df.season.iloc[-1]]
    out = [f"## Ficha: {team}\n"]
    out.append(f"Temporada actual: {len(cur)} PJ, PPG {cur.pts.mean():.2f}, "
               f"GF/p {cur.gf.mean():.2f}, GC/p {cur.ga.mean():.2f}, racha: {streak(list(d.res))}")
    for v, name in (("L", "Local"), ("V", "Visitante")):
        x = cur[cur.venue == v]
        if len(x):
            out.append(f"- {name}: {len(x)} PJ, PPG {x.pts.mean():.2f}, GF/p {x.gf.mean():.2f}, "
                       f"GC/p {x.ga.mean():.2f}, over2.5 {pct(((x.gf + x.ga) > 2.5).mean())}, "
                       f"BTTS {pct(((x.gf > 0) & (x.ga > 0)).mean())}")
    s = cur.dropna(subset=["sot_f"])
    if len(s) >= 3:
        line = (f"- Tiros a puerta: {s.sot_f.mean():.1f} a favor, {s.sot_c.mean():.1f} en contra por partido; "
                f"conversión {pct(s.gf.sum() / max(s.sot_f.sum(), 1))}")
        c = cur.dropna(subset=["cor_f"])
        if len(c):
            line += f"; córners {c.cor_f.mean():.1f} a favor, {c.cor_c.mean():.1f} en contra"
        out.append(line)
    fo = cur.dropna(subset=["fal_f"])
    if len(fo) >= 3:
        line = f"- Faltas: {fo.fal_f.mean():.1f} cometidas, {fo.fal_c.mean():.1f} recibidas por partido"
        am = cur.dropna(subset=["ama_f"])
        if len(am):
            line += f"; {am.ama_f.mean():.1f} amarillas por partido"
        out.append(line)
    h = cur.dropna(subset=["g1_f"])
    if len(h) >= 3:
        out.append(f"- Por mitades: 1T {h.g1_f.mean():.2f} a favor / {h.g1_c.mean():.2f} en contra · "
                   f"2T {(h.gf - h.g1_f).mean():.2f} / {(h.ga - h.g1_c).mean():.2f} goles por partido")
    has_s = d.sot_f.notna().any()
    out.append(f"\nÚltimos {last_n} partidos:" + ("  (tiros a puerta F-C, córners F-C, descanso)" if has_s else ""))
    for r in d.tail(last_n).itertuples():
        extra = ""
        if has_s and pd.notna(r.sot_f):
            extra = f"   TaP {int(r.sot_f)}-{int(r.sot_c)}"
            if pd.notna(r.cor_f):
                extra += f"  C {int(r.cor_f)}-{int(r.cor_c)}"
            if pd.notna(r.g1_f):
                extra += f"  HT {int(r.g1_f)}-{int(r.g1_c)}"
        out.append(f"  {r.date:%Y-%m-%d} {r.venue} vs {r.opp:<22} {int(r.gf)}-{int(r.ga)} {r.res}{extra}")
    # evolución por bloques de 5 partidos
    blocks = d.tail(20).reset_index(drop=True)
    if len(blocks) >= 10:
        b = blocks.groupby(blocks.index // 5).agg(pts=("pts", "mean"), gf=("gf", "mean"), ga=("ga", "mean"))
        out.append("\nTendencia (bloques de 5 partidos, del más antiguo al más reciente):")
        out.append("  PPG: " + " → ".join(f"{v:.1f}" for v in b.pts))
        out.append("  GF/p: " + " → ".join(f"{v:.1f}" for v in b.gf))
        out.append("  GC/p: " + " → ".join(f"{v:.1f}" for v in b.ga))
    if vs:
        h2h = df[((df.home == team) & (df.away == vs)) | ((df.home == vs) & (df.away == team))]
        out.append(f"\nHead-to-head vs {vs} ({len(h2h)} partidos en los datos):")
        for r in h2h.itertuples():
            out.append(f"  {r.date:%Y-%m-%d} {r.home} {int(r.hg)}-{int(r.ag)} {r.away}")
        if len(h2h):
            w = ((h2h.home == team) & (h2h.hg > h2h.ag)).sum() + ((h2h.away == team) & (h2h.ag > h2h.hg)).sum()
            dr = (h2h.hg == h2h.ag).sum()
            out.append(f"  Balance {team}: {w}G {dr}E {len(h2h) - w - dr}P "
                       "(muestra pequeña: úsalo como contexto, no como predictor)")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--league", nargs="+", required=True)
    ap.add_argument("--team")
    ap.add_argument("--vs")
    ap.add_argument("--form", type=int, default=5, help="Partidos para la forma reciente")
    ap.add_argument("--json", help="Guardar resultados en JSON")
    a = ap.parse_args()

    result = {}
    if len(a.league) > 1:
        rows = []
        for lg in a.league:
            df = played(load_league(lg))
            s = league_summary(df[df.season == df.season.iloc[-1]]).iloc[0].to_dict()
            prev = league_summary(df).iloc[-2] if df.season.nunique() > 1 else None
            s["liga"] = f"{lg} {league_name(lg)}"
            s["Δgoles vs ant."] = s["goles/p"] - prev["goles/p"] if prev is not None else np.nan
            rows.append(s)
        comp = pd.DataFrame(rows).set_index("liga").sort_values("goles/p", ascending=False)
        print("# Comparativa entre ligas (temporada en curso)\n")
        print(fmt_table(comp, pct_cols=["local%", "empate%", "visit%", "over2.5%", "btts%", "0-0%", *STAT_PCT],
                        float_cols=["goles/p", "gol_local", "gol_visit", "Δgoles vs ant.", *STAT_FLOAT]))
        result["comparativa"] = comp.reset_index().to_dict("records")

    for lg in a.league:
        df = played(load_league(lg))
        if a.team:
            team = match_team(a.team, set(df.home) | set(df.away))
            vs = match_team(a.vs, set(df.home) | set(df.away)) if a.vs else None
            print(team_report(df, team, vs))
            continue
        summ = league_summary(df)
        tab = team_table(df, a.form)
        print(f"\n# {lg} — {league_name(lg)}\n\n## Tendencias por temporada\n")
        print(fmt_table(summ.set_index("temporada"),
                        pct_cols=["local%", "empate%", "visit%", "over2.5%", "btts%", "0-0%", *STAT_PCT],
                        float_cols=["goles/p", "gol_local", "gol_visit", *STAT_FLOAT]))
        st = stats_table(df)
        if st is not None:
            print(f"\n## Estadísticas de juego por partido — temporada {df.season.iloc[-1]}\n")
            print("F = a favor, C = en contra; conv% = goles / tiros a puerta; paradas% = tiros a puerta "
                  "rivales que no fueron gol. Ordenado por diferencia de tiros a puerta (mejor indicador "
                  "de fuerza real que los goles con pocas jornadas).\n")
            st.index += 1
            print(fmt_table(st, pct_cols=["conv%", "paradas%"],
                            float_cols=[c for c in st.columns if c not in ("equipo", "conv%", "paradas%")]))
            result.setdefault(lg, {})["estadisticas"] = st.to_dict("records")
        print(f"\n## Tabla y forma — temporada {df.season.iloc[-1]}\n")
        show = ["equipo", "PJ", "G", "E", "P", "GF", "GC", "DG", "Pts", "PPG_local", "PPG_visit",
                "forma", "momento", "over2.5%", "btts%", "racha"]
        print(fmt_table(tab[show], pct_cols=["over2.5%", "btts%"],
                        float_cols=["PPG_local", "PPG_visit", "momento"]))
        hot = tab.sort_values("momento", ascending=False)
        print("\nEn alza (PPG reciente vs temporada): " +
              ", ".join(f"{r.equipo} ({r.momento:+.2f})" for r in hot.head(3).itertuples()))
        print("En baja: " + ", ".join(f"{r.equipo} ({r.momento:+.2f})" for r in hot.tail(3)[::-1].itertuples()))
        result.setdefault(lg, {}).update({"temporadas": summ.to_dict("records"), "tabla": tab.to_dict("records")})

    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2, default=float)
        print(f"\nJSON guardado en {a.json}")


if __name__ == "__main__":
    main()
