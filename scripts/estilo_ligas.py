#!/usr/bin/env python3
"""Perfil de estilo de cada liga y de cada equipo (3-dic-2026).

Fuentes:
  - datos/<LIGA>.csv (football-data / ESPN, desde 2023): goles, medio tiempo, tiros, córners, faltas, amarillas
    y cuotas -> perfil histórico de la liga (3+ temporadas).
  - datos/estilo/<LIGA>.csv (estilo_descarga.py, últimos 12 meses): posesión, pases, centros, balones largos,
    entradas, intercepciones, despejes, fueras de lugar, rojas -> estilo de juego de liga y equipos.
  - datos/backtest_dump/bt_<LIGA>.csv: RPS del modelo y del mercado (qué tan predecible es la liga).
  - datos/dashboard/evaluados.json: resultados en vivo de nuestros pronósticos por liga.

Salida: datos/estilo/perfil_ligas.csv, datos/estilo/perfil_equipos.csv y el texto en consola.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from fd_common import ALL_LEAGUES, DATA_DIR  # noqa: E402
from estilo_descarga import LIGAS  # noqa: E402

DESDE = pd.Timestamp("2023-07-01")
NOMBRE_DASH = {  # nombre de liga en evaluados.json -> código
    "Premier League": "E0", "La Liga": "SP1", "LaLiga": "SP1", "Serie A": "I1", "Bundesliga": "D1",
    "Ligue 1": "F1", "Eredivisie": "N1", "Primeira Liga": "P1", "Pro League": "B1", "Süper Lig": "T1",
    "Liga MX": "MEX", "MLS": "USA", "Brasileirão": "BRA", "Serie A (Brasil)": "BRA", "Liga Profesional": "ARG",
    "Saudi Pro League": "SAU", "Champions League": "UCL", "Europa League": "UEL", "Conference League": "UECL",
    "Copa del Rey": "CDR", "Carabao Cup": "CRB", "Copa Italia": "CIT", "FA Cup": "FAC", "Copa de Escocia": "SCC", "Championship": "E1", "League One": "E2", "League Two": "E3", "Liga de Naciones UEFA": "UNL", "Liga de Naciones Concacaf": "CNL",
    "Liga Profesional Argentina": "ARG", "Superliga de Turquía": "T1", "Primera División de Bélgica": "B1",
    "Bundesliga de Austria": "AUT", "Superliga de Grecia": "G1", "Superliga de Dinamarca": "DNK", "2. Bundesliga": "D2", "Eliteserien": "NOR", "Segunda División": "SP2", "Eerste Divisie": "N2",
}


def rps(P, y):
    o = np.zeros_like(P)
    o[np.arange(len(y)), y] = 1
    return ((np.cumsum(P, 1) - np.cumsum(o, 1))[:, :2] ** 2).sum(1) / 2


def historico(code: str) -> dict:
    d = pd.read_csv(DATA_DIR / f"{code}.csv", parse_dates=["date"])
    if "league" in d:
        d = d[d.league == code]
    d = d[d.date >= DESDE].dropna(subset=["hg", "ag"])
    g = d.hg + d.ag
    r = {"liga": code, "nombre": ALL_LEAGUES.get(code, code), "partidos": len(d),
         "goles": g.mean(), "mas_2_5": (g > 2.5).mean(), "ambos": ((d.hg > 0) & (d.ag > 0)).mean(),
         "local": (d.hg > d.ag).mean(), "empate": (d.hg == d.ag).mean(), "visita": (d.hg < d.ag).mean(),
         "cero_cero": (g == 0).mean(), "dif_local_goles": (d.hg - d.ag).mean()}
    ht = d.dropna(subset=["hthg", "htag"])
    if len(ht) > 50 and (ht.hg + ht.ag).sum() > 0:
        r["goles_1t_pct"] = (ht.hthg + ht.htag).sum() / (ht.hg + ht.ag).sum()
    for col, a, b in (("tiros", "h_shots", "a_shots"), ("tiros_puerta", "h_sot", "a_sot"),
                      ("corners", "h_corners", "a_corners"), ("faltas", "h_fouls", "a_fouls"),
                      ("amarillas", "h_yellow", "a_yellow")):
        s = d.dropna(subset=[a, b])
        if len(s) >= 0.5 * len(d) and len(s) > 30:
            r[col] = (s[a] + s[b]).mean()
            r[f"{col}_dif_local"] = (s[a] - s[b]).mean()
    s = d.dropna(subset=["h_sot", "a_sot"])
    if len(s) > 30 and (s.h_sot + s.a_sot).sum():
        r["goles_por_tiro_puerta"] = (s.hg + s.ag).sum() / (s.h_sot + s.a_sot).sum()
    # equilibrio competitivo: desviación de puntos por partido entre equipos (temporada más reciente completa)
    pts = []
    for lado, gf, gc in (("home", "hg", "ag"), ("away", "ag", "hg")):
        t = d[[lado, gf, gc, "season"]].rename(columns={lado: "eq", gf: "gf", gc: "gc"})
        t["pts"] = np.select([t.gf > t.gc, t.gf == t.gc], [3, 1], 0)
        pts.append(t)
    pts = pd.concat(pts)
    if code not in {"UCL", "UEL", "UECL", "CDR", "CRB", "CIT", "FAC", "SCC", "UNL", "CNL"}:
        temporadas = pts.season.value_counts()
        temp = temporadas[temporadas >= temporadas.max() * 0.8].index
        ppp = pts[pts.season.isin(temp)].groupby(["season", "eq"]).pts.mean()
        r["desv_puntos"] = ppp.groupby(level=0).std().mean()
    # mercado: probabilidad del favorito y acierto del favorito
    o = d.dropna(subset=["odds_h", "odds_d", "odds_a"])
    if len(o) > 50:
        P = 1 / o[["odds_h", "odds_d", "odds_a"]].to_numpy(float)
        P /= P.sum(1, keepdims=True)
        y = np.select([o.hg > o.ag, o.hg == o.ag], [0, 1], 2)
        k = P.argmax(1)
        r["p_favorito_mercado"] = P.max(1).mean()
        r["acierto_favorito_mercado"] = (k == y).mean()
        r["rps_mercado_hist"] = rps(P, y).mean()
    return r


def predictibilidad(code: str) -> dict:
    p = DATA_DIR / "backtest_dump" / f"bt_{code}.csv"
    if not p.exists():
        return {}
    d = pd.read_csv(p).dropna(subset=["enst_1"])
    y = d.y.to_numpy(int)
    r = {"bt_partidos": len(d), "rps_modelo_bt": rps(d[["enst_1", "enst_x", "enst_2"]].to_numpy(float), y).mean()}
    m = d.dropna(subset=["mkt_1"])
    if len(m) > 50:
        M = m[["mkt_1", "mkt_x", "mkt_2"]].to_numpy(float)
        M /= M.sum(1, keepdims=True)
        r["rps_mercado_bt"] = rps(M, m.y.to_numpy(int)).mean()
    E = d[["enst_1", "enst_x", "enst_2"]].to_numpy(float)
    r["acierto_modelo_bt"] = (E.argmax(1) == y).mean()
    return r


def en_vivo() -> pd.DataFrame:
    p = DATA_DIR / "dashboard" / "evaluados.json"
    if not p.exists():
        return pd.DataFrame()
    e = pd.DataFrame(json.load(open(p)))
    code = {}
    for n in e.liga.unique():
        code[n] = NOMBRE_DASH.get(n) or next((c for c, nm in ALL_LEAGUES.items() if n.lower() in nm.lower()), n)
    e["codigo"] = e.liga.map(code)
    e["ses_cor"] = e.cor_real - e.cor_esperado
    e["ses_ama"] = e.ama_real - e.ama_esperado
    agg = e.groupby("codigo").agg(
        vivo_partidos=("acierto", "size"), vivo_acierto=("acierto", "mean"), vivo_rps=("rps", "mean"),
        vivo_rps_mercado=("rps_mercado", "mean"), vivo_brier_o25=("brier_mas_2_5", "mean"),
        vivo_brier_ambos=("brier_ambos", "mean"), vivo_rec_n=("recomendacion_ok", "count"),
        vivo_rec_acierto=("recomendacion_ok", "mean"),
        vivo_err_corners=("cor_error", lambda s: s.abs().mean()), vivo_err_tiros_puerta=("tap_error", lambda s: s.abs().mean()),
        vivo_err_amarillas=("ama_error", lambda s: s.abs().mean()), vivo_sesgo_corners=("ses_cor", "mean"),
        vivo_sesgo_amarillas=("ses_ama", "mean"))
    return agg


ESTILO = ["posesion", "pases", "pases_ok", "centros", "largos", "entradas", "intercepciones", "despejes",
          "fueras_lugar", "tiros", "tiros_puerta", "tiros_bloqueados", "corners", "faltas", "amarillas", "rojas",
          "atajadas", "gf", "gc"]


def estilo_partidos(code: str) -> pd.DataFrame:
    p = DATA_DIR / "estilo" / f"{code}.csv"
    if not p.exists():
        return pd.DataFrame()
    d = pd.read_csv(p)
    d = d[d.pases.notna() & (d.pases > 50)].copy()  # partidos sin estadísticas reales
    for c in ("centros", "centros_ok", "largos", "largos_ok", "intercepciones"):
        if c in d and (d[c].fillna(0) == 0).mean() > 0.9:  # ESPN no lo reporta en esa liga (Bélgica, Turquía, Austria, Saudí)
            d[c] = np.nan
    d["prec_pase"] = d.pases_ok / d.pases
    d["pct_largos"] = d.largos / d.pases
    d["centros_por_corner"] = d.centros / d.corners.replace(0, np.nan)
    d["pases_por_tiro"] = d.pases / d.tiros.replace(0, np.nan)
    d["dominio"] = (d.posesion - 50).abs()
    return d


def estilo_liga(d: pd.DataFrame) -> dict:
    if d.empty:
        return {}
    r = {"estilo_partidos": d.id.nunique()}
    for c in ("pases", "prec_pase", "pct_largos", "centros", "entradas", "intercepciones", "despejes",
              "fueras_lugar", "tiros_bloqueados", "pases_por_tiro", "rojas", "dominio"):
        r[f"est_{c}"] = d[c].mean()
    # partidos con 2 equipos -> rojas por partido
    r["est_rojas"] = d.rojas.mean() * 2
    # ¿la posesión gana? tasa de victoria del equipo con más posesión (≥55 %)
    dom = d[d.posesion >= 55]
    r["gana_con_posesion"] = (dom.gf > dom.gc).mean()
    r["pierde_con_posesion"] = (dom.gf < dom.gc).mean()
    return r


ETIQ = [  # (columna z, umbral, etiqueta) ; z relativa a su liga
    ("posesion", 0.9, "posesión"), ("pct_largos", 0.9, "juego directo"), ("centros", 0.9, "centros"),
    ("tiros", 0.9, "volumen de tiro"), ("corners", 0.9, "muchos córners"), ("faltas", 0.9, "físico/faltas"),
    ("amarillas", 0.9, "muchas tarjetas"), ("intercepciones", 0.9, "recuperación"),
    ("riv_tiros", -0.9, "defensa que concede poco"), ("riv_tiros", 0.9, "concede mucho"),
]


def equipos(d: pd.DataFrame, code: str) -> pd.DataFrame:
    if d.empty:
        return pd.DataFrame()
    cols = ["posesion", "pases", "prec_pase", "pct_largos", "centros", "tiros", "tiros_puerta", "corners",
            "faltas", "amarillas", "intercepciones", "entradas", "gf", "gc", "riv_tiros", "riv_tiros_puerta",
            "riv_corners", "riv_faltas", "riv_amarillas"]
    g = d.groupby("equipo")
    t = g[cols].mean()
    t["pj"] = g.size()
    t["pts_pj"] = g.apply(lambda x: (3 * (x.gf > x.gc) + (x.gf == x.gc)).mean(), include_groups=False)
    t["conversion"] = g.gf.sum() / g.tiros_puerta.sum().replace(0, np.nan)
    t["atajadas_pct"] = 1 - g.gc.sum() / g.riv_tiros_puerta.sum().replace(0, np.nan)
    t["mas_2_5"] = g.apply(lambda x: ((x.gf + x.gc) > 2.5).mean(), include_groups=False)
    t["ambos"] = g.apply(lambda x: ((x.gf > 0) & (x.gc > 0)).mean(), include_groups=False)
    t["corners_total"] = t.corners + t.riv_corners
    t["amarillas_total"] = t.amarillas + t.riv_amarillas
    for lado, nm in ((True, "casa"), (False, "fuera")):
        h = d[d.local == lado].groupby("equipo")
        t[f"pts_{nm}"] = h.apply(lambda x: (3 * (x.gf > x.gc) + (x.gf == x.gc)).mean(), include_groups=False)
        t[f"posesion_{nm}"] = h.posesion.mean()
        t[f"tiros_{nm}"] = h.tiros.mean()
    ultima = g.fecha.max()
    t["vigente"] = pd.to_datetime(ultima) >= pd.to_datetime(d.fecha.max()) - pd.Timedelta(days=120)
    # Ajuste por rival («mismas condiciones»): lo que el equipo hace menos lo que sus rivales suelen permitir
    permite = d.groupby("equipo")[["tiros", "corners", "posesion"]].mean()  # lo que hace cada equipo
    concede = d.groupby("rival")[["tiros", "corners", "posesion"]].mean()   # lo que le hacen a cada equipo
    liga_m = d[["tiros", "corners", "posesion"]].mean()
    for c in ("tiros", "corners", "posesion"):
        esperado = d.rival.map(concede[c]) - liga_m[c]  # cuánto más/menos de lo normal permite el rival de ese día
        adj = (d[c] - esperado).groupby(d.equipo).mean()
        t[f"{c}_aj"] = adj
    t = t[t.pj >= 5]
    if t.empty:
        return pd.DataFrame()
    z = (t[cols] - t[cols].mean()) / t[cols].std(ddof=0).replace(0, np.nan)
    etq = []
    for eq in t.index:
        e = [nm for c, u, nm in ETIQ if (z.at[eq, c] >= u if u > 0 else z.at[eq, c] <= u)]
        etq.append(", ".join(e) if e else "equilibrado")
    t["estilo"] = etq
    t.insert(0, "liga", code)
    return t.reset_index()


def main():
    ligas, eqs = [], []
    vivo = en_vivo()
    for code in LIGAS:
        try:
            r = historico(code)
        except FileNotFoundError:
            continue
        r.update(predictibilidad(code))
        d = estilo_partidos(code)
        r.update(estilo_liga(d))
        if code in vivo.index:
            r.update(vivo.loc[code].to_dict())
        ligas.append(r)
        eqs.append(equipos(d, code))
    L = pd.DataFrame(ligas).set_index("liga")
    E = pd.concat([e for e in eqs if len(e)])
    out = DATA_DIR / "estilo"
    L.to_csv(out / "perfil_ligas.csv")
    E.to_csv(out / "perfil_equipos.csv", index=False)
    pd.set_option("display.width", 250, "display.max_columns", 60)
    print(L.round(3).T.to_string())
    print(E.groupby("liga").size())


if __name__ == "__main__":
    main()
