"""Utilidades compartidas: códigos de ligas, descarga y normalización de datos
de football-data.co.uk, y búsqueda difusa de nombres de equipos.

Formato normalizado (columnas):
    date (datetime), season (str), league (str), home, away, hg, ag,
    odds_h, odds_d, odds_a   (cuotas de cierre/promedio si existen; NaN si no)
    open_h, open_d, open_a   (cuotas previas al cierre, solo ligas principales)
    hthg, htag               goles al descanso
    h_shots, a_shots, h_sot, a_sot, h_corners, a_corners   tiros, tiros a puerta, córners
    h_fouls, a_fouls, h_yellow, a_yellow                   faltas cometidas, tarjetas amarillas
    referee                  árbitro (solo Inglaterra y Escocia)
    (NaN cuando la fuente no los trae)
"""
from __future__ import annotations

import difflib
import io
import os
import sys
import urllib.request
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

BASE = "https://www.football-data.co.uk"

# Ligas "principales" (un CSV por temporada): /mmz4281/{2526}/{code}.csv
MAIN_LEAGUES = {
    "E0": "Inglaterra - Premier League",
    "E1": "Inglaterra - Championship",
    "E2": "Inglaterra - League One",
    "E3": "Inglaterra - League Two",
    "SC0": "Escocia - Premiership",
    "SC1": "Escocia - Championship",
    "SC2": "Escocia - League One",
    "SC3": "Escocia - League Two",
    "D1": "Alemania - Bundesliga",
    "D2": "Alemania - 2. Bundesliga",
    "SP1": "España - La Liga",
    "SP2": "España - Segunda División",
    "I1": "Italia - Serie A",
    "I2": "Italia - Serie B",
    "F1": "Francia - Ligue 1",
    "F2": "Francia - Ligue 2",
    "N1": "Países Bajos - Eredivisie",
    "B1": "Bélgica - Pro League",
    "P1": "Portugal - Primeira Liga",
    "T1": "Turquía - Süper Lig",
    "G1": "Grecia - Super League",
}

# Ligas "extra" (un solo CSV con todas las temporadas): /new/{CODE}.csv
EXTRA_LEAGUES = {
    "MEX": "México - Liga MX",
    "USA": "Estados Unidos - MLS",
    "BRA": "Brasil - Serie A",
    "ARG": "Argentina - Liga Profesional",
    "JPN": "Japón - J1 League",
    "CHN": "China - Super League",
    "AUT": "Austria - Bundesliga",
    "SWZ": "Suiza - Super League",
    "DNK": "Dinamarca - Superliga",
    "NOR": "Noruega - Eliteserien",
    "SWE": "Suecia - Allsvenskan",
    "FIN": "Finlandia - Veikkausliiga",
    "IRL": "Irlanda - Premier Division",
    "POL": "Polonia - Ekstraklasa",
    "ROU": "Rumania - Liga I",
    "RUS": "Rusia - Premier League",
}

# Solo en ESPN (ver espn.py / europa.py): sin cuotas
ESPN_LEAGUES = {
    "SAU": "Arabia Saudita - Saudi Pro League",
    "N2": "Países Bajos - Eerste Divisie",
    "UCL": "Europa - UEFA Champions League",
    "UEL": "Europa - UEFA Europa League",
    "UECL": "Europa - UEFA Conference League",
    "CDR": "España - Copa del Rey",
    "CRB": "Inglaterra - Carabao Cup",
    "CIT": "Italia - Coppa Italia",
    "FAC": "Inglaterra - FA Cup",
    "SCC": "Escocia - Copa de Escocia",
    "UNL": "Selecciones - UEFA Liga de Naciones",
    "CNL": "Selecciones - Liga de Naciones de la Concacaf",
    "AMI": "Selecciones - Amistosos internacionales",
    "WCQE": "Selecciones - Eliminatoria mundialista UEFA",
    "WCQC": "Selecciones - Eliminatoria mundialista Concacaf",
    "WCQS": "Selecciones - Eliminatoria mundialista Conmebol",
    "EUR": "Selecciones - Eurocopa",
    "EURQ": "Selecciones - Eliminatoria de la Eurocopa",
    "ORO": "Selecciones - Copa Oro",
    "MUN": "Selecciones - Copa del Mundo",
    "CAM": "Selecciones - Copa América",
}

