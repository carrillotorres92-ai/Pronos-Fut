"""Impacto de la alineación en el resultado (9-dic-2026, a pedido del usuario).

Pregunta: ¿cuánto cambia el resultado cuando no juegan los mejores jugadores de un equipo o cuando alguien juega
fuera de su posición habitual?, ¿y cuánto de eso ya está en la cuota de cierre y en el modelo?

Datos: alineaciones de ESPN en caché (datos/espn_cache/<liga>/lineups2, 2023-2026, solo ligas) y la tabla de
datos/sorpresas/tabla.csv.gz (cuotas de cierre y apertura, modelo walk-forward enst_*).
Para cada equipo y partido, con SOLO partidos anteriores:
  - valor ofensivo de cada jugador: goles + 0.7·asistencias + 0.2·tiros a puerta con decaimiento temporal, como
    parte del total del equipo; los 3 mejores con presencia reciente (jugó en alguno de los últimos 5) = "top 3".
  - regularidad: titularidades en los últimos 10; los 11 más regulares = "XI habitual".
  - posición habitual: mediana de la "profundidad" de sus posiciones de titular (portero 0, central 1, lateral 1.5,
    contención 2, medio 2.5, medio por banda 3, mediapunta 3.5, extremo 4, delantero 4.5).
Variables del partido: top 3 sin ser titular (en banca o fuera de la lista), valor ofensivo que falta, titulares
del XI habitual ausentes, titulares fuera de posición (|Δ profundidad| ≥ 1.5), medios o delanteros jugando de
defensa, portero suplente. Se prueban contra el mercado y el modelo con la logística con offset de sorpresas.py.

Uso: python3 scripts/alineacion_impacto.py
"""
import glob, json, sys
from pathlib import Path
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
DATOS = RAIZ / "datos"
sys.path.insert(0, str(RAIZ / "scripts"))
from sorpresas import prueba, _ajuste, logit  # noqa: E402
sys.path.insert(0, "/home/user/pronos/herramientas")
import eventos_espn as ee  # noqa: E402

XI_DEC = 0.0019
PROF = {"G": 0, "CD": 1, "CD-L": 1, "CD-R": 1, "SW": 1, "LB": 1.5, "RB": 1.5, "LWB": 1.5, "RWB": 1.5, "D": 1,
        "DM": 2, "CM": 2.5, "CM-L": 2.5, "CM-R": 2.5, "M": 2.5, "LM": 3, "RM": 3, "AM": 3.5, "AM-L": 3.5,
        "AM-R": 3.5, "LF": 4, "RF": 4, "LW": 4, "RW": 4, "F": 4.5, "CF": 4.5, "CF-L": 4.5, "CF-R": 4.5,
        "RCF": 4.5, "LCF": 4.5, "ST": 4.5}
LIGAS = {k: v for k, v in ee.SLUG.items() if k not in {"CIT", "FAC", "SCC"}}


def cargar_liga(slug):
    ids = []
    for f in sorted(glob.glob(str(DATOS / "espn_cache" / slug / "ids*.json"))):
        ids += json.load(open(f))
    ev = pd.DataFrame(ids).drop_duplicates("eid")
    plant = {}
    for e in ev.eid:
        p = DATOS / "espn_cache" / slug / "lineups2" / f"{e}.json"
        if p.exists():
            r = json.load(open(p))
            if r:
                plant[e] = r
    ev = ev[ev.eid.isin(plant)].copy()
    # orden cronológico por fecha: las cachés de 2023-2025 no traen hora ("ko"), y ordenar por ella ponía
    # 2026 antes que los años anteriores (corregido el 9-dic-2026)
    ev["ko"] = ev.get("ko", pd.Series(index=ev.index, dtype=object)).fillna(ev.date + "T12:00Z")
    return ev.sort_values(["date", "ko"], kind="stable"), plant


