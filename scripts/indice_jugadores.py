#!/usr/bin/env python3
"""Índice y calificación por jugador, y prueba de su efecto en los pronósticos (14-dic-2026, a pedido del usuario).

Datos (todo de ESPN, en caché):
  - datos/espn_cache/<liga>/lineups2/<evento>.json: alineación, posición, titular/cambio, goles, asistencias, tiros,
    tiros a puerta, atajadas. 23 ligas, 2023-2026.
  - datos/espn_cache/<liga>/jug_stats/<evento>.json (scripts/espn_jugador_stats.py): minutos, pases, pases que acaban
    en tiro, centros, entradas, intercepciones, despejes, bloqueos, faltas, tarjetas, toques. ESPN los trae completos
    solo desde 2025-26 y en 12 ligas (Premier, Championship, LaLiga, Serie A, Bundesliga, Ligue 1, Liga MX,
    Eredivisie, Portugal, Brasil, Argentina, MLS).

Índice (solo partidos ANTERIORES a cada fecha, con decaimiento temporal):
  1. Tasas por 90 minutos de cada componente, encogidas hacia la media de su posición con una previa de P90_PREVIA
     partidos completos (con pocos minutos el jugador queda cerca de lo típico de un suplente de su puesto).
  2. Cada tasa se pasa a z dentro de (liga, posición) con medias y desvíos del periodo de entrenamiento.
  3. Índice = suma ponderada de los z según la posición (PESOS). Nota = 6.5 + 1.0 × índice estandarizado,
     entre 3 y 10 (escala parecida a la de las calificaciones de los sitios de estadísticas: 6.5 es un titular
     típico, 7.5 uno muy bueno, 8+ figura).
  "Completo" usa todos los componentes; "básico" solo los de lineups2 (goles, asistencias, tiros, tiros a puerta,
  atajadas y el +/− del equipo con el jugador en cancha) y sirve para 2023-2026 en las 23 ligas.

Variables por equipo y partido (con la alineación confirmada):
  - d_nota: nota media del XI titular menos la del XI habitual (los 11 más regulares de los últimos 10).
  - d_ataque / d_defensa: lo mismo para delanteros y medios / defensas y portero.
  - aus_mejor: nota del mejor titular habitual que no es titular (0 si no falta ninguno); aus_mejor_fuera si además
    no está en la lista (lesión o sanción), aus_mejor_banca si está en la banca (rotación).
  - n_aus_7: titulares habituales con nota ≥ 7 que no son titulares.
  - pérdida: suma de (nota del ausente − nota de quien entra en su lugar), en puntos de nota.
Prueba: logística con offset sobre la cuota de cierre, la de apertura y el modelo (sorpresas.prueba): ajusta en
temporadas anteriores y evalúa en la última. También para más de 2.5 goles con la cuota de goles.

Uso: python3 scripts/indice_jugadores.py            (calcula índices, variables y pruebas)
     python3 scripts/indice_jugadores.py --ranking  (solo la tabla de calificaciones actuales)
"""
from __future__ import annotations

import glob, json, math, sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
DATOS = RAIZ / "datos"
CACHE = DATOS / "espn_cache"
SALIDA = DATOS / "indice_jugadores"
sys.path.insert(0, str(RAIZ / "scripts"))
from sorpresas import prueba, _ajuste, logit  # noqa: E402
sys.path.insert(0, "/home/user/pronos/herramientas")
import eventos_espn as ee  # noqa: E402

XI = 0.0025              # decaimiento por día (vida media ≈ 280 días)
P90_PREVIA = 6.0         # partidos completos de previa hacia la media de la posición
NOTA_MEDIA, NOTA_ESC = 6.5, 1.0
NOTA_PREVIA, MIN_REL = 6.0, 600.0    # nota de quien casi no ha jugado; minutos para confiar a medias en la nota
FIN_ENTRENO = "2026-07-01"   # las medias y desvíos de referencia salen de antes de esta fecha
DETALLADAS = {"eng.1", "eng.2", "esp.1", "ita.1", "ger.1", "fra.1", "mex.1", "ned.1", "por.1", "bra.1", "arg.1", "usa.1"}

