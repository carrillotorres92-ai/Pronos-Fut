#!/usr/bin/env python3
"""Tarjetas del día: una tarjeta por liga con una selección por partido (17-nov-2026).

Para cada partido que aún no empieza en las fechas pedidas toma la selección recomendada del
dashboard (dashboard_export.market_rows: entre las de 55% a 85%, la que más se aparta de lo típico
de la liga) y la acompaña de:
  - probabilidad, cuota justa y, en el 1X2, la cuota del mercado;
  - nivel de riesgo según la probabilidad: Bajo ≥ 70%, Medio 60–70%, Alto < 60%;
  - factores clave escritos a partir de los datos: posición y racha (tablas de ESPN), goles
    esperados, cuánto se aparta de lo típico de la liga, movimiento de la cuota, fuente (con cuotas o
    solo modelo) y la nota de noticias si la hay.
Por liga, la probabilidad de acertar todas las selecciones juntas (producto: partidos distintos).

Lee datos/dashboard/partidos.json, mercados.json y posiciones.json; escribe datos/tarjetas/tarjetas.json
y una página HTML autónoma con la plantilla dashboard/tarjetas.html.

    python scripts/tarjetas.py                      # hoy (si ya no quedan partidos, el siguiente día con partidos)
    python scripts/tarjetas.py --fecha 2026-11-18 --dias 2
"""
from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timedelta
from pathlib import Path

from fd_common import DATA_DIR

SKILL = Path(__file__).resolve().parent.parent
PLANTILLA = SKILL / "dashboard" / "tarjetas.html"
RIESGO = ((0.70, "Bajo"), (0.60, "Medio"), (0.0, "Alto"))
REC_GRUPOS = ("Resultado", "Doble oportunidad", "Goles", "Ambos marcan", "Tiros a puerta")
ORDEN = ["LaLiga", "Premier League", "Serie A", "Bundesliga", "Ligue 1", "Eredivisie", "Primeira Liga",
         "Champions League", "Europa League", "Conference League", "Copa del Rey", "Carabao Cup", "Liga MX", "MLS",
         "Saudi Pro League", "Superliga de Turquía", "Bundesliga de Austria", "Primera División de Bélgica", "2. Bundesliga", "Eliteserien", "Segunda División", "Eerste Divisie",
         "Brasileirão", "Liga Profesional Argentina", "Liga de Naciones UEFA", "Liga de Naciones Concacaf"]


def riesgo(p: float) -> str:
    return next(n for t, n in RIESGO if p >= t)


def ordinal(n) -> str:
    return f"{int(n)}.º"


def fila_tabla(pos: list, liga: str, equipo: str):
    return next((r for r in pos if r["liga"] == liga and r["equipo"] == equipo), None)


def factores(p: dict, s: dict, pos: list) -> list[str]:
    out = []
    tl, tv = fila_tabla(pos, p["liga"], p["local"]), fila_tabla(pos, p["liga"], p["visitante"])
    if tl and tv:
        grupo = f" del {tl['grupo'].split('·')[-1].strip().lower()}" if tl.get("grupo") and tl.get("grupo") == tv.get("grupo") else ""
        out.append(f"{p['local']} va {ordinal(tl['pos'])}{grupo} ({tl['pts']} pts, DG {tl['dg']:+d}) y "
                   f"{p['visitante']} {ordinal(tv['pos'])} ({tv['pts']} pts, DG {tv['dg']:+d}).")
        rl, rv = tl.get("forma") or "", tv.get("forma") or ""
        if rl or rv:
            out.append(f"Racha reciente: {p['local']} {rl or '—'}, {p['visitante']} {rv or '—'} (G gana, E empata, P pierde; la más reciente al final).")
    gl, gv = p.get("goles_local"), p.get("goles_visita")
    if gl is not None and gv is not None:
        out.append(f"Goles esperados {gl:.1f}–{gv:.1f}.")
    base = s.get("base")
    if base is not None and not math.isnan(base):
        dif = (s["prob"] - base) * 100
        out.append(f"En esta competición pasa {base:.0%} de las veces; aquí el modelo da {s['prob']:.0%} ({dif:+.0f} pts).")
    mov = [p.get("mov_local"), p.get("mov_empate"), p.get("mov_visita")]
    ahora = [p.get("p_mercado_local"), p.get("p_mercado_empate"), p.get("p_mercado_visita")]
    if all(v is not None for v in mov + ahora):
        d = [a - b for a, b in zip(ahora, mov)]
        k = max(range(3), key=lambda i: abs(d[i]))
        if abs(d[k]) >= 0.03:
            quien = [p["local"], "el empate", p["visitante"]][k]
            out.append(f"Las casas movieron la cuota {'hacia' if d[k] > 0 else 'en contra de'} {quien} "
                       f"({mov[k]:.0%} → {ahora[k]:.0%}).")
    if p.get("solo_modelo"):
        out.append("Sin cuotas todavía: solo modelo, menos fiable entre selecciones.")
    elif p.get("fuente") == "mercado":
        out.append("Partido con cuotas: su 1X2 es 90% mercado y 10% modelo." if s["grupo"] not in ("Resultado", "Doble oportunidad") else "Con cuotas: 90% mercado, 10% modelo.")
    if p.get("nota"):
        out.append(f"Noticias: {p['nota']}")
    return out


