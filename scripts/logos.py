#!/usr/bin/env python3
"""Escudos de equipos para el dashboard (datos/dashboard/logos.json).

El dashboard solo admite imágenes incrustadas (data: URL), así que se descargan los escudos de
ESPN (lista de equipos de cada liga), se reducen a 48 px (WebP) y se guardan en base64 junto con el
color principal del club. Clave: el nombre que muestra el dashboard (dashboard_export.NOMBRES
sobre el nombre de football-data, o el de ESPN en las ligas que solo vienen de ESPN).
Los escudos casi no cambian: basta correrlo al empezar temporada o si aparece un equipo nuevo
(el dashboard muestra las iniciales cuando falta uno).

    python scripts/logos.py
"""
from __future__ import annotations

import base64
import io
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
from PIL import Image

from dashboard_export import NOMBRES
from espn import MAIN_SLUGS, SLUGS, _sim
from europa import POOL
from fd_common import DATA_DIR

TEAMS_URL = "https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/teams"
HEADERS = {"User-Agent": "Mozilla/5.0 futbol-predictor"}
LIGAS = ["MEX", "SP1", "E0", "I1", "D1", "F1", "N1", "P1", "T1", "AUT", "B1", "D2", "NOR", "SP2", "N2", "G1", "DNK", "E1", "E2", "E3", "USA", "BRA", "ARG", "SAU", "UCL", "UEL", "UECL", "CDR", "CRB", "CIT", "FAC", "SCC", "UNL", "CNL"]
# ligas cuyos equipos pueden aparecer (las copas traen equipos de estas)
SLUG_CODES = sorted(set(LIGAS) | set(POOL) | {"E1", "E2", "E3", "SP2"})
LADO = 48


def _get(url, timeout=30):
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=timeout) as r:
        return r.read()


def espn_teams(code: str) -> list[dict]:
    try:
        d = json.loads(_get(TEAMS_URL.format(slug=SLUGS[code])))
        teams = d["sports"][0]["leagues"][0]["teams"]
    except Exception:
        return []
    out = []
    for t in teams:
        t = t["team"]
        logo = next((l["href"] for l in t.get("logos", []) if "default" in l.get("rel", [])), None) \
            or (t.get("logos") or [{}])[0].get("href")
        if logo:
            out.append({"code": code, "espn": t["displayName"], "logo": logo, "color": t.get("color")})
    return out


def fd_teams(code: str) -> set:
    p = DATA_DIR / f"{code}.csv"
    if not p.exists():
        return set()
    df = pd.read_csv(p, usecols=["date", "home", "away"], parse_dates=["date"])
    df = df[df.date >= df.date.max() - pd.Timedelta(days=550)]
    return set(df.home) | set(df.away)


def names_map(code: str) -> dict:
    f = DATA_DIR / "espn_cache" / SLUGS[code] / "names.json"
    return {v: k for k, v in json.loads(f.read_text(encoding="utf-8")).items()} if f.exists() else {}


def thumb(url: str) -> str | None:
    try:
        im = Image.open(io.BytesIO(_get(url, 30))).convert("RGBA")
    except Exception:
        return None
    im.thumbnail((LADO, LADO), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=80, method=6)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode()


def main():
    with ThreadPoolExecutor(8) as ex:
        equipos = [t for ts in ex.map(espn_teams, SLUG_CODES) for t in ts]
    rows, vistos = {}, set()
    for t in equipos:
        code = t["code"]
        fd = names_map(code).get(t["espn"])
        if fd is None:
            cands = fd_teams(code) if code not in ("UCL", "UEL", "UECL", "CDR", "CRB", "CIT", "FAC", "SCC", "UNL", "CNL") else set()
            best = max(cands, key=lambda c: _sim(c, t["espn"]), default=None)
            fd = best if best is not None and _sim(best, t["espn"]) >= 0.6 else t["espn"]
        claves = {NOMBRES.get(fd, fd)}
        if t["logo"] in vistos and all(k in rows for k in claves):
            continue
        vistos.add(t["logo"])
        for k in claves:
            rows.setdefault(k, {"logo_url": t["logo"], "color": t["color"]})
    urls = sorted({r["logo_url"] for r in rows.values()})
    with ThreadPoolExecutor(8) as ex:
        img = dict(zip(urls, ex.map(thumb, urls)))
    out = [{"equipo": k, "logo": img[r["logo_url"]], "color": ("#" + r["color"]) if r["color"] else None}
           for k, r in sorted(rows.items()) if img.get(r["logo_url"])]
    dest = DATA_DIR / "dashboard" / "logos.json"
    dest.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print(f"{len(out)} nombres, {len(urls)} escudos, {dest.stat().st_size / 1e6:.2f} MB -> {dest}")
    import partes  # el artefacto recibe logos_1..3.json (< 1 MB cada uno), 19-nov-2026
    partes.escribir_partes("logos", out, dest.parent)


if __name__ == "__main__":
    main()