GRUPO = {"G": "POR"}
for c in ("CD", "CD-L", "CD-R", "SW", "LB", "RB", "LWB", "RWB", "D"):
    GRUPO[c] = "DEF"
for c in ("DM", "CM", "CM-L", "CM-R", "M", "LM", "RM", "AM", "AM-L", "AM-R"):
    GRUPO[c] = "MED"
for c in ("F", "CF", "CF-L", "CF-R", "RCF", "LCF", "LF", "RF", "LW", "RW", "ST"):
    GRUPO[c] = "DEL"

# componentes: nombre -> función de la fila del partido (cuentas del partido)
BASICOS = ["goles", "asist", "tiros", "tiros_puerta", "mas_menos"]
DETALLE = ["pases_clave", "pases_ok", "precision", "centros_ok", "largos_ok", "entradas_ok", "intercep", "despejes",
           "bloqueos", "toques", "faltas", "tarjetas"]
PORTERO = ["atajada_pct", "recibidos"]

# pesos por posición (criterio previo, sin ajustar a los resultados: la prueba de abajo dice si sirven)
PESOS = {
    "DEL": {"goles": .30, "tiros_puerta": .15, "tiros": .05, "asist": .10, "pases_clave": .15, "toques": .05,
            "precision": .03, "entradas_ok": .03, "intercep": .02, "mas_menos": .12},
    "MED": {"goles": .12, "tiros_puerta": .06, "asist": .10, "pases_clave": .16, "pases_ok": .10, "precision": .05,
            "largos_ok": .04, "entradas_ok": .10, "intercep": .07, "toques": .05, "faltas": -.03, "mas_menos": .12},
    "DEF": {"goles": .04, "asist": .05, "pases_clave": .06, "centros_ok": .04, "pases_ok": .08, "precision": .06,
            "entradas_ok": .14, "intercep": .12, "despejes": .08, "bloqueos": .07, "tarjetas": -.04, "mas_menos": .22},
    "POR": {"atajada_pct": .45, "recibidos": -.25, "precision": .05, "mas_menos": .25},
}
PESOS_BASICO = {
    "DEL": {"goles": .40, "tiros_puerta": .20, "tiros": .05, "asist": .15, "mas_menos": .20},
    "MED": {"goles": .25, "tiros_puerta": .15, "tiros": .05, "asist": .25, "mas_menos": .30},
    "DEF": {"goles": .10, "asist": .10, "tiros_puerta": .05, "mas_menos": .75},
    "POR": {"atajada_pct": .55, "recibidos": -.20, "mas_menos": .25},
}


def _minutos(r, js):
    if js and js.get("minutes"):
        return float(js["minutes"])
    if r["starter"]:
        return 68.0 if r["sub_out"] else 90.0
    if r["sub_in"]:
        return 15.0 if r["sub_out"] else 24.0
    return 0.0


