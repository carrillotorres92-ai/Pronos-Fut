#!/usr/bin/env python3
"""Variables de contexto del partido (cualitativas, codificadas con reglas fijas y solo con
información anterior al partido):

- clasico: 1 si el partido está en la lista fija de clásicos y derbis de la liga (CLASICOS).
- necesidad (por equipo), con la tabla previa al partido en ligas de tabla única:
    0 "nada en juego": en el tramo final (≤ 8 partidos por jugar) ya no puede cruzar ninguna
      frontera de la tabla (título, Champions, Europa, descenso) ni aunque gane todo o pierda todo;
    2 "decisivo": tramo final y a ≤ 3 puntos de una frontera;
    1 el resto.
- localía por equipo: ver home_effects() (altitud en la Liga MX, viajes largos en la MLS…).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# Clásicos y derbis (nombres de football-data / de los CSV de cada liga). Lista fija: rivalidad
# histórica o de la misma ciudad, sin mirar resultados.
CLASICOS = {
    "E0": [("Arsenal", "Tottenham"), ("Liverpool", "Everton"), ("Man City", "Man United"), ("Liverpool", "Man United"),
           ("Newcastle", "Sunderland"), ("Chelsea", "Tottenham"), ("Chelsea", "Arsenal"), ("Chelsea", "Fulham"),
           ("Crystal Palace", "Brighton"), ("Leeds", "Man United"), ("Nott'm Forest", "Leicester"),
           ("West Ham", "Tottenham"), ("Aston Villa", "Wolves")],
    "SP1": [("Real Madrid", "Barcelona"), ("Real Madrid", "Ath Madrid"), ("Barcelona", "Espanol"), ("Betis", "Sevilla"),
            ("Ath Bilbao", "Sociedad"), ("Valencia", "Levante"), ("Valencia", "Villarreal"), ("Celta", "La Coruna"),
            ("Ath Madrid", "Barcelona"), ("Getafe", "Leganes"), ("Real Madrid", "Vallecano"), ("Ath Madrid", "Vallecano")],
    "I1": [("Inter", "Milan"), ("Roma", "Lazio"), ("Juventus", "Torino"), ("Juventus", "Inter"), ("Juventus", "Milan"),
           ("Napoli", "Roma"), ("Fiorentina", "Juventus"), ("Atalanta", "Brescia"), ("Verona", "Venezia")],
    "D1": [("Dortmund", "Schalke 04"), ("Bayern Munich", "Dortmund"), ("Hamburg", "Werder Bremen"),
           ("FC Koln", "M'gladbach"), ("Hamburg", "St Pauli"), ("Union Berlin", "Hertha"), ("Ein Frankfurt", "Mainz"),
           ("Stuttgart", "Freiburg"), ("Bayern Munich", "Augsburg")],
    "F1": [("Paris SG", "Marseille"), ("Lyon", "St Etienne"), ("Marseille", "Lyon"), ("Lens", "Lille"),
           ("Nice", "Monaco"), ("Rennes", "Nantes"), ("Paris SG", "Paris FC"), ("Brest", "Lorient")],
    "N1": [("Ajax", "Feyenoord"), ("Ajax", "PSV Eindhoven"), ("PSV Eindhoven", "Feyenoord"), ("Feyenoord", "Sparta Rotterdam"),
           ("Twente", "Heracles"), ("Groningen", "Heerenveen"), ("Ajax", "Utrecht"), ("Go Ahead Eagles", "Zwolle")],
    "MEX": [("Club America", "Guadalajara Chivas"), ("Club America", "UNAM Pumas"), ("Club America", "Cruz Azul"),
            ("Cruz Azul", "UNAM Pumas"), ("Tigres UANL", "Monterrey"), ("Guadalajara Chivas", "Atlas"),
            ("Puebla", "Club America"), ("Toluca", "Club America"), ("Club Leon", "Guadalajara Chivas")],
    "USA": [("Los Angeles Galaxy", "Los Angeles FC"), ("New York Red Bulls", "New York City"),
            ("Seattle Sounders", "Portland Timbers"), ("Vancouver Whitecaps", "Seattle Sounders"),
            ("Vancouver Whitecaps", "Portland Timbers"), ("Orlando City", "Inter Miami"), ("Austin FC", "Houston Dynamo"),
            ("FC Dallas", "Houston Dynamo"), ("Toronto FC", "CF Montreal"), ("DC United", "New York Red Bulls"),
            ("Columbus Crew", "FC Cincinnati"), ("Philadelphia Union", "New York Red Bulls"), ("Real Salt Lake", "Colorado Rapids"),
            ("San Jose Earthquakes", "Los Angeles Galaxy"), ("Sporting Kansas City", "St. Louis City")],
    "P1": [("Benfica", "Porto"), ("Benfica", "Sp Lisbon"), ("Porto", "Sp Lisbon"), ("Sp Braga", "Guimaraes"),
           ("Porto", "Boavista"), ("Sp Braga", "Porto"), ("Sp Braga", "Benfica"), ("Sp Braga", "Sp Lisbon")],
    "SAU": [("Al Hilal", "Al Nassr"), ("Al Ittihad", "Al Ahli"), ("Al Hilal", "Al Ittihad"), ("Al Nassr", "Al Ittihad"),
            ("Al Hilal", "Al Ahli"), ("Al Nassr", "Al Shabab"), ("Al Hilal", "Al Shabab")],
}
_CL = {k: {frozenset(p) for p in v} for k, v in CLASICOS.items()}


def es_clasico(code: str, home: str, away: str) -> int:
    return int(frozenset((home, away)) in _CL.get(code.upper(), set()))


# Fronteras de la tabla (posición que hay que alcanzar o no perder): título, Champions,
# Europa y la primera posición de descenso (o promoción). Ligas de tabla única.
ZONAS = {"E0": (1, 4, 7, 18), "SP1": (1, 4, 7, 18), "I1": (1, 4, 7, 18), "D1": (1, 4, 7, 16),
         "F1": (1, 3, 6, 16), "N1": (1, 2, 6, 16), "P1": (1, 2, 5, 16), "SAU": (1, 3, 6, 16)}
TRAMO_FINAL = 8


def necesidad_tabla(df: pd.DataFrame, code: str) -> pd.DataFrame:
    """Para cada partido de df (formato normalizado, liga de tabla única): necesidad del local y
    del visitante (0 nada en juego / 1 normal / 2 decisivo) con la tabla previa al partido."""
    zonas = ZONAS.get(code.upper())
    out = pd.DataFrame(index=df.index, data={"nec_h": 1, "nec_a": 1})
    if zonas is None:
        return out
    for season, s in df.groupby("season"):
        s = s.sort_values("date")
        teams = sorted(set(s.home) | set(s.away))
        n = len(teams)
        total = 2 * (n - 1)
        pts = dict.fromkeys(teams, 0)
        pj = dict.fromkeys(teams, 0)
        for d, day in s.groupby("date", sort=True):
            # la tabla antes de este día
            orden = sorted(teams, key=lambda t: -pts[t])
            P = np.array([pts[t] for t in orden])
            R = np.array([max(total - pj[t], 0) for t in orden])
            pos = {t: i + 1 for i, t in enumerate(orden)}

            def nec(t):
                r = total - pj[t]
                if r > TRAMO_FINAL or r <= 0:
                    return 1
                i = pos[t] - 1
                en_juego, cerca = False, False
                for b in zonas:
                    if b > n:
                        continue
                    if pos[t] > b:       # por debajo: ¿puede alcanzar la posición b?
                        linea = P[b - 1]
                        en_juego |= pts[t] + 3 * r >= linea
                        cerca |= linea - pts[t] <= 3
                    else:                # en o por encima: ¿puede perderla? (el b+1 gana todo)
                        if b < n:
                            linea = P[b] + 3 * R[b]
                            en_juego |= pts[t] <= linea
                            cerca |= pts[t] - P[b] <= 3
                return 2 if cerca else (1 if en_juego else 0)

            for i, r in day.iterrows():
                out.at[i, "nec_h"], out.at[i, "nec_a"] = nec(r.home), nec(r.away)
            for _, r in day.iterrows():
                if pd.isna(r.hg):
                    continue
                pj[r.home] += 1
                pj[r.away] += 1
                if r.hg > r.ag:
                    pts[r.home] += 3
                elif r.hg < r.ag:
                    pts[r.away] += 3
                else:
                    pts[r.home] += 1
                    pts[r.away] += 1
    return out


def necesidad_proxima(df: pd.DataFrame, code: str, home: str, away: str) -> tuple[int, int]:
    """Necesidad (0/1/2) de local y visitante para un partido aún no jugado, con la tabla de
    la temporada en curso de df (resultados ya jugados)."""
    if code.upper() not in ZONAS or df.empty:
        return 1, 1
    season = df.sort_values("date")["season"].iloc[-1]
    s = df[df.season == season]
    fx = pd.DataFrame([{"date": s.date.max() + pd.Timedelta(days=1), "home": home, "away": away,
                        "hg": np.nan, "ag": np.nan, "season": season}])
    t = pd.concat([s[["date", "home", "away", "hg", "ag", "season"]], fx], ignore_index=True)
    r = necesidad_tabla(t, code).iloc[-1]
    return int(r.nec_h), int(r.nec_a)


def home_effects(P: pd.DataFrame, a: float = 15.0) -> dict:
    """Localía propia de cada equipo frente a la ventaja de local media del modelo, a partir de
    los residuos de goles (real frente a esperado) de partidos ya pronosticados sin mirar el
    futuro (columnas home, away, hg, ag, lam, mu). Devuelve {equipo: (k_ataque, k_defensa)}:
    de local se multiplica su λ por exp(k_ataque) y el del rival por exp(−k_defensa); de
    visitante, lo contrario. Encogido con una previa de `a` goles esperados."""
    out = {}
    for t in set(P.home) | set(P.away):
        h, w = P[P.home == t], P[P.away == t]
        if len(h) < 5 or len(w) < 5:
            continue
        f = lambda o, e: np.log((o.sum() + a) / (e.sum() + a))
        att = (f(h.hg, h.lam) - f(w.ag, w.mu)) / 2       # marca más de local que de visitante
        dfn = (f(w.hg, w.lam) - f(h.ag, h.mu)) / 2       # recibe menos de local que de visitante
        out[t] = (float(att), float(dfn))
    return out
