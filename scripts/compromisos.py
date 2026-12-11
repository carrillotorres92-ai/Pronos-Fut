#!/usr/bin/env python3
"""Siguiente partido fuera de la liga de cada equipo (Champions, Europa League, copas…).

Para cada pronóstico añade, por equipo, el primer partido de otra competición en los 7 días
posteriores, según el calendario de ESPN: competición, rival, si es de local, fecha y días de
diferencia. Es contexto para pensar en rotaciones ante un partido más importante; no cambia las
probabilidades (ver SKILL.md, "Siguiente partido fuera de la liga").

Campos que agrega a cada fila de partidos.json (lado = local / visita):
    sig_<lado>          texto: "Champions League vs PSG (local), mar 3 nov"
    sig_<lado>_dias     días entre este partido y el siguiente
    sig_<lado>_tipo     "internacional" (copas continentales) o "copa" (copa nacional)

    python scripts/compromisos.py   (prueba: imprime los compromisos de datos/dashboard/partidos.json)
"""
from __future__ import annotations

import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import pandas as pd

from espn import LOCAL_TZ, SLUGS, URL, _sim
from fd_common import DATA_DIR

VENTANA = 7  # días después del partido en los que se busca el siguiente compromiso
# competición ESPN → (nombre en español, tipo, liga del dashboard que ya la pronostica)
COMPETICIONES = {
    "uefa.champions": ("Champions League", "internacional", "Champions League"),
    "uefa.europa": ("Europa League", "internacional", "Europa League"),
    "uefa.europa.conf": ("Conference League", "internacional", "Conference League"),
    "conmebol.libertadores": ("Copa Libertadores", "internacional", None),
    "conmebol.sudamericana": ("Copa Sudamericana", "internacional", None),
    "concacaf.champions": ("Copa de Campeones Concacaf", "internacional", None),
    "concacaf.leagues.cup": ("Leagues Cup", "internacional", None),
    "afc.champions": ("Champions de Asia", "internacional", None),
    "esp.copa_del_rey": ("Copa del Rey", "copa", "Copa del Rey"),
    "eng.league_cup": ("Carabao Cup", "copa", "Carabao Cup"),
    "eng.fa": ("FA Cup", "copa", None),
    "ita.coppa_italia": ("Coppa Italia", "copa", None),
    "ger.dfb_pokal": ("Copa de Alemania", "copa", None),
    "fra.coupe_de_france": ("Copa de Francia", "copa", None),
    "por.taca.portugal": ("Copa de Portugal", "copa", None),
    "ned.cup": ("Copa de Países Bajos", "copa", None),
    "bra.copa_do_brazil": ("Copa de Brasil", "copa", None),
    "arg.copa": ("Copa Argentina", "copa", None),
    "usa.open": ("US Open Cup", "copa", None),
    "ksa.kings.cup": ("Copa del Rey de Arabia", "copa", None),
}
# ligas del dashboard cuyos equipos pueden jugar cada competición (evita confundir, p. ej., Porto con un club asiático)
EUROPA = {"LaLiga", "Premier League", "Serie A", "Bundesliga", "Ligue 1", "Eredivisie", "Primeira Liga",
          "Champions League", "Europa League", "Conference League", "Copa del Rey", "Carabao Cup",
          "Superliga de Turquía", "Bundesliga de Austria", "Primera División de Bélgica", "2. Bundesliga", "Eliteserien", "Segunda División", "Eerste Divisie"}
REGION = {"uefa": EUROPA, "conmebol": {"Brasileirão", "Liga Profesional Argentina"},
          "concacaf": {"Liga MX", "MLS"}, "afc": {"Saudi Pro League"},
          "esp": {"LaLiga", "Segunda División", "Copa del Rey", "Champions League"}, "eng": {"Premier League", "Carabao Cup", "Champions League"},
          "ita": {"Serie A", "Champions League"}, "ger": {"Bundesliga", "2. Bundesliga", "Champions League"}, "fra": {"Ligue 1", "Champions League"},
          "por": {"Primeira Liga", "Champions League"}, "ned": {"Eredivisie", "Eerste Divisie", "Champions League"}, "bra": {"Brasileirão"},
          "arg": {"Liga Profesional Argentina"}, "usa": {"MLS"}, "ksa": {"Saudi Pro League"},
          "tur": {"Superliga de Turquía", "Champions League"}, "aut": {"Bundesliga de Austria", "Champions League"},
          "bel": {"Primera División de Bélgica", "Champions League"},
          "nor": {"Eliteserien", "Champions League"}}