def indices(ev, plant):
    """Una fila por (eid, equipo) con las variables de alineación; solo información anterior."""
    hist = {}      # equipo -> lista de partidos [(fecha, {pid: dict})]
    out = []
    for e in ev.itertuples():
        por_eq = {}
        for r in plant[e.eid]:
            por_eq.setdefault(r["team_es"], []).append(r)
        for eq, rows in por_eq.items():
            h = hist.setdefault(eq, [])
            st = [r for r in rows if r["starter"]]
            if len(h) >= 8 and 10 <= len(st) <= 11:
                fecha = pd.Timestamp(e.date)
                prod, tot = {}, 1e-9
                for d, pl in h:
                    w = np.exp(-XI_DEC * (fecha - d).days)
                    for pid, x in pl.items():
                        v = w * x["prod"]
                        prod[pid] = prod.get(pid, 0) + v
                        tot += v
                reg, prof = {}, {}
                for d, pl in h[-10:]:
                    for pid, x in pl.items():
                        reg[pid] = reg.get(pid, 0) + x["st"] / 10
                for d, pl in h[-30:]:
                    for pid, x in pl.items():
                        if x["st"] and x["prof"] is not None:
                            prof.setdefault(pid, []).append(x["prof"])
                recientes = {pid for d, pl in h[-5:] for pid, x in pl.items() if x["jugo"]}
                anterior = {pid for pid, x in h[-1][1].items() if x["st"]}
                share = {p: v / tot for p, v in prod.items()}
                top = sorted((p for p in share if p in recientes), key=lambda p: -share[p])[:3]
                xi = sorted(reg, key=lambda p: -reg[p])[:11]
                tit = {r["pid"] for r in st}
                lista = {r["pid"] for r in rows}
                fuera = defensa_improv = 0
                for r in st:
                    pr, hab = PROF.get(r["pos"]), prof.get(r["pid"], [])
                    if pr is None or len(hab) < 3:
                        continue
                    m = float(np.median(hab))
                    if abs(pr - m) >= 1.5 and pr > 0 and m > 0:
                        fuera += 1
                        if pr <= 1.5 and m >= 2.5:
                            defensa_improv += 1
                gk = [r["pid"] for r in st if r["pos"] == "G"]
                out.append({
                    "eid": e.eid, "equipo": eq, "lado": rows[0]["side"],
                    "top3_aus": sum(p not in tit for p in top),
                    "top3_banca": sum(p not in tit and p in lista for p in top),
                    "top3_fuera_lista": sum(p not in lista for p in top),
                    "top1_aus": int(bool(top) and top[0] not in tit),
                    "valor_aus": sum(share[p] for p in share if p in recientes and p not in tit and reg.get(p, 0) >= 0.3),
                    "xi_aus": sum(p not in tit for p in xi),
                    "xi_aus_nuevas": sum(p not in tit and p in anterior for p in xi),
                    "fuera_pos": fuera, "defensa_improv": defensa_improv,
                    "portero_suplente": int(bool(gk) and reg.get(gk[0], 0) < 0.5),
                })
            pl = {}
            for r in rows:
                pl[r["pid"]] = {"st": int(r["starter"]), "jugo": bool(r["starter"] or r["sub_in"]),
                                "prof": PROF.get(r["pos"]) if r["starter"] else None,
                                "prod": r["g"] + 0.7 * r["a"] + 0.2 * r["sot"]}
            h.append((pd.Timestamp(e.date), pl))
    return pd.DataFrame(out)