ALL_LEAGUES = {**MAIN_LEAGUES, **EXTRA_LEAGUES, **ESPN_LEAGUES}

DATA_DIR = Path(os.environ.get("FUTBOL_DATA_DIR", Path.cwd() / "futbol_data"))


def league_name(code: str) -> str:
    return ALL_LEAGUES.get(code.upper(), code)


def season_codes(n: int, today: date | None = None) -> list[str]:
    """Últimas n temporadas en formato '2526' (la temporada europea arranca en julio)."""
    today = today or date.today()
    start = today.year if today.month >= 7 else today.year - 1
    out = []
    for y in range(start - n + 1, start + 1):
        out.append(f"{y % 100:02d}{(y + 1) % 100:02d}")
    return out


def _download(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 futbol-predictor"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def _read_csv_bytes(raw: bytes) -> pd.DataFrame:
    for enc in ("utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(io.BytesIO(raw), encoding=enc, on_bad_lines="skip")
        except UnicodeDecodeError:
            continue
    raise ValueError("No se pudo decodificar el CSV")


def _parse_dates(s: pd.Series) -> pd.Series:
    d = pd.to_datetime(s, format="%d/%m/%Y", errors="coerce")
    d2 = pd.to_datetime(s, format="%d/%m/%y", errors="coerce")
    return d.fillna(d2)


def _first_available(df: pd.DataFrame, groups: list[tuple[str, str, str]]):
    """Cuotas por fila: toma el primer grupo con las tres cuotas presentes en *esa* fila.
    (Antes se elegía el primer grupo cuyas columnas existieran aunque estuvieran vacías,
    lo que dejaba sin cuotas a la Liga MX desde 2025 porque PSCH venía en blanco.)"""
    nan = pd.Series(np.nan, index=df.index)
    out = [nan.copy(), nan.copy(), nan.copy()]
    for h, d, a in groups:
        if not {h, d, a} <= set(df.columns):
            continue
        trio = [pd.to_numeric(df[c], errors="coerce") for c in (h, d, a)]
        fill = out[0].isna() & trio[0].notna() & trio[1].notna() & trio[2].notna()
        for k in range(3):
            out[k] = out[k].where(~fill, trio[k])
    return tuple(out)


# Estadísticas de partido (solo en las ligas principales de football-data; para las
# extra se completan con ESPN, ver espn.py). Nombres sin "as" para que itertuples funcione.
STAT_COLS = {"HTHG": "hthg", "HTAG": "htag", "HS": "h_shots", "AS": "a_shots",
             "HST": "h_sot", "AST": "a_sot", "HC": "h_corners", "AC": "a_corners",
             "HF": "h_fouls", "AF": "a_fouls", "HY": "h_yellow", "AY": "a_yellow"}


ODDS_PRIORITY = [  # cierre Pinnacle > promedio cierre > Pinnacle > promedio > Bet365
    ("PSCH", "PSCD", "PSCA"), ("AvgCH", "AvgCD", "AvgCA"),
    ("PSH", "PSD", "PSA"), ("AvgH", "AvgD", "AvgA"),
    ("B365CH", "B365CD", "B365CA"), ("B365H", "B365D", "B365A"),
]
# Cuotas previas al cierre (football-data las toma el viernes de la jornada): lo más
# parecido a la cuota disponible cuando se publica el pronóstico. Solo ligas principales.
OPEN_PRIORITY = [("PSH", "PSD", "PSA"), ("AvgH", "AvgD", "AvgA"), ("B365H", "B365D", "B365A")]
# Más/menos 2.5 goles (solo ligas principales; en fixtures.csv solo existen las previas al cierre)
OU_PRIORITY = [("PC>2.5", "PC<2.5"), ("AvgC>2.5", "AvgC<2.5"), ("B365C>2.5", "B365C<2.5"),
               ("P>2.5", "P<2.5"), ("Avg>2.5", "Avg<2.5"), ("B365>2.5", "B365<2.5")]
OU_OPEN_PRIORITY = [("P>2.5", "P<2.5"), ("Avg>2.5", "Avg<2.5"), ("B365>2.5", "B365<2.5")]


def _first_pair(df: pd.DataFrame, groups: list[tuple[str, str]]):
    """Como _first_available, para pares de cuotas (más / menos)."""
    nan = pd.Series(np.nan, index=df.index)
    o, u = nan.copy(), nan.copy()
    for a, b in groups:
        if not {a, b} <= set(df.columns):
            continue
        x, y = pd.to_numeric(df[a], errors="coerce"), pd.to_numeric(df[b], errors="coerce")
        fill = o.isna() & (x > 1) & (y > 1)
        o, u = o.where(~fill, x), u.where(~fill, y)
    return o, u


def p_over_mercado(o, u) -> float:
    """Probabilidad sin margen de más 2.5 (normalización proporcional; con dos resultados es casi igual a Shin)."""
    try:
        o, u = float(o), float(u)
    except (TypeError, ValueError):
        return np.nan
    if not (o > 1 and u > 1):
        return np.nan
    return (1 / o) / (1 / o + 1 / u)


def normalize(df: pd.DataFrame, league: str, season: str | None = None) -> pd.DataFrame:
    """Convierte un CSV de football-data (formato principal o extra) al formato común."""
    cols = set(df.columns)
    if {"HomeTeam", "AwayTeam", "FTHG", "FTAG"} <= cols:
        home, away, hg, ag = "HomeTeam", "AwayTeam", "FTHG", "FTAG"
    elif {"Home", "Away", "HG", "AG"} <= cols:
        home, away, hg, ag = "Home", "Away", "HG", "AG"
    else:
        raise ValueError(f"Columnas no reconocidas: {sorted(cols)[:15]}")
    out = pd.DataFrame({
        "date": _parse_dates(df["Date"].astype(str)),
        "home": df[home].astype(str).str.strip(),
        "away": df[away].astype(str).str.strip(),
        "hg": pd.to_numeric(df[hg], errors="coerce"),
        "ag": pd.to_numeric(df[ag], errors="coerce"),
    })
    if season is not None:
        out["season"] = season
    elif "Season" in cols:
        out["season"] = df["Season"].astype(str)
    else:
        out["season"] = ""
    out["league"] = league.upper()
    out["odds_h"], out["odds_d"], out["odds_a"] = _first_available(df, ODDS_PRIORITY)
    out["open_h"], out["open_d"], out["open_a"] = _first_available(df, OPEN_PRIORITY)
    out["ou_o"], out["ou_u"] = _first_pair(df, OU_PRIORITY)
    out["ou_open_o"], out["ou_open_u"] = _first_pair(df, OU_OPEN_PRIORITY)
    for src, dst in STAT_COLS.items():
        out[dst] = pd.to_numeric(df[src], errors="coerce") if src in cols else np.nan
    # árbitro: solo Inglaterra y Escocia en football-data (también en fixtures.csv)
    out["referee"] = df["Referee"].astype(str).str.strip().replace({"nan": np.nan, "": np.nan}) \
        if "Referee" in cols else np.nan
    out = out.dropna(subset=["date", "home", "away"])
    out = out[(out["home"] != "nan") & (out["away"] != "nan")]
    return out.sort_values("date").reset_index(drop=True)


def fetch_league(league: str, n_seasons: int = 3) -> pd.DataFrame:
    """Descarga y normaliza las últimas n temporadas de una liga."""
    code = league.upper()
    frames = []
    if code in EXTRA_LEAGUES:
        raw = _download(f"{BASE}/new/{code}.csv")
        df = normalize(_read_csv_bytes(raw), code)
        seasons = sorted(df["season"].unique())[-n_seasons:]
        frames.append(df[df["season"].isin(seasons)])
    else:
        if code not in MAIN_LEAGUES:
            print(f"Aviso: {code} no está en la lista conocida; intento como liga principal.",
                  file=sys.stderr)
        for s in season_codes(n_seasons):
            url = f"{BASE}/mmz4281/{s}/{code}.csv"
            try:
                raw = _download(url)
            except Exception as e:  # temporada aún no publicada, etc.
                print(f"  (sin datos para {s}: {e})", file=sys.stderr)
                continue
            frames.append(normalize(_read_csv_bytes(raw), code, s))
    if not frames:
        raise RuntimeError(f"No se pudo descargar ninguna temporada de {code}")
    return pd.concat(frames, ignore_index=True).sort_values("date").reset_index(drop=True)


def fetch_fixtures(league: str) -> pd.DataFrame:
    """Próximos partidos publicados por football-data (fixtures.csv / new_league_fixtures.csv)."""
    code = league.upper()
    url = f"{BASE}/new_league_fixtures.csv" if code in EXTRA_LEAGUES else f"{BASE}/fixtures.csv"
    df = _read_csv_bytes(_download(url))
    if "Div" in df.columns:
        df = df[df["Div"] == code]
    elif "Country" in df.columns:
        country = league_name(code).split(" - ")[0]
        country_en = {"México": "Mexico", "Estados Unidos": "USA", "Brasil": "Brazil",
                      "Japón": "Japan", "Suiza": "Switzerland", "Dinamarca": "Denmark",
                      "Noruega": "Norway", "Suecia": "Sweden", "Finlandia": "Finland",
                      "Irlanda": "Ireland", "Polonia": "Poland", "Rumania": "Romania",
                      "Rusia": "Russia"}.get(country, country)
        df = df[df["Country"].astype(str).str.lower() == country_en.lower()]
    if df.empty:
        return pd.DataFrame(columns=["date", "home", "away", "odds_h", "odds_d", "odds_a"])
    df = df.copy()
    for c in ("FTHG", "FTAG", "HG", "AG"):
        if c not in df.columns:
            df[c] = np.nan
    return normalize(df, code)


def data_path(league: str) -> Path:
    return DATA_DIR / f"{league.upper()}.csv"


def load_league(league: str) -> pd.DataFrame:
    p = data_path(league)
    if not p.exists():
        sys.exit(f"No hay datos para {league}. Ejecuta primero: "
                 f"python scripts/fetch_data.py --league {league}")
    df = pd.read_csv(p, parse_dates=["date"])
    df["season"] = df["season"].astype(str)
    for c in [*STAT_COLS.values(), "open_h", "open_d", "open_a", "referee"]:  # CSV de versiones anteriores
        if c not in df.columns:
            df[c] = np.nan
    df["referee"] = df["referee"].astype(object)
    return sin_ceros_falsos(df)


# ESPN devuelve a veces todas las estadísticas en 0 cuando no las tiene (oct-2026: 67 partidos en
# Brasil, 57 en Liga MX, 40 en Europa). Tiros a puerta y córners en 0 para ambos equipos no
# ocurre en un partido real: se tratan como faltantes. Amarillas y medio tiempo vienen de la
# lista de eventos y no se tocan.
_STAT_PLACEHOLDER = ["h_shots", "a_shots", "h_sot", "a_sot", "h_corners", "a_corners", "h_fouls", "a_fouls"]


def sin_ceros_falsos(df: pd.DataFrame) -> pd.DataFrame:
    falso = (df[["h_sot", "a_sot", "h_corners", "a_corners"]] == 0).all(axis=1)
    if falso.any():
        df.loc[falso, [c for c in _STAT_PLACEHOLDER if c in df]] = np.nan
    return df


def has_stats(df: pd.DataFrame, cols=("h_sot", "a_sot"), min_cov: float = 0.6) -> bool:
    """True si al menos min_cov de los partidos jugados tienen esas estadísticas."""
    return len(df) > 0 and all(c in df for c in cols) and df[list(cols)].notna().all(axis=1).mean() >= min_cov


def played(df: pd.DataFrame) -> pd.DataFrame:
    return df.dropna(subset=["hg", "ag"]).copy()


def match_team(name: str, teams) -> str:
    """Devuelve el nombre de equipo más parecido (tolera acentos, abreviaturas y errores)."""
    teams = sorted(set(teams))
    low = {t.lower(): t for t in teams}
    q = name.strip().lower()
    if q in low:
        return low[q]
    contains = [t for t in teams if q in t.lower() or t.lower() in q]
    if len(contains) == 1:
        return contains[0]
    best = difflib.get_close_matches(q, list(low), n=3, cutoff=0.45)
    if best:
        return low[best[0]]
    sys.exit(f"Equipo '{name}' no encontrado. Equipos disponibles:\n  " + "\n  ".join(teams))