def cargar_liga(lg):
    ids = {}
    for f in sorted((CACHE / lg).glob("ids*.json")):
        for x in json.load(open(f)):
            ids[x["eid"]] = x
    filas = []
    for e, x in ids.items():
        p = CACHE / lg / "lineups2" / f"{e}.json"
        if not p.exists():
            continue
        al = json.load(open(p))
        if not al:
            continue
        pj = CACHE / lg / "jug_stats" / f"{e}.json"
        js = {}
        if pj.exists():
            for t in json.load(open(pj)).values():
                js.update(t)
        det = bool(js) and sum(v.get("totalPasses", 0) for v in js.values()) > 200
        for r in al:
            j = js.get(str(r["pid"]), {})
            m = _minutos(r, j)
            gf, gc = (x["hg"], x["ag"]) if r["side"] == "home" else (x["ag"], x["hg"])
            filas.append({
                "liga": lg, "eid": e, "fecha": x["date"], "equipo": r["team_es"], "lado": r["side"], "pid": str(r["pid"]),
                "nombre": r["name"], "pos": r["pos"], "titular": bool(r["starter"]),
                "jugo": bool(r["starter"] or r["sub_in"]), "min": m, "det": det, "gf": gf, "gc": gc,
                "goles": r["g"], "asist": r["a"], "tiros": r["sh"], "tiros_puerta": r["sot"], "atajadas": r["sv"],
                "pases_clave": j.get("shotAssists", 0), "pases_ok": j.get("accuratePasses", 0),
                "pases": j.get("totalPasses", 0), "centros_ok": j.get("accurateCrosses", 0),
                "largos_ok": j.get("accurateLongBalls", 0), "entradas_ok": j.get("effectiveTackles", 0),
                "intercep": j.get("interceptions", 0), "despejes": j.get("effectiveClearance", 0),
                "bloqueos": j.get("blockedShots", 0), "toques": j.get("touches", 0),
                "faltas": j.get("foulsCommitted", 0), "tarjetas": j.get("yellowCards", 0) + 2 * j.get("redCards", 0),
                "tiros_recibidos": j.get("shotsFaced", 0), "recibidos": j.get("goalsConceded", 0),
            })
    d = pd.DataFrame(filas)
    if d.empty:
        return d
    # +/- del equipo con el jugador en cancha, aproximado: diferencia de goles del partido × minutos/90
    d["mas_menos"] = (d.gf - d.gc) * d["min"] / 90.0
    # tiros a puerta del rival para el portero cuando no hay detalle: atajadas + goles en contra
    d["tiros_recibidos"] = np.where(d.tiros_recibidos > 0, d.tiros_recibidos, d.atajadas + d.gc)
    d["recibidos"] = np.where(d.det, d.recibidos, d.gc * d["min"] / 90.0)
    return d.sort_values(["fecha", "eid"], kind="stable").reset_index(drop=True)


class Acum:
    """Sumas con decaimiento exponencial por jugador (todas las columnas a la vez)."""

    COLS = ["min", "min_det", "goles", "asist", "tiros", "tiros_puerta", "mas_menos", "pases_clave", "pases_ok",
            "pases", "centros_ok", "largos_ok", "entradas_ok", "intercep", "despejes", "bloqueos", "toques", "faltas",
            "tarjetas", "atajadas", "tiros_recibidos", "recibidos", "titular", "partidos"]

    def __init__(self):
        self.s = {}
        self.f = {}
        self.pos = defaultdict(lambda: defaultdict(float))

    def ver(self, pid, fecha):
        if pid not in self.s:
            return None
        return self.s[pid] * math.exp(-XI * (fecha - self.f[pid]))

    def sumar(self, pid, fecha, v):
        if pid in self.s:
            self.s[pid] = self.s[pid] * math.exp(-XI * (fecha - self.f[pid])) + v
        else:
            self.s[pid] = v.copy()
        self.f[pid] = fecha


def _vec(r):
    det = 1.0 if r.det else 0.0
    m = r.min
    return np.array([m, m * det, r.goles, r.asist, r.tiros, r.tiros_puerta, r.mas_menos, r.pases_clave, r.pases_ok,
                     r.pases, r.centros_ok, r.largos_ok, r.entradas_ok, r.intercep, r.despejes, r.bloqueos, r.toques,
                     r.faltas, r.tarjetas, r.atajadas, r.tiros_recibidos, r.recibidos, float(r.titular), 1.0])


IX = {c: i for i, c in enumerate(Acum.COLS)}


def tasas(v):
    """Tasas por 90 a partir del vector acumulado (sin encoger)."""
    m, md = v[IX["min"]], v[IX["min_det"]]
    t = {"min": m, "min_det": md}
    for c in ("goles", "asist", "tiros", "tiros_puerta", "mas_menos"):
        t[c] = 90 * v[IX[c]] / m if m > 0 else np.nan
    for c in ("pases_clave", "pases_ok", "centros_ok", "largos_ok", "entradas_ok", "intercep", "despejes", "bloqueos",
              "toques", "faltas", "tarjetas"):
        t[c] = 90 * v[IX[c]] / md if md > 0 else np.nan
    t["precision"] = v[IX["pases_ok"]] / v[IX["pases"]] if v[IX["pases"]] > 5 else np.nan
    tr = v[IX["tiros_recibidos"]]
    t["atajada_pct"] = v[IX["atajadas"]] / tr if tr > 3 else np.nan
    t["recibidos"] = 90 * v[IX["recibidos"]] / m if m > 0 else np.nan
    return t