# En los partidos de copa, el siguiente partido de LIGA de cada equipo (contexto de prioridad; 8-nov-2026).
# No cambia las probabilidades: en 3,058 partidos de copa entre clubes (2023–2026) los equipos con liga a ≤3 días
# rindieron igual o algo mejor que lo esperado por el modelo (+0.07 puntos, z 1.8); ver SKILL.md.
LIGAS_ESPN = {
    "esp.1": "LaLiga", "esp.2": "Segunda División", "eng.1": "Premier League", "eng.2": "Championship", "eng.3": "League One",
    "eng.4": "League Two", "ita.1": "Serie A", "ger.1": "Bundesliga", "fra.1": "Ligue 1", "ned.1": "Eredivisie",
    "por.1": "Primeira Liga", "bel.1": "Primera División de Bélgica", "sco.1": "Liga de Escocia", "tur.1": "Superliga de Turquía",
    "aut.1": "Bundesliga de Austria", "ger.2": "2. Bundesliga", "nor.1": "Eliteserien", "ned.2": "Eerste Divisie",
}
_EUROPA_LIGAS = {"esp.1", "eng.1", "ita.1", "ger.1", "fra.1", "ned.1", "por.1", "bel.1", "sco.1", "tur.1", "aut.1", "nor.1"}
LIGAS_DE_COPA = {"Copa del Rey": {"esp.1", "esp.2"}, "Carabao Cup": {"eng.1", "eng.2", "eng.3", "eng.4"},
                 "Champions League": _EUROPA_LIGAS, "Europa League": _EUROPA_LIGAS, "Conference League": _EUROPA_LIGAS}


def region(slug: str) -> set:
    return REGION.get(slug.split(".")[0], set())


HEADERS = {"User-Agent": "Mozilla/5.0 futbol-predictor"}
_DIAS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
_MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def _dia(slug: str, d: str) -> list[dict]:
    try:
        req = urllib.request.Request(URL.format(slug=slug, d=d), headers=HEADERS)
        with urllib.request.urlopen(req, timeout=30) as r:
            events = json.loads(r.read()).get("events", [])
    except Exception:
        return []
    out = []
    for e in events:
        try:
            c = e["competitions"][0]
            if c["status"]["type"].get("state") != "pre":
                continue
            side = {t["homeAway"]: t["team"]["displayName"] for t in c["competitors"]}
            ko = pd.Timestamp(e["date"]).tz_convert(LOCAL_TZ).tz_localize(None)
            out.append({"slug": slug, "fecha": ko.normalize(), "home": side["home"], "away": side["away"]})
        except (KeyError, IndexError, ValueError):
            continue
    return out


def calendario(desde: pd.Timestamp, hasta: pd.Timestamp, slugs=None) -> pd.DataFrame:
    """Partidos aún no jugados de todas las COMPETICIONES (o de `slugs`) entre dos fechas."""
    tareas = [(s, d.strftime("%Y%m%d")) for s in (slugs or COMPETICIONES) for d in pd.date_range(desde, hasta)]
    with ThreadPoolExecutor(8) as ex:
        filas = [x for xs in ex.map(lambda t: _dia(*t), tareas) for x in xs]
    return pd.DataFrame(filas, columns=["slug", "fecha", "home", "away"]).drop_duplicates()


def _alias() -> dict:
    """Nombre ESPN → nombre del dashboard, desde los mapas aprendidos de todas las ligas."""
    from dashboard_export import NOMBRES
    out = {}
    for code, slug in SLUGS.items():
        f = DATA_DIR / "espn_cache" / slug / "names.json"
        if f.exists():
            for fd, es in json.loads(f.read_text(encoding="utf-8")).items():
                out.setdefault(es, NOMBRES.get(fd, fd))
    return out


def _fecha_txt(d: pd.Timestamp) -> str:
    return f"{_DIAS[d.weekday()]} {d.day} {_MESES[d.month - 1]}"