# ---- Redacción al estilo de una tarjeta de pronósticos (17-nov-2026): etiqueta corta en mayúsculas,
# análisis de 2–3 frases (contexto del partido → por qué la selección → cuál es el riesgo) y el
# «peligro» de cada selección, que la página usa en las claves del día. Todo sale de los datos.

def _codigo(s: dict) -> str:
    return str(s.get("sel", "")).split("|", 1)[-1]


def etiqueta(s: dict, p: dict) -> str:
    c, L, V = _codigo(s), p["local"], p["visitante"]
    fijo = {"1": f"GANA {L}", "2": f"GANA {V}", "X": "EMPATE", "1X": f"{L} O EMPATE", "X2": f"{V} O EMPATE",
            "12": "EXISTE UN GANADOR", "btts_si": "AMBOS ANOTAN", "btts_no": "NO ANOTAN AMBOS",
            "dnb_1": f"{L} (EMPATE NO VÁLIDO)", "dnb_2": f"{V} (EMPATE NO VÁLIDO)"}
    if c in fijo:
        return fijo[c].upper()
    if ":" in c:
        pre, ln = c.split(":", 1)
        nombres = {"goles": "GOLES", "tap": "TIROS A PUERTA", "cor": "CÓRNERS", "ama": "AMARILLAS",
                   "1t": "GOLES 1.ER TIEMPO", "2t": "GOLES 2.º TIEMPO"}
        base, lado = pre.rsplit("_", 1) if "_" in pre else (pre, "")
        if base in nombres:
            return f"{'MÁS' if lado == 'mas' else 'MENOS'} DE {ln} {nombres[base]}"
    return str(s.get("mercado", "")).upper()


def _forma(r: dict) -> str:
    return (r or {}).get("forma") or ""


def _contexto(p: dict, pos: list, fav: str | None) -> str:
    """Frase 1: cómo llegan (tabla y racha) o, sin tabla, qué tan parejo lo ve el modelo."""
    L, V = p["local"], p["visitante"]
    tl, tv = fila_tabla(pos, p["liga"], L), fila_tabla(pos, p["liga"], V)
    partes = []
    if tl and tv:
        n = max(r["pos"] for r in pos if r["liga"] == p["liga"] and r.get("grupo") == tl.get("grupo"))
        for eq, t in ((L, tl), (V, tv)):
            f = _forma(t)
            if t["pos"] == 1:
                partes.append(f"{eq} lidera {'el grupo' if t.get('grupo') else 'la tabla'} ({t['pts']} pts, {t['dg']:+d} DG)")
            elif t["pj"] and t["g"] == 0:
                partes.append(f"{eq} sigue sin victorias")
            elif t["pos"] == n:
                partes.append(f"{eq} es último ({t['pts']} pts)")
            elif f.count("G") >= 4:
                partes.append(f"{eq} ganó {f.count('G')} de sus últimos {len(f)}")
            elif f.count("E") >= 3:
                partes.append(f"{eq} empató {f.count('E')} de sus últimos {len(f)}")
            elif f.count("P") >= 3:
                partes.append(f"{eq} perdió {f.count('P')} de sus últimos {len(f)}")
        if not partes:
            partes.append(f"{L} va {ordinal(tl['pos'])} y {V} {ordinal(tv['pos'])}")
        return "; ".join(partes[:2]) + "."
    pl, pv = p.get("p_local_aj") or 0, p.get("p_visita_aj") or 0
    if max(pl, pv) >= 0.6:
        f_ = L if pl > pv else V
        return f"{f_} es clara favorita: {max(pl, pv):.0%} de ganar."
    if abs(pl - pv) < 0.12:
        return "Partido muy parejo según el modelo."
    return f"{fav or (L if pl > pv else V)} parte con ventaja, sin ser aplastante."