def grupo_jugador(pos_hist):
    return max(pos_hist, key=pos_hist.get) if pos_hist else None


def construir(ligas):
    """Recorre cada liga en orden y devuelve (filas por jugador-partido con su nota previa, referencia)."""
    datos = {lg: cargar_liga(lg) for lg in ligas}
    datos = {k: v for k, v in datos.items() if not v.empty}
    # 1) referencia por (liga, grupo): medias y desvíos de las tasas de temporada de jugadores con ≥ 900 min
    ref = {}
    for lg, d in datos.items():
        d = d[d.fecha < FIN_ENTRENO].copy()
        d["grupo"] = d.pos.map(GRUPO)
        gp = d[d.titular & d.grupo.notna()].groupby("pid").grupo.agg(lambda s: s.value_counts().index[0])
        d["g"] = d.pid.map(gp)
        d["temp"] = d.fecha.str[:4] + np.where(d.fecha.str[5:7] >= "07", "b", "a")
        agg = d[d.g.notna() & d.jugo].groupby(["pid", "temp", "g"])
        filas = []
        for (pid, temp, g), x in agg:
            v = sum(_vec(r) for r in x.itertuples())
            if v[IX["min"]] < 900:
                continue
            t = tasas(v)
            t["g"] = g
            filas.append(t)
        if not filas:
            continue
        T = pd.DataFrame(filas)
        for g, x in T.groupby("g"):
            ref[(lg, g)] = {c: (float(x[c].mean()), float(x[c].std()) or 1.0)
                            for c in BASICOS + DETALLE + PORTERO if x[c].notna().sum() >= 15}
    # 2) recorrido cronológico: nota previa de cada jugador que aparece en la alineación
    out = []
    for lg, d in datos.items():
        A = Acum()
        posh = defaultdict(lambda: defaultdict(int))
        fechas = pd.to_datetime(d.fecha).map(lambda x: x.toordinal()).values
        d = d.assign(_f=fechas)
        for e, x in d.groupby("eid", sort=False):
            f = int(x._f.iloc[0])
            for r in x.itertuples():
                g = grupo_jugador(posh[r.pid]) or GRUPO.get(r.pos)
                v = A.ver(r.pid, f)
                fila = {"liga": lg, "eid": e, "fecha": r.fecha, "equipo": r.equipo, "pid": r.pid, "nombre": r.nombre,
                        "pos": r.pos, "grupo": g, "titular": r.titular, "jugo": r.jugo, "min": r.min}
                fila.update(calificar(lg, g, v, ref))
                out.append(fila)
            for r in x.itertuples():
                if r.titular and r.pos in GRUPO:
                    posh[r.pid][GRUPO[r.pos]] += 1
                if r.jugo:
                    A.sumar(r.pid, f, _vec(r))
    return pd.DataFrame(out), ref


def calificar(lg, g, v, ref):
    """Nota completa y básica a partir del acumulado previo del jugador (None si no hay referencia)."""
    res = {"min_prev": 0.0, "nota": np.nan, "nota_basica": np.nan, "titular_prev": 0.0}
    rf = ref.get((lg, g))
    if rf is None or g is None:
        return res
    if v is None:
        v = np.zeros(len(Acum.COLS))
    res["min_prev"] = float(v[IX["min"]])
    res["titular_prev"] = float(v[IX["titular"]] / v[IX["partidos"]]) if v[IX["partidos"]] > 0 else 0.0
    t = tasas(v)
    m, md = v[IX["min"]], v[IX["min_det"]]
    for nombre, pesos in (("nota", PESOS[g]), ("nota_basica", PESOS_BASICO[g])):
        z, wsum = 0.0, 0.0
        for c, w in pesos.items():
            if c not in rf:
                continue
            mu, sd = rf[c]
            base = md if c in DETALLE else m
            if c == "precision":
                n = v[IX["pases"]] / 40.0
            elif c == "atajada_pct":
                n = v[IX["tiros_recibidos"]] / 4.0
            else:
                n = base / 90.0
            val = t.get(c)
            val = mu if val is None or not np.isfinite(val) else val
            enc = (n * val + P90_PREVIA * mu) / (n + P90_PREVIA)      # encogida hacia la media del puesto
            z += w * (enc - mu) / sd
            wsum += abs(w)
        if wsum:
            res[nombre + "_z"] = z / wsum
    return res


