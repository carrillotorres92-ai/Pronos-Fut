"""Estadísticas de partido desde la API pública (no oficial) de ESPN para las ligas
"extra" de football-data, que solo traen resultado y cuotas.

Del marcador diario de ESPN salen, por partido: tiros, tiros a puerta, córners, faltas,
tarjetas amarillas y el minuto de cada gol (con lo que se calculan los goles al descanso). Se cruzan con los
partidos de football-data por fecha (±1 día), marcador y parecido de nombres.

Caché: futbol_data/espn_cache/<slug>/<AAAAMMDD>.json (las fechas con más de 3 días no
se vuelven a descargar).
"""
from __future__ import annotations

import difflib
import json
import re
import sys
import unicodedata
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

ESPN_SLUGS = {
    "MEX": "mex.1", "USA": "usa.1", "BRA": "bra.1", "ARG": "arg.1", "JPN": "jpn.1",
    "CHN": "chn.1", "AUT": "aut.1", "SWZ": "sui.1", "DNK": "den.1", "NOR": "nor.1",
    "SWE": "swe.1", "FIN": "fin.1", "IRL": "irl.1", "ROU": "rou.1", "RUS": "rus.1",
}
# Ligas principales: football-data ya trae las estadísticas; ESPN solo se usa para el
# calendario de próximos partidos cuando football-data aún no lo publica.
MAIN_SLUGS = {
    "E0": "eng.1", "E1": "eng.2", "E2": "eng.3", "E3": "eng.4", "SC0": "sco.1", "D1": "ger.1",
    "D2": "ger.2", "SP1": "esp.1", "SP2": "esp.2", "I1": "ita.1", "I2": "ita.2", "F1": "fra.1",
    "F2": "fra.2", "N1": "ned.1", "B1": "bel.1", "P1": "por.1", "T1": "tur.1", "G1": "gre.1",
}
# Competiciones que no están en football-data: todo (resultados y estadísticas) sale de ESPN.
ESPN_ONLY = {"SAU": "ksa.1", "UCL": "uefa.champions", "UEL": "uefa.europa", "UECL": "uefa.europa.conf"}
SLUGS = {**ESPN_SLUGS, **MAIN_SLUGS, **ESPN_ONLY}
YEAR_URL = "https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard?dates={y}&limit=1000"
URL = "https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard?dates={d}"
STATS = ("h_shots", "a_shots", "h_sot", "a_sot", "h_corners", "a_corners", "hthg", "htag",
         "h_fouls", "a_fouls", "h_yellow", "a_yellow")
CORE = ("h_sot", "a_sot", "h_corners", "a_corners", "h_fouls", "a_fouls")  # si falta alguna, se consulta ESPN
CACHE_VER = "v2"  # subir al cambiar lo que se extrae de cada partido (invalida la caché)

_STOP = {"club", "fc", "cf", "de", "del", "la", "cd", "sc", "ac", "atl", "atletico", "deportivo",
         "the", "and", "united", "city"}


def _norm(name: str) -> str:
    s = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower()
    toks = [t for t in re.split(r"[^a-z0-9]+", s) if t and t not in _STOP]
    return " ".join(sorted(toks))


def _sim(a: str, b: str) -> float:
    na, nb = _norm(a), _norm(b)
    ta, tb = set(na.split()), set(nb.split())
    jac = len(ta & tb) / max(len(ta | tb), 1)
    return max(jac, difflib.SequenceMatcher(None, na, nb).ratio())