def _goles(p: dict) -> tuple[float, str]:
    t = (p.get("goles_local") or 0) + (p.get("goles_visita") or 0)
    if t >= 3.0:
        return t, f"partido de goles (se esperan {t:.1f})"
    if t <= 2.2:
        return t, f"partido cerrado (se esperan {t:.1f} goles)"
    return t, f"se esperan {t:.1f} goles"


def analisis(p: dict, s: dict, pos: list) -> tuple[str, str]:
    """(análisis, peligro): 2–3 frases como en una tarjeta de pronósticos y el riesgo principal en pocas palabras."""
    c, L, V = _codigo(s), p["local"], p["visitante"]
    pr, rg = s["prob"], riesgo(s["prob"])
    pe = p.get("p_empate_aj") or 0
    con_cuotas = p.get("fuente") == "mercado"
    fuente = "modelo y casas" if con_cuotas else "modelo"
    fav = L if c in ("1", "1X", "dnb_1") else V if c in ("2", "X2", "dnb_2") else None
    t, tg = _goles(p)
    tabla = fila_tabla(pos, p["liga"], L) and fila_tabla(pos, p["liga"], V)
    if not tabla and c in ("1", "2"):  # sin tabla: el contexto sale de los goles esperados (no repetir la probabilidad)
        gf = p.get("goles_local") if c == "1" else p.get("goles_visita")
        gc = p.get("goles_visita") if c == "1" else p.get("goles_local")
        frases = [f"{fav} genera más: {gf:.1f} goles esperados contra {gc:.1f}."]
    else:
        frases = [_contexto(p, pos, fav)]
    # por qué la selección
    if c in ("1", "2"):
        frases.append(f"{fav} gana {pr:.0%} de las veces según {fuente}; {tg}.")
        peligro = f"el empate ({pe:.0%})"
    elif c in ("1X", "X2"):
        frases.append(f"Con el empate a favor, {fav} solo pierde {1 - pr:.0%} de las veces.")
        peligro = f"una derrota de {fav} ({1 - pr:.0%})"
    elif c in ("dnb_1", "dnb_2"):
        frases.append(f"Si empatan se devuelve; {fav} gana {pr:.0%} de los partidos con ganador.")
        peligro = f"una derrota de {fav}"
    elif c == "12":
        frases.append(f"El empate solo sale {pe:.0%} de las veces: alguno de los dos debería ganarlo.")
        peligro = f"el empate ({pe:.0%})"
    elif c.startswith("goles_mas"):
        frases.append(f"{tg[0].upper() + tg[1:]}; la línea se cumple {pr:.0%}.")
        peligro = "que el primer gol tarde"
    elif c.startswith("goles_menos"):
        frases.append(f"{tg[0].upper() + tg[1:]}; la línea se cumple {pr:.0%}.")
        peligro = "un gol tempranero que abra el partido"
    elif c in ("btts_si",):
        frases.append(f"{L} ({p.get('goles_local', 0):.1f}) y {V} ({p.get('goles_visita', 0):.1f}) tienen con qué anotar.")
        peligro = "que uno de los dos no anote"
    elif c.startswith(("tap_", "cor_", "ama_")):
        campo = {"tap": ("tap_local", "tap_visita", "tiros a puerta"), "cor": ("cor_local", "cor_visita", "córners"),
                 "ama": ("ama_local", "ama_visita", "amarillas")}[c[:3]]
        esp = (p.get(campo[0]) or 0) + (p.get(campo[1]) or 0)
        frases.append(f"Se esperan {esp:.1f} {campo[2]} en total; la línea se cumple {pr:.0%}.")
        peligro = "un partido trabado, con pocas llegadas" if "_mas" in c else "un partido abierto"
    else:
        frases.append(f"Se cumple {pr:.0%} de las veces según {fuente}.")
        peligro = "la sorpresa"
    base = s.get("base")
    # riesgo
    if p.get("solo_modelo"):
        frases.append("Ojo: sin cuotas todavía, solo modelo.")
    elif rg == "Bajo":
        mov = [p.get("mov_local"), p.get("mov_empate"), p.get("mov_visita")]
        ah = [p.get("p_mercado_local"), p.get("p_mercado_empate"), p.get("p_mercado_visita")]
        k = {"1": 0, "1X": 0, "dnb_1": 0, "2": 2, "X2": 2, "dnb_2": 2}.get(c)
        if k is not None and all(v is not None for v in (mov[k], ah[k])) and ah[k] - mov[k] >= 0.03:
            frases.append(f"Las casas la reforzaron ({mov[k]:.0%} → {ah[k]:.0%}).")
        elif base is not None and pr - base >= 0.10:
            frases.append(f"Muy por encima de lo típico en la competición ({base:.0%}).")
        elif c in ("1X", "X2"):
            frases.append("El empate es buen colchón.")
        else:
            frases.append("Ventaja clara.")
    elif rg == "Medio":
        frases.append(f"Riesgo medio: lo que la tumba es {peligro}.")
    else:
        frases.append(f"Selección frágil: la tumba {peligro}.")
    return " ".join(frases), peligro