def estandarizar(J):
    """Pasa el índice a nota: z del índice dentro de (liga, grupo, semestre) entre titulares con ≥ 900 minutos previos.

    Por semestre porque el índice completo se ensancha a medida que se juntan partidos con estadísticas detalladas
    (desde 2025-26): con la referencia fija de 2025-26, a fines de 2026 muchos jugadores topaban en 10. Solo usa la
    distribución de notas previas de ese semestre (la escala), no resultados."""
    for col in ("nota", "nota_basica"):
        zc = col + "_z"
        if zc not in J:
            continue
        J["sem"] = J.fecha.str[:4] + np.where(J.fecha.str[5:7] >= "07", "b", "a")
        base = J[J.titular & (J.min_prev >= 900)]
        st = base.groupby(["liga", "grupo", "sem"])[zc].agg(["mean", "std"])
        k = J.set_index(["liga", "grupo", "sem"]).index
        mu = st["mean"].reindex(k).values
        sd = st["std"].reindex(k).values
        bruta = NOTA_MEDIA + NOTA_ESC * (J[zc].values - mu) / sd
        # confiabilidad: con pocos minutos la nota se acerca a la de un suplente típico (NOTA_PREVIA)
        rel = J.min_prev.values / (J.min_prev.values + MIN_REL)
        J[col] = np.clip(NOTA_PREVIA + (bruta - NOTA_PREVIA) * rel, 3, 10)
    return J


def variables_equipo(J, col="nota"):
    """Una fila por (eid, equipo) con las variables de alineación ponderadas por nota."""
    out = []
    hist = defaultdict(list)   # equipo -> [(eid, {pid: titular})]
    for (lg, e), x in J.groupby(["liga", "eid"], sort=False):
        for eq, y in x.groupby("equipo"):
            h = hist[(lg, eq)]
            tit = y[y.titular]
            if len(h) >= 6 and 10 <= len(tit) <= 11 and tit[col].notna().mean() > 0.8:
                reg = defaultdict(float)
                for _, pl in h[-10:]:
                    for pid, st in pl.items():
                        reg[pid] += st
                xi = sorted(reg, key=lambda p: -reg[p])[:11]
                nota_act = y.set_index("pid")[col]
                gr = y.set_index("pid").grupo
                # nota del habitual: la más reciente que tenemos de él (si no está en la lista, de su último partido)
                ult = notas_recientes[(lg, eq)]
                n_hab = [ult.get(p, (np.nan, None))[0] for p in xi]
                g_hab = [ult.get(p, (np.nan, None))[1] for p in xi]
                ntit = tit.set_index("pid")[col].fillna(NOTA_PREVIA)
                lista = set(y.pid)
                aus = [(p, ult.get(p, (np.nan, None))[0]) for p in xi if p not in set(tit.pid)]
                aus = [(p, n) for p, n in aus if np.isfinite(n)]
                fila = {"liga": lg, "eid": e, "equipo": eq,
                        "nota_xi": float(ntit.mean()), "nota_hab": float(np.nanmean(n_hab)),
                        "n_aus": len(aus),
                        "aus_mejor": max([n for _, n in aus], default=NOTA_PREVIA) - NOTA_PREVIA,
                        "aus_mejor_fuera": max([n for p, n in aus if p not in lista], default=NOTA_PREVIA) - NOTA_PREVIA,
                        "aus_mejor_banca": max([n for p, n in aus if p in lista], default=NOTA_PREVIA) - NOTA_PREVIA,
                        "n_aus_7": sum(n >= 7.0 for _, n in aus)}
                fila["d_nota"] = fila["nota_xi"] - fila["nota_hab"]
                for lin, gs in (("ataque", {"DEL", "MED"}), ("defensa", {"DEF", "POR"})):
                    a = [float(ntit[p]) for p in tit.pid if gr.get(p) in gs]
                    b = [n for n, g in zip(n_hab, g_hab) if g in gs]
                    fila[f"d_{lin}"] = (np.nanmean(a) - np.nanmean(b)) if a and b else 0.0
                # pérdida: nota de los habituales ausentes menos la de quienes entran por ellos
                nuevos = [float(ntit[p]) for p in tit.pid if p not in xi]
                fila["perdida"] = (sum(n for _, n in aus) - sum(nuevos[:len(aus)])) if aus else 0.0
                out.append(fila)
            pl = {r.pid: int(r.titular) for r in y.itertuples()}
            h.append((e, pl))
            for r in y.itertuples():
                if np.isfinite(getattr(r, col)):
                    notas_recientes[(lg, eq)][r.pid] = (getattr(r, col), r.grupo)
    return pd.DataFrame(out)


