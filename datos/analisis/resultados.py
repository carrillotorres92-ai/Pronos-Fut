"""Marcadores finales (ESPN) de los partidos del análisis que ya terminaron. Escribe resultados.json:
{"Local|Visitante": {"gl": 1, "gv": 0, "nota": "..."}}. Solo partidos con estado final (incluye AET/PEN, raro en liga)."""
import json, os, sys, difflib, unicodedata, urllib.request
from datetime import date, timedelta
import pandas as pd

AQUI = os.path.dirname(os.path.abspath(__file__))
SLUG = {"LaLiga": "esp.1", "Premier League": "eng.1", "Serie A": "ita.1", "Bundesliga": "ger.1", "Ligue 1": "fra.1",
        "Liga MX": "mex.1", "Champions League": "uefa.champions"}
ALIAS = {"bayern múnich": "bayern munich", "colonia": "fc cologne", "eintracht fráncfort": "eintracht frankfurt",
         "inter de milán": "internazionale", "borussia mönchengladbach": "monchengladbach", "deportivo la coruña": "deportivo la coruna",
         "celta de vigo": "celta vigo", "atlético de madrid": "atletico madrid", "atl. san luis": "atletico de san luis",
         "chivas": "guadalajara", "pumas": "pumas unam", "tigres": "tigres uanl", "hamburg": "hamburg sv"}


def norm(s):
    s = ALIAS.get(s.lower(), s.lower())
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def sim(a, b):
    a, b = norm(a), norm(b)
    return max(difflib.SequenceMatcher(None, a, b).ratio(), 0.95 if (a in b or b in a) else 0)


def eventos(slug, d):
    url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard?dates={d:%Y%m%d}"
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as r:
        js = json.load(r)
    out = []
    for e in js.get("events", []):
        c = e["competitions"][0]
        st = c["status"]["type"]
        if not st.get("completed"):
            continue
        h = next(t for t in c["competitors"] if t["homeAway"] == "home")
        a = next(t for t in c["competitors"] if t["homeAway"] == "away")
        out.append((h["team"]["displayName"], a["team"]["displayName"], int(h["score"]), int(a["score"]), st["name"]))
    return out


def main(hoy: date):
    P = pd.concat([pd.read_csv(os.path.join(AQUI, "partidos38.csv")), pd.read_csv(os.path.join(AQUI, "partidos_b.csv"))])
    P = P[pd.to_datetime(P.fecha).dt.date <= hoy]
    cache, res = {}, {}
    for r in P.itertuples():
        d0 = date.fromisoformat(r.fecha)
        evs = []
        for d in (d0, d0 + timedelta(days=1)):
            k = (SLUG[r.liga], d)
            if k not in cache:
                cache[k] = eventos(*k)
            evs += cache[k]
        if not evs:
            continue
        best = max(evs, key=lambda e: sim(r.local, e[0]) + sim(r.visitante, e[1]))
        s = sim(r.local, best[0]) + sim(r.visitante, best[1])
        if s < 1.2:
            print("  sin pareja segura:", r.local, r.visitante, "->", best[:2], round(s, 2))
            continue
        res[f"{r.local}|{r.visitante}"] = {"gl": best[2], "gv": best[3], "espn": f"{best[0]} {best[2]}-{best[3]} {best[1]}", "estado": best[4]}
    json.dump(res, open(os.path.join(AQUI, "resultados.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k, v in res.items():
        print(k, "=>", v["espn"])
    print(len(res), "resultados")


if __name__ == "__main__":
    main(date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date.today())
