#!/usr/bin/env python3
"""Descarga estadísticas de estilo por equipo y partido desde el resumen de ESPN (3-dic-2026).

football-data trae goles, tiros, córners, faltas y amarillas, pero no posesión ni pases. El resumen de
ESPN (summary?event=) sí: posesión, pases y precisión, centros, balones largos, entradas, intercepciones,
despejes, fueras de lugar, atajadas y rojas. Se guarda una fila por equipo y partido en
datos/estilo/<LIGA>.csv; la caché por evento vive en datos/estilo/cache/<slug>/<id>.json.

Uso: python scripts/estilo_descarga.py [--desde 20251201] [--hasta 20261203] [LIGA ...]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from espn import SLUGS  # noqa: E402
from fd_common import DATA_DIR  # noqa: E402

LIGAS = ["E0", "SP1", "I1", "D1", "F1", "N1", "P1", "B1", "T1", "AUT", "D2", "NOR", "SP2", "N2", "G1", "DNK", "E1", "E2", "E3", "MEX", "USA", "BRA", "ARG", "SAU",
         "UCL", "UEL", "UECL", "CDR", "CRB", "CIT", "FAC", "SCC", "UNL", "CNL"]
SB = "https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard?dates={m}&limit=1000"  # por mes: los rangos devuelven 400
SUM = "https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/summary?event={ev}"
UA = {"User-Agent": "Mozilla/5.0 futbol-predictor"}
CAMPOS = {"possessionPct": "posesion", "totalPasses": "pases", "accuratePasses": "pases_ok",
          "totalCrosses": "centros", "accurateCrosses": "centros_ok", "totalLongBalls": "largos",
          "accurateLongBalls": "largos_ok", "totalTackles": "entradas", "effectiveTackles": "entradas_ok",
          "interceptions": "intercepciones", "totalClearance": "despejes", "offsides": "fueras_lugar",
          "saves": "atajadas", "totalShots": "tiros", "shotsOnTarget": "tiros_puerta",
          "blockedShots": "tiros_bloqueados", "wonCorners": "corners", "foulsCommitted": "faltas",
          "yellowCards": "amarillas", "redCards": "rojas", "penaltyKickShots": "penales"}


def _get(url: str, intentos: int = 3):
    for i in range(intentos):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return json.load(r)
        except Exception:
            time.sleep(1.5 * (i + 1))
    return None


def eventos(slug: str, desde: str, hasta: str) -> list[dict]:
    meses = pd.period_range(pd.Timestamp(desde), pd.Timestamp(hasta), freq="M").strftime("%Y%m")
    evs = [e for m in meses for e in ((_get(SB.format(slug=slug, m=m)) or {}).get("events", []))]
    out, vistos = [], set()
    for e in evs:
        if e["id"] in vistos or not (desde <= e["date"][:10].replace("-", "") <= hasta):
            continue
        vistos.add(e["id"])
        c = e["competitions"][0]
        if not c.get("status", {}).get("type", {}).get("completed"):
            continue
        eq = {t["homeAway"]: t for t in c["competitors"]}
        if "home" not in eq or "away" not in eq:
            continue
        out.append({"id": e["id"], "fecha": e["date"][:10],
                    "local": eq["home"]["team"]["displayName"], "visita": eq["away"]["team"]["displayName"],
                    "gl": int(eq["home"].get("score") or 0), "gv": int(eq["away"].get("score") or 0)})
    return out


def resumen(slug: str, ev: str, cache: Path) -> dict | None:
    p = cache / f"{ev}.json"
    if p.exists():
        return json.loads(p.read_text())
    d = _get(SUM.format(slug=slug, ev=ev))
    if not d:
        return None
    res = {}
    for t in d.get("boxscore", {}).get("teams", []):
        st = {}
        for s in t.get("statistics", []):
            if s["name"] in CAMPOS:
                try:
                    st[CAMPOS[s["name"]]] = float(s["displayValue"])
                except (TypeError, ValueError):
                    pass
        res[t.get("homeAway", "")] = st
    p.write_text(json.dumps(res))
    return res


def liga(code: str, desde: str, hasta: str) -> pd.DataFrame:
    slug = SLUGS[code]
    cache = DATA_DIR / "estilo" / "cache" / slug
    cache.mkdir(parents=True, exist_ok=True)
    evs = eventos(slug, desde, hasta)
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(lambda e: resumen(slug, e["id"], cache), evs))
    filas = []
    for e, r in zip(evs, res):
        if not r or "home" not in r or "away" not in r or "pases" not in r["home"]:
            continue
        for lado, rival, gf, gc in (("home", "away", e["gl"], e["gv"]), ("away", "home", e["gv"], e["gl"])):
            f = {"liga": code, "id": e["id"], "fecha": e["fecha"], "local": lado == "home",
                 "equipo": e["local" if lado == "home" else "visita"],
                 "rival": e["visita" if lado == "home" else "local"], "gf": gf, "gc": gc}
            f.update(r[lado])
            f.update({f"riv_{k}": v for k, v in r[rival].items()})
            filas.append(f)
    return pd.DataFrame(filas)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ligas", nargs="*", default=LIGAS)
    ap.add_argument("--desde", default="20251201")
    ap.add_argument("--hasta", default="20261203")
    a = ap.parse_args()
    out = DATA_DIR / "estilo"
    out.mkdir(exist_ok=True)
    for code in a.ligas:
        df = liga(code, a.desde, a.hasta)
        df.to_csv(out / f"{code}.csv", index=False)
        print(f"{code}: {df.id.nunique() if len(df) else 0} partidos con estadísticas", flush=True)


if __name__ == "__main__":
    main()