notas_recientes = defaultdict(dict)


def tabla_mercado():
    """Partidos de sorpresas/tabla.csv.gz cruzados con el evento de ESPN (mismo criterio que alineacion_impacto)."""
    t = pd.read_csv(DATOS / "sorpresas" / "tabla.csv.gz", low_memory=False,
                    usecols=["league", "date", "home", "away", "hg", "ag", "y", "m1", "mx", "m2", "o1", "o2", "ox",
                             "enst_1", "enst_x", "enst_2", "season", "ou_o", "ou_u", "ou_open_o", "ou_open_u"])
    slug = {k: v for k, v in ee.SLUG.items() if k not in {"CIT", "FAC", "SCC"}}
    t = t[t.league.isin(slug)].copy()
    filas = []
    for cod, lg in slug.items():
        ids = {}
        for f in sorted((CACHE / lg).glob("ids*.json")):
            for x in json.load(open(f)):
                ids[x["eid"]] = x
        if not ids:
            continue
        mapa = {}
        p = CACHE / lg / "names.json"
        if p.exists():
            mapa = json.loads(p.read_text(encoding="utf-8"))
        por_m = defaultdict(list)
        for x in ids.values():
            por_m[(x["hg"], x["ag"])].append(x)
        for r in t[t.league == cod].itertuples():
            cands = [x for x in por_m.get((int(r.hg), int(r.ag)), [])
                     if abs((pd.Timestamp(x["date"]) - pd.Timestamp(r.date)).days) <= 1]
            el, ev_ = mapa.get(r.home, r.home), mapa.get(r.away, r.away)
            best, s = None, 0
            for x in cands:
                q = min(ee._parecido(el, x["home_es"]), ee._parecido(ev_, x["away_es"]))
                if q > s:
                    best, s = x, q
            if best is not None and s >= 0.6:
                filas.append((r.Index, lg, best["eid"], best["home_es"], best["away_es"]))
    cr = pd.DataFrame(filas, columns=["i", "liga", "eid", "home_es", "away_es"]).set_index("i")
    return t.join(cr, how="inner")


def main(reusar=False):
    SALIDA.mkdir(parents=True, exist_ok=True)
    if reusar:   # solo vuelve a escalar las notas a partir de los índices ya calculados
        J = pd.read_csv(SALIDA / "jugador_partido.csv.gz", dtype={"eid": str, "pid": str}, low_memory=False)
    else:
        ligas = sorted({v for k, v in ee.SLUG.items() if k not in {"CIT", "FAC", "SCC"}}
                       & {p.name for p in CACHE.iterdir() if (p / "lineups2").exists()})
        J, ref = construir(ligas)
    J = estandarizar(J)
    J.to_csv(SALIDA / "jugador_partido.csv.gz", index=False)
    print("jugador-partido:", len(J), flush=True)
    V = {}
    for col in ("nota", "nota_basica"):
        notas_recientes.clear()
        V[col] = variables_equipo(J, col)
        V[col].to_csv(SALIDA / f"equipos_{col}.csv.gz", index=False)
    print("variables:", {k: len(v) for k, v in V.items()}, flush=True)


def _rps(p1, px, p2, y):
    c1, c2 = p1, p1 + px
    return ((c1 - (y == 0)) ** 2 + (c2 - (y <= 1)) ** 2) / 2