def anotar(partidos: list[dict]) -> int:
    """Agrega sig_* a cada fila; devuelve cuántos equipos tienen un compromiso en la ventana."""
    if not partidos:
        return 0
    fechas = pd.to_datetime([p["fecha"] for p in partidos])
    cal = calendario(fechas.min() + timedelta(days=1), fechas.max() + timedelta(days=VENTANA))
    equipos = sorted({p[k] for p in partidos for k in ("local", "visitante")})
    alias = _alias()

    def nombre(es: str) -> str | None:
        if es in alias and alias[es] in equipos:
            return alias[es]
        if es in equipos:
            return es
        best = max(equipos, key=lambda t: _sim(t, es))
        return best if _sim(best, es) >= 0.8 else None

    if not cal.empty:
        cal["h"], cal["a"] = cal.home.map(nombre), cal.away.map(nombre)
    n = 0
    for p in partidos:
        f0 = pd.Timestamp(p["fecha"])
        for lado, eq in (("local", p["local"]), ("visita", p["visitante"])):
            p[f"sig_{lado}"], p[f"sig_{lado}_dias"], p[f"sig_{lado}_tipo"] = None, None, None
            if cal.empty:
                continue
            m = cal[((cal.h == eq) | (cal.a == eq)) & (cal.fecha > f0) & (cal.fecha <= f0 + timedelta(days=VENTANA))]
            m = m[[COMPETICIONES[s][2] != p["liga"] and p["liga"] in region(s) for s in m.slug]]
            if m.empty:
                continue
            k = m.sort_values("fecha").iloc[0]
            comp, tipo, _ = COMPETICIONES[k.slug]
            casa = k.h == eq
            rival = k.a if casa else k.h
            rival = rival if isinstance(rival, str) else (k.away if casa else k.home)
            p[f"sig_{lado}"] = f"{comp} vs {rival} ({'local' if casa else 'visita'}), {_fecha_txt(k.fecha)}"
            p[f"sig_{lado}_dias"] = int((k.fecha - f0).days)
            p[f"sig_{lado}_tipo"] = tipo
            n += 1
    # copas: siguiente partido de liga de cada equipo
    copas = [p for p in partidos if p["liga"] in LIGAS_DE_COPA]
    if copas:
        fc = pd.to_datetime([p["fecha"] for p in copas])
        slugs = sorted(set().union(*(LIGAS_DE_COPA[p["liga"]] for p in copas)))
        cl = calendario(fc.min() + timedelta(days=1), fc.max() + timedelta(days=VENTANA), slugs)
        if not cl.empty:
            cl["h"], cl["a"] = cl.home.map(nombre), cl.away.map(nombre)
        for p in copas:
            f0 = pd.Timestamp(p["fecha"])
            for lado, eq in (("local", p["local"]), ("visita", p["visitante"])):
                p[f"sig_liga_{lado}"], p[f"sig_liga_{lado}_dias"] = None, None
                if cl.empty:
                    continue
                m = cl[((cl.h == eq) | (cl.a == eq)) & (cl.fecha > f0) & (cl.fecha <= f0 + timedelta(days=VENTANA))
                       & cl.slug.isin(LIGAS_DE_COPA[p["liga"]])]
                if m.empty:
                    continue
                k = m.sort_values("fecha").iloc[0]
                casa = k.h == eq
                rival = k.a if casa else k.h
                rival = rival if isinstance(rival, str) else (k.away if casa else k.home)
                p[f"sig_liga_{lado}"] = f"{LIGAS_ESPN[k.slug]} vs {rival} ({'local' if casa else 'visita'}), {_fecha_txt(k.fecha)}"
                p[f"sig_liga_{lado}_dias"] = int((k.fecha - f0).days)
    return n


if __name__ == "__main__":
    ps = json.loads((DATA_DIR / "dashboard" / "partidos.json").read_text(encoding="utf-8"))
    print(datetime.now().strftime("%H:%M"), "equipos con compromiso:", anotar(ps))
    for p in ps:
        for lado, eq in (("local", p["local"]), ("visita", p["visitante"])):
            if p.get(f"sig_{lado}"):
                print(f"  {p['liga']}: {eq} ({p['fecha']}) → {p[f'sig_{lado}']} · en {p[f'sig_{lado}_dias']} días")
            if p.get(f"sig_liga_{lado}"):
                print(f"  {p['liga']}: {eq} ({p['fecha']}) → liga: {p[f'sig_liga_{lado}']} · en {p[f'sig_liga_{lado}_dias']} días")