def elegir(sels: list[dict]) -> dict | None:
    rec = next((s for s in sels if s.get("recomendada") in (True, "true")), None)
    if rec:
        return rec
    cands = [s for s in sels if s["grupo"] in REC_GRUPOS and 0.55 <= s["prob"] <= 0.85]
    return max(cands, key=lambda s: (s["prob"] - (s.get("base") or 0), s["prob"]), default=None)


def construir(fechas: list[str], incluir_iniciados: bool = False) -> dict:
    D = DATA_DIR / "dashboard"
    P = json.loads((D / "partidos.json").read_text(encoding="utf-8"))
    M = json.loads((D / "mercados.json").read_text(encoding="utf-8"))
    try:
        pos = json.loads((D / "posiciones.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pos = []
    por_id = {}
    for r in M:
        por_id.setdefault(r["id"], []).append(r)
    ahora = datetime.now()
    dias = []
    for f in fechas:
        ligas = {}
        for p in sorted((x for x in P if x["fecha"] == f), key=lambda x: (x.get("hora") or "99:99", x["id"])):
            if p.get("hora") and not incluir_iniciados:
                if datetime.strptime(f"{p['fecha']} {p['hora']}", "%Y-%m-%d %H:%M") <= ahora:
                    continue
            s = elegir(por_id.get(p["id"], []))
            item = {"id": p["id"], "hora": p.get("hora") or "", "local": p["local"], "visitante": p["visitante"],
                    "jornada": p.get("jornada", ""), "solo_modelo": bool(p.get("solo_modelo"))}
            if s:
                txt, peligro = analisis(p, s, pos)
                item.update({"seleccion": s["mercado"], "etiqueta": etiqueta(s, p), "grupo": s["grupo"],
                             "prob": round(s["prob"], 4), "cuota_justa": round(1 / s["prob"], 2),
                             "cuota_mercado": s.get("cuota"), "riesgo": riesgo(s["prob"]),
                             "analisis": txt, "peligro": peligro, "factores": factores(p, s, pos)})
            ligas.setdefault(p["liga"], []).append(item)
        bloques = []
        for liga in sorted(ligas, key=lambda l: (ORDEN.index(l) if l in ORDEN else 99, l)):
            items = ligas[liga]
            con = [i for i in items if "prob" in i]
            prod = math.prod(i["prob"] for i in con) if con else None
            bloques.append({"liga": liga, "partidos": items, "n_selecciones": len(con),
                            "prob_todas": round(prod, 4) if prod else None,
                            "riesgos": {n: sum(1 for i in con if i["riesgo"] == n) for _, n in RIESGO}})
        if bloques:
            dias.append({"fecha": f, "ligas": bloques})
    return {"generado": ahora.strftime("%Y-%m-%dT%H:%M"), "dias": dias,
            "criterio": {"bajo": 0.70, "medio": 0.60}}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fecha", help="AAAA-MM-DD (def. hoy)")
    ap.add_argument("--dias", type=int, default=1)
    ap.add_argument("--incluir-iniciados", action="store_true")
    ap.add_argument("--html", help="Ruta de la página (def. datos/tarjetas/tarjetas.html)")
    ap.add_argument("--dashboard", action="store_true",
                    help="Escribe también datos/dashboard/tarjetas.json (dataset «tarjetas» del dashboard)")
    ap.add_argument("--dias-dashboard", type=int, default=3)
    a = ap.parse_args()
    ini = datetime.strptime(a.fecha, "%Y-%m-%d") if a.fecha else datetime.now()
    fechas = [(ini + timedelta(days=k)).strftime("%Y-%m-%d") for k in range(a.dias)]
    T = construir(fechas, a.incluir_iniciados)
    if not a.fecha and not T["dias"]:  # hoy ya no queda nada: el siguiente día con partidos (hasta 7)
        for k in range(1, 8):
            f = (ini + timedelta(days=k)).strftime("%Y-%m-%d")
            T = construir([f] + [(ini + timedelta(days=k + j)).strftime("%Y-%m-%d") for j in range(1, a.dias)], a.incluir_iniciados)
            if T["dias"]:
                break
    out = DATA_DIR / "tarjetas"
    out.mkdir(parents=True, exist_ok=True)
    (out / "tarjetas.json").write_text(json.dumps(T, ensure_ascii=False, indent=1), encoding="utf-8")
    html = PLANTILLA.read_text(encoding="utf-8").replace("/*__DATOS__*/null", json.dumps(T, ensure_ascii=False))
    dest = Path(a.html) if a.html else out / "tarjetas.html"
    dest.write_text(html, encoding="utf-8")
    # dataset «tarjetas» del dashboard: una fila por partido (incluye los ya empezados; la página los oculta
    # con la hora del visor), de hoy y los próximos días con partidos
    if a.dashboard:
        hoy = datetime.now()
        fs = [(hoy + timedelta(days=k)).strftime("%Y-%m-%d") for k in range(a.dias_dashboard)]
        TD = construir(fs, incluir_iniciados=True)
        filas = []
        for d in TD["dias"]:
            for b in d["ligas"]:
                for p in b["partidos"]:
                    filas.append({"clave": f"{d['fecha']}|{p['id']}", "fecha": d["fecha"], "liga": b["liga"],
                                  "hora": p["hora"], "local": p["local"], "visitante": p["visitante"],
                                  "jornada": p["jornada"], "solo_modelo": p["solo_modelo"],
                                  "seleccion": p.get("seleccion"), "etiqueta": p.get("etiqueta"),
                                  "analisis": p.get("analisis"), "peligro": p.get("peligro"),
                                  "grupo": p.get("grupo"), "prob": p.get("prob"),
                                  "cuota_justa": p.get("cuota_justa"), "cuota_mercado": p.get("cuota_mercado"),
                                  "riesgo": p.get("riesgo"), "factores": " || ".join(p.get("factores") or [])})
        (DATA_DIR / "dashboard" / "tarjetas.json").write_text(json.dumps(filas, ensure_ascii=False), encoding="utf-8")
        print(f"dataset del dashboard: {len(filas)} partidos -> {DATA_DIR / 'dashboard' / 'tarjetas.json'}")
    for d in T["dias"]:
        for b in d["ligas"]:
            pt = f"{b['prob_todas']:.1%}" if b["prob_todas"] else "—"
            print(f"{d['fecha']} · {b['liga']}: {len(b['partidos'])} partidos, {b['n_selecciones']} selecciones, "
                  f"riesgo {b['riesgos']}, todas juntas {pt}")
    print(f"-> {dest}")


if __name__ == "__main__":
    main()