def probar(col, solo_detalladas=False, desde=None):
    """Cruza las variables con cuotas y modelo y corre las pruebas; devuelve un dict de resultados."""
    V = pd.read_csv(SALIDA / f"equipos_{col}.csv.gz", dtype={"eid": str})
    T = tabla_mercado()
    T["eid"] = T.eid.astype(str)
    if solo_detalladas:
        T = T[T.liga.isin(DETALLADAS)]
    if desde:
        T = T[T.date >= desde]
    vars_ = ["d_nota", "d_ataque", "d_defensa", "aus_mejor", "aus_mejor_fuera", "aus_mejor_banca", "n_aus_7",
             "perdida", "n_aus"]
    Vh = V.set_index(["eid", "equipo"])[vars_]
    Vh = Vh[~Vh.index.duplicated()]
    # variables viejas (conteos, alineacion_impacto) para comparar en las mismas filas
    viejo = pd.read_csv(DATOS / "alineacion_impacto" / "tabla_equipos.csv.gz", dtype={"eid": str},
                        usecols=["eid", "equipo", "xi_aus", "top3_fuera_lista", "valor_aus"])
    viejo = viejo.drop_duplicates(["eid", "equipo"]).set_index(["eid", "equipo"])
    filas = []
    for lado, eqc, rvc, pm, pmod, po, gana, gf, gc in (
            ("L", "home_es", "away_es", "m1", "enst_1", "o1", 0, "hg", "ag"),
            ("V", "away_es", "home_es", "m2", "enst_2", "o2", 2, "ag", "hg")):
        a = T[["eid", "liga", eqc, rvc, pm, pmod, po, "y", gf, gc, "season", "date"]].rename(
            columns={eqc: "equipo", rvc: "rival", pm: "p_gana", pmod: "p_gana_mod", po: "p_gana_open", gf: "gf", gc: "gc"})
        a["gana"] = (a.y == gana).astype(int)
        a["lado"] = lado
        a = a.join(Vh, on=["eid", "equipo"]).join(Vh.add_prefix("rv_"), on=["eid", "rival"])
        a = a.join(viejo, on=["eid", "equipo"]).join(viejo.add_prefix("rv_"), on=["eid", "rival"])
        filas.append(a)
    D = pd.concat(filas, ignore_index=True)
    D = D[D.d_nota.notna() & D.rv_d_nota.notna()].copy()
    for v in vars_ + ["xi_aus", "top3_fuera_lista", "valor_aus"]:
        D["dif_" + v] = D[v] - D["rv_" + v]
    res = {"col": col, "n_equipo_partido": int(len(D)), "n_partidos": int(D.eid.nunique()),
           "temporadas": D.groupby("season").size().to_dict(), "ligas": sorted(D.liga.unique().tolist())}
    # 1) tamaño del efecto: el mejor ausente (individual) y la diferencia de nota del XI (conjunto)
    def tabla(c, cortes):
        g = D.assign(b=pd.cut(D[c], cortes, right=False)).groupby("b", observed=True)
        x = g.agg(n=("gana", "size"), real=("gana", "mean"), mercado=("p_gana", "mean"), modelo=("p_gana_mod", "mean"),
                  gf=("gf", "mean"), gc=("gc", "mean"))
        x["real_menos_mercado"] = x.real - x.mercado
        x["real_menos_modelo"] = x.real - x.modelo
        return x.round(3).reset_index().astype({"b": str}).to_dict("records")
    res["por_mejor_ausente_fuera"] = tabla("aus_mejor_fuera", [-9, 0.01, 0.75, 1.25, 1.75, 9])
    res["por_mejor_ausente_banca"] = tabla("aus_mejor_banca", [-9, 0.01, 0.75, 1.25, 1.75, 9])
    res["por_d_nota"] = tabla("d_nota", [-9, -0.3, -0.15, -0.05, 0.05, 9])
    res["por_dif_d_nota"] = tabla("dif_d_nota", [-9, -0.3, -0.1, 0.1, 0.3, 9])
    # 2) ¿agrega información? (fuera de muestra: última temporada)
    pruebas = []
    cand = vars_ + ["dif_" + v for v in vars_] + ["xi_aus", "top3_fuera_lista", "valor_aus", "dif_xi_aus",
                                                  "dif_top3_fuera_lista", "dif_valor_aus"]
    for f in cand:
        for base, c in (("cierre", "p_gana"), ("apertura", "p_gana_open"), ("modelo", "p_gana_mod")):
            try:
                r = prueba(D, c, "gana", f, f)
            except np.linalg.LinAlgError:
                r = None
            if r:
                r["base"] = base
                pruebas.append(r)
    res["pruebas_1x2"] = pruebas
    # 3) goles: más de 2.5 con la cuota de goles; variables del partido = suma de ambos equipos
    G = T.copy()
    G["over"] = ((G.hg + G.ag) > 2.5).astype(int)
    inv = 1 / G.ou_o + 1 / G.ou_u
    G["p_over"] = (1 / G.ou_o) / inv
    invo = 1 / G.ou_open_o + 1 / G.ou_open_u
    G["p_over_open"] = (1 / G.ou_open_o) / invo
    hv = Vh.add_prefix("h_")
    av = Vh.add_prefix("a_")
    G = G.join(hv, on=["eid", "home_es"]).join(av, on=["eid", "away_es"])
    G = G[G.h_d_nota.notna() & G.a_d_nota.notna()].copy()
    G["ataque_ambos"] = G.h_d_ataque + G.a_d_ataque
    G["defensa_ambos"] = G.h_d_defensa + G.a_d_defensa
    G["ataque_menos_defensa"] = G.ataque_ambos - G.defensa_ambos
    G["aus_ambos"] = G.h_aus_mejor_fuera.clip(lower=0) + G.a_aus_mejor_fuera.clip(lower=0)
    pg = []
    for f in ["ataque_ambos", "defensa_ambos", "ataque_menos_defensa", "aus_ambos"]:
        for base, c in (("cierre", "p_over"), ("apertura", "p_over_open")):
            r = prueba(G, c, "over", f, f)
            if r:
                r["base"] = base
                pg.append(r)
    res["pruebas_goles"] = pg
    res["n_partidos_goles"] = int(len(G))
    # 4) efecto por unidad frente al cierre y al modelo (todo el periodo)
    efec = {}
    for f in ["aus_mejor_fuera", "aus_mejor_banca", "d_nota", "dif_d_nota", "perdida", "dif_perdida", "n_aus_7"]:
        for base in ("p_gana", "p_gana_mod"):
            s_ = D[[base, "gana", f]].dropna()
            if len(s_) < 300:
                continue
            b, se = _ajuste(s_.gana.values.astype(float), logit(s_[base].values), s_[f].values.astype(float))
            p = s_[base].values
            dp = np.mean(1 / (1 + np.exp(-(logit(p) + b[0] + b[1]))) - 1 / (1 + np.exp(-(logit(p) + b[0]))))
            efec[f"{f}|{base}"] = {"coef_logit": round(float(b[1]), 3), "z": round(float(b[1] / se[1]), 1),
                                    "pp_por_unidad": round(100 * float(dp), 2), "n": int(len(s_))}
    res["efecto_por_unidad"] = efec
    D.to_csv(SALIDA / f"tabla_{col}{'_det' if solo_detalladas else ''}.csv.gz", index=False)
    return res


def ranking(J, n=40):
    """Calificación actual: la última nota de cada jugador con ≥ 900 minutos previos y partido en los últimos 45 días."""
    J = J.sort_values("fecha")
    ult = J.groupby("pid").tail(1)
    lim = (pd.Timestamp(J.fecha.max()) - pd.Timedelta(days=45)).strftime("%Y-%m-%d")
    ult = ult[(ult.fecha >= lim) & (ult.min_prev >= 900)]
    return ult.sort_values("nota", ascending=False)


if __name__ == "__main__":
    if "--probar" in sys.argv:
        out = {"basico_23_ligas": probar("nota_basica"),
               "completo_12_ligas": probar("nota", solo_detalladas=True, desde="2025-08-01")}
        json.dump(out, open(SALIDA / "resumen.json", "w"), ensure_ascii=False, indent=1, default=str)
        print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    else:
        main(reusar="--reusar" in sys.argv)
