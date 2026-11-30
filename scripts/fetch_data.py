#!/usr/bin/env python3
"""Descarga resultados históricos (y próximos partidos) de football-data.co.uk.

Ejemplos:
    python scripts/fetch_data.py --list
    python scripts/fetch_data.py --league E0 SP1 MEX --seasons 4
    python scripts/fetch_data.py --league MEX --fixtures
    python scripts/fetch_data.py --league E0 --file mi_archivo.csv   # importar CSV local
Los datos se guardan en ./futbol_data/<LIGA>.csv (cambia con FUTBOL_DATA_DIR).
Ligas principales: tiros, tiros a puerta, córners y goles al descanso vienen de
football-data. Ligas extra (Liga MX, MLS, Brasil…): se completan desde ESPN.
"""
import argparse
import sys

import pandas as pd

import europa
from espn import (ESPN_ONLY, ESPN_SLUGS, MAIN_SLUGS, SLUGS, enrich, fetch_espn_league, learn_names,
                  apply_kickoffs, names_to_fd, recent_results, schedule)
from fd_common import (DATA_DIR, EXTRA_LEAGUES, MAIN_LEAGUES, data_path, fetch_fixtures,
                       fetch_league, league_name, normalize, played, _read_csv_bytes)


def drop_played(fx: pd.DataFrame, played_df: pd.DataFrame) -> pd.DataFrame:
    """Quita de los próximos partidos los que ya tienen resultado (mismo local y visitante
    jugado desde 3 días antes de la fecha programada)."""
    if fx.empty:
        return fx
    fx = fx.copy()
    fx["date"] = pd.to_datetime(fx["date"])
    done = played_df[["date", "home", "away"]].rename(columns={"date": "played"})
    m = fx.reset_index().merge(done, on=["home", "away"], how="left")
    hit = m[m.played >= m.date - pd.Timedelta(days=3)]["index"].unique()
    return fx.drop(index=hit).reset_index(drop=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--league", nargs="+", help="Códigos de liga (ver --list)")
    ap.add_argument("--seasons", type=int, default=3, help="Temporadas a descargar (def. 3)")
    ap.add_argument("--fixtures", action="store_true", help="Descargar también próximos partidos")
    ap.add_argument("--file", help="Importar un CSV local con formato football-data")
    ap.add_argument("--list", action="store_true", help="Listar ligas disponibles")
    ap.add_argument("--no-stats", action="store_true",
                    help="No completar tiros/córners/descanso desde ESPN (ligas extra)")
    a = ap.parse_args()

    if a.list or not a.league:
        print("Ligas principales (una temporada por archivo):")
        for k, v in MAIN_LEAGUES.items():
            print(f"  {k:<4} {v}")
        print("\nLigas extra (todas las temporadas en un archivo; formato año calendario):")
        for k, v in EXTRA_LEAGUES.items():
            print(f"  {k:<4} {v}")
        print("\nCompeticiones solo en ESPN (resultados y estadísticas de ESPN, sin cuotas):")
        print(f"  SAU  {league_name('SAU')}")
        print(f"  UCL  {league_name('UCL')} (modelo conjunto con {len(europa.POOL)} ligas europeas)")
        return

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for lg in a.league:
        lg = lg.upper()
        print(f"\n== {lg}: {league_name(lg)} ==")
        try:
            if a.file:
                with open(a.file, "rb") as f:
                    df = normalize(_read_csv_bytes(f.read()), lg)
            elif lg == "UCL":
                print("  armando el conjunto europeo (ligas domésticas + Champions, Europa y Conference League)…")
                df = europa.build(a.seasons, DATA_DIR)
            elif lg in europa.COPAS_POOL:
                pool, cups = europa.COPAS_POOL[lg]
                print(f"  armando el conjunto de la copa ({', '.join(pool)} + {', '.join(cups)})…")
                df = europa.build(a.seasons, DATA_DIR, pool, cups)
            elif lg in ESPN_ONLY:
                df = fetch_espn_league(lg, a.seasons, DATA_DIR)
            else:
                df = fetch_league(lg, a.seasons)
        except Exception as e:
            print(f"ERROR al obtener {lg}: {e}", file=sys.stderr)
            continue
        if lg in ESPN_SLUGS and not a.no_stats:
            print("  completando tiros, córners y goles al descanso desde ESPN…")
            try:
                df, cov = enrich(df, lg, DATA_DIR)
                print(f"  cobertura de estadísticas: {cov:.0%}")
            except Exception as e:
                print(f"  (no se pudieron obtener estadísticas de ESPN: {e})", file=sys.stderr)
        if lg in SLUGS and lg not in ESPN_ONLY and not a.file and not a.no_stats:
            # football-data publica la jornada con retraso: completar con los resultados de ESPN
            try:
                if lg in MAIN_SLUGS:
                    learn_names(df, lg, DATA_DIR)
                n0 = df.hg.notna().sum()
                df = recent_results(df, lg, DATA_DIR)
                if df.hg.notna().sum() > n0:
                    print(f"  +{df.hg.notna().sum() - n0} resultados recientes desde ESPN (aún no en football-data, sin cuotas)")
            except Exception as e:
                print(f"  (ESPN sin resultados recientes: {e})", file=sys.stderr)
        df.to_csv(data_path(lg), index=False)
        p = played(df)
        print(f"  {len(p)} partidos jugados, {p['home'].nunique()} equipos, "
              f"{p['date'].min():%Y-%m-%d} a {p['date'].max():%Y-%m-%d}")
        print(f"  temporadas: {', '.join(sorted(df['season'].unique()))}")
        cov = lambda cols: p[cols].notna().all(axis=1).mean()
        print(f"  con cuotas: {cov(['odds_h']):.0%} · tiros a puerta: {cov(['h_sot', 'a_sot']):.0%} · "
              f"córners: {cov(['h_corners', 'a_corners']):.0%} · goles al descanso: {cov(['hthg', 'htag']):.0%} · "
              f"faltas: {cov(['h_fouls', 'a_fouls']):.0%} · amarillas: {cov(['h_yellow', 'a_yellow']):.0%}"
              f"  ->  {data_path(lg)}")
        if lg in europa.CON_INFERIOR:
            dom = europa.equipos_liga(p, lg)
            c = p[p.league == lg]
            inf = (set(c.home) | set(c.away)) - dom
            print(f"  de ellos {len(c)} de copa; {len(inf)} equipos sin liga en los datos se modelan como «{europa.INFERIOR}»")
        if lg == "UCL":
            ucl = p[p.league == "UCL"]
            print(f"  de ellos {len(ucl)} de Champions; competiciones: {', '.join(sorted(p.league.unique()))}")
            sin = europa.cup_teams_without_league(p)
            if sin:
                print(f"  equipos de Champions sin liga doméstica en los datos ({len(sin)}): {', '.join(sin)}")

        if a.fixtures:
            fp = DATA_DIR / f"{lg}_fixtures.csv"
            fx = pd.DataFrame(columns=["date", "home", "away", "odds_h", "odds_d", "odds_a"])
            if lg not in ESPN_ONLY:
                try:
                    fx = fetch_fixtures(lg)
                except Exception as e:
                    print(f"  (football-data sin próximos partidos: {e})", file=sys.stderr)
            fx = drop_played(fx, p)
            if lg in SLUGS and not a.no_stats:
                # football-data a veces publica la jornada con retraso o deja partidos ya jugados
                try:
                    if lg in MAIN_SLUGS:  # sus estadísticas no pasan por ESPN: aprender los nombres
                        learn_names(df, lg, DATA_DIR)
                    to_fd = names_to_fd(europa.COPAS_POOL[lg][0], DATA_DIR) if lg in europa.COPAS_POOL else None
                    sched = schedule(lg, set(p.home) | set(p.away), DATA_DIR, to_fd=to_fd)
                    # fecha y hora local de ESPN; fuera los partidos que ya empezaron
                    fx, started = apply_kickoffs(fx, sched)
                    if started:
                        print(f"  -{started} partidos ya empezados o terminados (se quitan del pronóstico)")
                    es = drop_played(sched[sched.estado == "pre"][["date", "hora", "home", "away",
                                                                     "odds_h", "odds_d", "odds_a", "ou_o", "ou_u"]], p)
                    known = set(zip(fx.home, fx.away))
                    es = es[[(h, w) not in known for h, w in zip(es.home, es.away)]]
                    if len(es):
                        fx = pd.concat([fx, es], ignore_index=True).sort_values("date")
                        print(f"  +{len(es)} próximos partidos desde ESPN ({es.odds_h.notna().sum()} con cuotas de ESPN)")
                    if len(fx):
                        print(f"  partidos con cuotas: {fx.odds_h.notna().sum()} de {len(fx)}")
                except Exception as e:
                    print(f"  (ESPN sin próximos partidos: {e})", file=sys.stderr)
            if len(fx):
                fx["date"] = pd.to_datetime(fx["date"])
            fx.to_csv(fp, index=False, date_format="%Y-%m-%d")
            print(f"  próximos partidos: {len(fx)}"
                  + (f" ({fx.date.min():%Y-%m-%d} a {fx.date.max():%Y-%m-%d})" if len(fx) else "") + f"  ->  {fp}")


if __name__ == "__main__":
    main()