def main():
    t = pd.read_csv(DATOS / "sorpresas" / "tabla.csv.gz", low_memory=False,
                    usecols=["league", "date", "home", "away", "hg", "ag", "y", "m1", "mx", "m2", "o1", "o2",
                             "enst_1", "enst_x", "enst_2", "season", "odds_over25" if False else "date"])
    t = t[t.league.isin(LIGAS)].copy()
    filas = []
    for cod, slug in LIGAS.items():
        if not (DATOS / "espn_cache" / slug / "lineups2").exists():
            continue
        ev, plant = cargar_liga(slug)
        if ev.empty:
            continue
        I = indices(ev, plant)
        evd = ev.set_index("eid")
        # cruce partido de la tabla <-> evento ESPN (fecha ±1, marcador, nombres; mismo criterio que eventos_espn)
        mapa = {}
        p = DATOS / "espn_cache" / slug / "names.json"
        if p.exists():
            mapa = json.loads(p.read_text(encoding="utf-8"))
        por_m = {}
        for r in ev.itertuples():
            por_m.setdefault((r.hg, r.ag), []).append(r)
        tl = t[t.league == cod]
        for r in tl.itertuples():
            cands = [x for x in por_m.get((int(r.hg), int(r.ag)), [])
                     if abs((pd.Timestamp(x.date) - pd.Timestamp(r.date)).days) <= 1]
            el, ev_ = mapa.get(r.home, r.home), mapa.get(r.away, r.away)
            best, s = None, 0
            for x in cands:
                q = min(ee._parecido(el, x.home_es), ee._parecido(ev_, x.away_es))
                if q > s:
                    best, s = x, q
            if best is not None and s >= 0.6:
                filas.append((r.Index, best.eid, best.home_es, best.away_es))
        print(cod, slug, len(ev), "partidos ESPN,", len(I), "equipo-partido con índices,", len(tl), "en tabla", flush=True)
        I.to_csv(DATOS / "alineacion_impacto" / f"idx_{slug}.csv.gz", index=False)
    cr = pd.DataFrame(filas, columns=["i", "eid", "home_es", "away_es"]).set_index("i")
    t = t.join(cr, how="inner")
    I = pd.concat([pd.read_csv(f, dtype={"eid": str}) for f in glob.glob(str(DATOS / "alineacion_impacto" / "idx_*.csv.gz"))])
    t["eid"] = t.eid.astype(str)
    # una fila por equipo: variables propias y del rival, resultado del equipo
    vars_ = ["top3_aus", "top3_banca", "top3_fuera_lista", "top1_aus", "valor_aus", "xi_aus", "xi_aus_nuevas",
             "fuera_pos", "defensa_improv", "portero_suplente"]
    Ih = I.set_index(["eid", "equipo"])
    eq_rows = []
    for lado, eqc, rvc, pm, pmod, po, gana, gf, gc in (
            ("L", "home_es", "away_es", "m1", "enst_1", "o1", 0, "hg", "ag"),
            ("V", "away_es", "home_es", "m2", "enst_2", "o2", 2, "ag", "hg")):
        a = t[["eid", eqc, rvc, pm, pmod, po, "mx", "y", gf, gc, "season", "league", "date"]].rename(
            columns={eqc: "equipo", rvc: "rival", pm: "p_gana", pmod: "p_gana_mod", po: "p_gana_open", gf: "gf", gc: "gc"})
        a["gana"] = (a.y == gana).astype(int)
        a["no_pierde"] = (a.y.isin([gana, 1])).astype(int)
        a["lado"] = lado
        a = a.join(Ih[vars_], on=["eid", "equipo"]).join(Ih[vars_].add_prefix("rv_"), on=["eid", "rival"])
        eq_rows.append(a)
    D = pd.concat(eq_rows, ignore_index=True)
    D = D[D.top3_aus.notna()].copy()
    D["deriva"] = D.p_gana - D.p_gana_open
    D.to_csv(DATOS / "alineacion_impacto" / "tabla_equipos.csv.gz", index=False)
    print(len(D), "equipo-partido con alineación y cuotas")
    res = {"n_equipo_partido": int(len(D)), "n_partidos": int(D.eid.nunique()),
           "ligas": sorted(D.league.unique().tolist())}

    # 1) tamaños de efecto: real vs mercado vs modelo por número de ausencias
    def tabla(col, cortes):
        g = D.assign(b=pd.cut(D[col], cortes, right=False)).groupby("b", observed=True)
        x = g.agg(n=("gana", "size"), real=("gana", "mean"), mercado=("p_gana", "mean"), modelo=("p_gana_mod", "mean"),
                  apertura=("p_gana_open", "mean"), gf=("gf", "mean"), gc=("gc", "mean"))
        x["real_menos_mercado"] = x.real - x.mercado
        x["real_menos_modelo"] = x.real - x.modelo
        return x.round(3).reset_index().astype({"b": str}).to_dict("records")
    res["por_top3_ausentes"] = tabla("top3_aus", [0, 1, 2, 3, 4])
    res["por_top3_fuera_lista"] = tabla("top3_fuera_lista", [0, 1, 2, 4])
    res["por_top3_banca"] = tabla("top3_banca", [0, 1, 2, 4])
    res["por_xi_ausentes"] = tabla("xi_aus", [0, 1, 2, 3, 4, 6, 12])
    res["por_fuera_pos"] = tabla("fuera_pos", [0, 1, 2, 3, 12])
    res["por_defensa_improv"] = tabla("defensa_improv", [0, 1, 2, 12])
    res["por_portero_suplente"] = tabla("portero_suplente", [0, 1, 2])
    res["por_valor_aus"] = tabla("valor_aus", [0, 0.05, 0.15, 0.30, 0.5, 2])
    # 2) ¿agrega información al mercado (cierre / apertura) y al modelo? (fuera de muestra: última temporada)
    D["dif_top3"] = D.top3_aus - D.rv_top3_aus
    D["dif_xi"] = D.xi_aus - D.rv_xi_aus
    D["dif_fuera_pos"] = D.fuera_pos - D.rv_fuera_pos
    D["dif_valor"] = D.valor_aus - D.rv_valor_aus
    pruebas = []
    for f in vars_ + ["rv_top3_aus", "rv_xi_aus", "rv_fuera_pos", "dif_top3", "dif_xi", "dif_fuera_pos", "dif_valor"]:
        for base, col in (("cierre", "p_gana"), ("apertura", "p_gana_open"), ("modelo", "p_gana_mod")):
            try:
                r = prueba(D, col, "gana", f, f)
            except np.linalg.LinAlgError:
                r = None
            if r:
                r["base"] = base
                pruebas.append(r)
    res["pruebas"] = pruebas
    # 3) puntos de probabilidad que vale cada variable frente al modelo (ajuste en todo, con el modelo de offset)
    efec = {}
    for f in ["top3_aus", "top1_aus", "xi_aus", "fuera_pos", "defensa_improv", "portero_suplente", "dif_top3", "dif_xi"]:
        for base in ("p_gana_mod", "p_gana", "p_gana_open"):
            s = D[[base, "gana", f]].dropna()
            try:
                b, se = _ajuste(s.gana.values.astype(float), logit(s[base].values), s[f].values.astype(float))
            except np.linalg.LinAlgError:
                continue
            p = s[base].values
            # cambio medio en puntos porcentuales por cada unidad de la variable (en p ~ base)
            dp = np.mean(1 / (1 + np.exp(-(logit(p) + b[0] + b[1]))) - 1 / (1 + np.exp(-(logit(p) + b[0]))))
            efec[f"{f}|{base}"] = {"coef_logit": round(float(b[1]), 3), "z": round(float(b[1] / se[1]), 1),
                                    "pp_por_unidad": round(100 * float(dp), 2), "n": int(len(s))}
    res["efecto_por_unidad"] = efec
    json.dump(res, open(DATOS / "alineacion_impacto" / "resumen.json", "w"), ensure_ascii=False, indent=1, default=str)
    print(json.dumps(res, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