def _get_day(slug: str, day: datetime, cache_dir) -> list:
    d = day.strftime("%Y%m%d")
    path = cache_dir / f"{d}.{CACHE_VER}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    req = urllib.request.Request(URL.format(slug=slug, d=d),
                                 headers={"User-Agent": "Mozilla/5.0 futbol-predictor"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            events = json.loads(r.read()).get("events", [])
    except Exception:
        return []
    rows = [x for x in (_parse_event(e) for e in events) if x]
    if day < datetime.now() - timedelta(days=3):
        path.write_text(json.dumps(rows), encoding="utf-8")
    return rows


def _minute(clock: str) -> int | None:
    m = re.match(r"\s*(\d+)", clock or "")
    return int(m.group(1)) if m else None


def _parse_event(e: dict) -> dict | None:
    try:
        c = e["competitions"][0]
        if not c["status"]["type"].get("completed"):
            return None
        side = {t["homeAway"]: t for t in c["competitors"]}
        h, a = side["home"], side["away"]
        st = lambda t, k: next((float(s["displayValue"]) for s in t.get("statistics", [])
                                if s.get("name") == k and s.get("displayValue") not in (None, "")), np.nan)
        row = {"date": e["date"][:10], "home": h["team"]["displayName"], "away": a["team"]["displayName"],
               "hg": int(h["score"]), "ag": int(a["score"]),
               "h_shots": st(h, "totalShots"), "a_shots": st(a, "totalShots"),
               "h_sot": st(h, "shotsOnTarget"), "a_sot": st(a, "shotsOnTarget"),
               "h_corners": st(h, "wonCorners"), "a_corners": st(a, "wonCorners"),
               "h_fouls": st(h, "foulsCommitted"), "a_fouls": st(a, "foulsCommitted"),
               "hthg": np.nan, "htag": np.nan}
        details = c.get("details", [])
        yel = lambda tid: float(sum(1 for d in details if d.get("team", {}).get("id") == tid
                                    and "yellow" in str(d.get("type", {}).get("text", "")).lower()))
        # sin lista de eventos no se puede distinguir "0 amarillas" de "sin datos"
        row["h_yellow"] = yel(h["team"]["id"]) if details else np.nan
        row["a_yellow"] = yel(a["team"]["id"]) if details else np.nan
        row.update(_half_time(details, h["team"]["id"], a["team"]["id"], row["hg"], row["ag"]))
        return row
    except (KeyError, IndexError, ValueError, TypeError):
        return None


def _half_time(details, hid, aid, hg, ag) -> dict:
    """Goles al descanso a partir de los minutos de gol. Se valida contra el marcador final
    probando las dos convenciones posibles de ESPN para autogoles; si nada cuadra, NaN."""
    goals = [(d.get("team", {}).get("id"), bool(d.get("ownGoal")), _minute(d.get("clock", {}).get("displayValue")))
             for d in details if d.get("scoringPlay")]
    if any(m is None or m > 90 + 15 for _, _, m in goals):
        return {}
    for flip_own in (False, True):
        cnt = {"h": [0, 0], "a": [0, 0]}
        for tid, own, m in goals:
            s = "h" if tid == hid else "a" if tid == aid else None
            if s is None:
                break
            if own and flip_own:
                s = "a" if s == "h" else "h"
            cnt[s][0 if m <= 45 else 1] += 1
        else:
            if sum(cnt["h"]) == hg and sum(cnt["a"]) == ag:
                return {"hthg": float(cnt["h"][0]), "htag": float(cnt["a"][0])}
    return {}


def espn_matches(league: str, dates, cache_root) -> pd.DataFrame:
    slug = SLUGS[league.upper()]
    cache = cache_root / "espn_cache" / slug
    cache.mkdir(parents=True, exist_ok=True)
    # ESPN agrupa por fecha local de EE. UU. y football-data suele usar la UTC: los partidos
    # nocturnos de América aparecen en ESPN el día anterior.
    days = sorted({pd.Timestamp(d).to_pydatetime() + timedelta(days=k) for d in dates for k in (-1, 0, 1)})
    with ThreadPoolExecutor(8) as ex:
        chunks = list(ex.map(lambda d: _get_day(slug, d, cache), days))
    rows = [r for ch in chunks for r in ch]
    out = pd.DataFrame(rows, columns=["date", "home", "away", "hg", "ag", *STATS])
    out["date"] = pd.to_datetime(out["date"])
    return out.drop_duplicates(subset=["date", "home", "away"]).reset_index(drop=True)


def _fd_namer(league: str, teams, cache_root, to_fd: dict | None = None):
    """Función nombre ESPN → nombre football-data. Usa el mapa que guarda enrich() /
    learn_names() (o `to_fd`); si falta un nombre, el más parecido de `teams`, o el de ESPN."""
    names_file = cache_root / "espn_cache" / SLUGS[league.upper()] / "names.json"
    if to_fd is None:
        to_fd = {v: k for k, v in json.loads(names_file.read_text(encoding="utf-8")).items()} \
            if names_file.exists() else {}
    teams = sorted(set(teams))

    def fd_name(es):
        if es in to_fd:
            return to_fd[es]
        if es in teams:
            return es
        best = max(teams, key=lambda t: _sim(t, es), default=None)
        return best if best is not None and _sim(best, es) >= 0.6 else es
    return fd_name


def recent_results(df: pd.DataFrame, league: str, cache_root, max_days: int = 21) -> pd.DataFrame:
    """Añade a df los resultados que ESPN ya tiene y football-data todavía no (football-data
    publica la jornada con 1–4 días de retraso). Sin cuotas; al publicarlos football-data,
    la siguiente descarga los reemplaza. Devuelve df con las filas nuevas al final."""
    p = df.dropna(subset=["hg", "ag"])
    if p.empty:
        return df
    start = p["date"].max() + timedelta(days=1)
    end = pd.Timestamp(datetime.now().date())
    if start > end or (end - start).days > max_days:
        return df
    fd_name = _fd_namer(league, set(p.home) | set(p.away), cache_root)
    new = espn_matches(league, pd.date_range(start, end), cache_root)
    new = new[(new.date >= start - timedelta(days=1)) & (new.date <= end)]
    if new.empty:
        return df
    new = new.assign(home=new.home.map(fd_name), away=new.away.map(fd_name))
    known = set(p.home) | set(p.away)
    new = new[new.home.isin(known) & new.away.isin(known)]     # otro torneo o nombre sin mapear
    done = p[p.date >= start - timedelta(days=4)][["home", "away"]]
    new = new.merge(done.assign(_x=1), on=["home", "away"], how="left")
    new = new[new._x.isna()].drop(columns="_x")
    if new.empty:
        return df
    new = new.assign(season=p.sort_values("date")["season"].iloc[-1], league=p["league"].iloc[-1],
                     odds_h=np.nan, odds_d=np.nan, odds_a=np.nan)
    df = df[~(df.hg.isna() & df.set_index(["home", "away"]).index.isin(list(zip(new.home, new.away))))]
    return pd.concat([df, new[[c for c in new.columns if c in df.columns]]], ignore_index=True) \
        .sort_values("date").reset_index(drop=True)


LOCAL_TZ = datetime.now().astimezone().tzinfo  # zona horaria del equipo donde corre (la del usuario)


def schedule(league: str, teams, cache_root, days: int = 14, to_fd: dict | None = None) -> pd.DataFrame:
    """Calendario de ESPN de ayer a `days` días, con los nombres de football-data: fecha y hora
    de inicio en la zona horaria local (ESPN da UTC; football-data, la fecha del Reino Unido,
    así que un partido nocturno de América aparece con la fecha del día siguiente) y estado
    ("pre" = no ha empezado, "in" = en juego, "post" = terminado)."""
    slug = SLUGS[league.upper()]
    fd_name = _fd_namer(league, teams, cache_root, to_fd)
    rows = []
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    for k in range(-1, days + 1):
        d = (today + timedelta(days=k)).strftime("%Y%m%d")
        req = urllib.request.Request(URL.format(slug=slug, d=d),
                                     headers={"User-Agent": "Mozilla/5.0 futbol-predictor"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                events = json.loads(r.read()).get("events", [])
        except Exception:
            continue
        for e in events:
            try:
                c = e["competitions"][0]
                side = {t["homeAway"]: t["team"]["displayName"] for t in c["competitors"]}
                ko = pd.Timestamp(e["date"]).tz_convert(LOCAL_TZ)
                rows.append({"date": ko.tz_localize(None).normalize(), "hora": ko.strftime("%H:%M"),
                             "home": fd_name(side["home"]), "away": fd_name(side["away"]),
                             "estado": c["status"]["type"].get("state", "pre")})
            except (KeyError, IndexError, ValueError):
                continue
    out = pd.DataFrame(rows, columns=["date", "hora", "home", "away", "estado"])
    return out.drop_duplicates(subset=["home", "away", "date"]).sort_values("date").reset_index(drop=True)


def upcoming(league: str, teams, cache_root, days: int = 14, to_fd: dict | None = None) -> pd.DataFrame:
    """Próximos partidos (no empezados) de ESPN con los nombres de football-data."""
    s = schedule(league, teams, cache_root, days, to_fd)
    return s[s.estado == "pre"][["date", "hora", "home", "away"]].reset_index(drop=True)


def apply_kickoffs(fx: pd.DataFrame, sched: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Pone a cada próximo partido la fecha y hora local de ESPN (mismo local y visitante,
    ±2 días) y quita los que ya empezaron. Devuelve (fx, cuántos se quitaron)."""
    if fx.empty or sched.empty:
        return fx, 0
    fx = fx.copy().reset_index(drop=True)
    fx["date"] = pd.to_datetime(fx["date"])
    if "hora" not in fx:
        fx["hora"] = None
    drop = []
    for i, r in fx.iterrows():
        m = sched[(sched.home == r.home) & (sched.away == r.away)]
        m = m[(m.date - r.date).abs() <= pd.Timedelta(days=2)]
        if m.empty:
            continue
        k = m.iloc[(m.date - r.date).abs().argmin()]
        if k.estado != "pre":
            drop.append(i)
        fx.at[i, "date"], fx.at[i, "hora"] = k.date, k.hora
    return fx.drop(index=drop).reset_index(drop=True), len(drop)


def euro_season(d) -> str:
    """Temporada europea (julio–junio) de una fecha, en el formato de football-data: '2526'."""
    d = pd.Timestamp(d)
    y = d.year if d.month >= 7 else d.year - 1
    return f"{y % 100:02d}{(y + 1) % 100:02d}"


def _get_year(slug: str, year: int, cache_dir) -> list:
    """Todos los partidos terminados de un año natural (una consulta). Los años pasados se
    guardan en caché; el año en curso se vuelve a pedir si la caché tiene más de 12 horas."""
    path = cache_dir / f"y{year}.{CACHE_VER}.json"
    now = datetime.now()
    if path.exists() and (year < now.year or now.timestamp() - path.stat().st_mtime < 12 * 3600):
        return json.loads(path.read_text(encoding="utf-8"))
    req = urllib.request.Request(YEAR_URL.format(slug=slug, y=year),
                                 headers={"User-Agent": "Mozilla/5.0 futbol-predictor"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            events = json.loads(r.read()).get("events", [])
    except Exception as e:
        print(f"  (ESPN {slug} {year}: {e})", file=sys.stderr)
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows = [x for x in (_parse_event(e) for e in events) if x]
    path.write_text(json.dumps(rows), encoding="utf-8")
    return rows


def fetch_espn_league(league: str, n_seasons: int, cache_root) -> pd.DataFrame:
    """Una competición completa desde ESPN, en el formato normalizado de fd_common."""
    code = league.upper()
    slug = SLUGS[code]
    cache = cache_root / "espn_cache" / slug
    cache.mkdir(parents=True, exist_ok=True)
    now = datetime.now()
    rows = [r for y in range(now.year - n_seasons, now.year + 1) for r in _get_year(slug, y, cache)]
    df = pd.DataFrame(rows, columns=["date", "home", "away", "hg", "ag", *STATS])
    if df.empty:
        raise RuntimeError(f"ESPN no devolvió partidos de {code}")
    df["date"] = pd.to_datetime(df["date"])
    df = df.drop_duplicates(subset=["date", "home", "away"])
    df["season"] = df["date"].map(euro_season)
    keep = sorted(df["season"].unique())[-n_seasons:]
    df = df[df["season"].isin(keep)].copy()
    df["league"] = code
    for c in ("odds_h", "odds_d", "odds_a"):
        df[c] = np.nan
    cols = ["date", "home", "away", "hg", "ag", "season", "league", "odds_h", "odds_d", "odds_a", *STATS]
    return df[cols].sort_values("date").reset_index(drop=True)


def names_to_fd(codes, cache_root) -> dict:
    """Mapa nombre ESPN → nombre football-data, unido de los names.json de varias ligas."""
    out = {}
    for code in codes:
        f = cache_root / "espn_cache" / SLUGS[code] / "names.json"
        if f.exists():
            for fd_name, es_name in json.loads(f.read_text(encoding="utf-8")).items():
                out.setdefault(es_name, fd_name)
    return out


def _match_names(df, idx, ev, code, cache_root):
    """1ª pasada de cruce (misma fecha ±1, mismo marcador, nombres parecidos) y mapa de
    nombres football-data → ESPN por mayoría (≥3 coincidencias), guardado en names.json."""
    name_votes: dict[tuple[str, str], int] = {}
    matched: dict[int, int] = {}
    for i in idx:
        r = df.loc[i]
        c = ev[((ev.date - r.date).dt.days.abs() <= 1) & (ev.hg == r.hg) & (ev.ag == r.ag)]
        if c.empty:
            continue
        score = c.apply(lambda e: _sim(r.home, e.home) + _sim(r.away, e.away), axis=1)
        j = score.idxmax()
        if score[j] >= 0.9:
            matched[i] = j
            for fd_name, es_name in ((r.home, ev.at[j, "home"]), (r.away, ev.at[j, "away"])):
                name_votes[(fd_name, es_name)] = name_votes.get((fd_name, es_name), 0) + 1
    best: dict[str, tuple[str, int]] = {}
    for (fd_name, es_name), v in name_votes.items():
        if v > best.get(fd_name, ("", 0))[1]:
            best[fd_name] = (es_name, v)
    nmap = {k: v[0] for k, v in best.items() if v[1] >= 3}
    names_file = cache_root / "espn_cache" / SLUGS[code] / "names.json"
    names_file.parent.mkdir(parents=True, exist_ok=True)
    old = json.loads(names_file.read_text(encoding="utf-8")) if names_file.exists() else {}
    names_file.write_text(json.dumps({**old, **nmap}, ensure_ascii=False, indent=1), encoding="utf-8")
    return matched, nmap


def learn_names(df: pd.DataFrame, league: str, cache_root, n_dates: int = 40) -> int:
    """Aprende los nombres ESPN de los equipos cruzando los últimos resultados (para ligas
    cuyas estadísticas ya vienen de football-data y solo se usa ESPN para el calendario)."""
    code = league.upper()
    p = df[df["hg"].notna()]
    dates = p["date"].dt.normalize().drop_duplicates().sort_values().iloc[-n_dates:]
    ev = espn_matches(code, dates, cache_root)
    if ev.empty:
        return 0
    recent = p[p["date"].dt.normalize().isin(dates)]
    return len(_match_names(p, recent.index, ev, code, cache_root)[1])


def enrich(df: pd.DataFrame, league: str, cache_root) -> tuple[pd.DataFrame, float]:
    """Completa STATS en df (formato normalizado) con datos de ESPN. Devuelve (df, cobertura)."""
    code = league.upper()
    played = df["hg"].notna()
    if code not in ESPN_SLUGS or not played.any():
        return df, 0.0
    for col in STATS:
        if col not in df:
            df[col] = np.nan
    need = played & df[list(CORE)].isna().any(axis=1)
    if not need.any():
        return df, 1.0
    ev = espn_matches(code, df.loc[need, "date"].dt.normalize().unique(), cache_root)
    if ev.empty:
        print("  (ESPN no devolvió partidos; se sigue sin estadísticas)", file=sys.stderr)
        return df, 0.0

    df = df.copy()
    matched, nmap = _match_names(df, df.index[need], ev, code, cache_root)
    for i in df.index[need]:
        if i in matched:
            continue
        r = df.loc[i]
        if r.home not in nmap or r.away not in nmap:
            continue
        c = ev[((ev.date - r.date).dt.days.abs() <= 1) & (ev.home == nmap[r.home]) & (ev.away == nmap[r.away])
               & (ev.hg == r.hg) & (ev.ag == r.ag)]
        if len(c) == 1:
            matched[i] = c.index[0]
    for i, j in matched.items():
        for col in STATS:
            if pd.isna(df.at[i, col]):
                df.at[i, col] = ev.at[j, col]
    cov = df.loc[played, ["h_sot", "a_sot"]].notna().all(axis=1).mean()
    return df, float(cov)
