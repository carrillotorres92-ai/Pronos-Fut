#!/usr/bin/env python3
"""Pronósticos por jugador con las alineaciones de ESPN (alineaciones.py).

Reparte lo que el modelo espera de cada equipo entre sus jugadores, según la parte que
cada uno ha tenido de la producción del equipo cuando es titular:

    tiros esperados       = parte de tiros del jugador     × tiros esperados del equipo
    tiros a puerta        = parte de tiros a puerta        × tiros a puerta esperados del equipo
    goles (λ del jugador) = parte de goles                 × goles esperados del equipo
    P(anota)              = 1 − exp(−λ del jugador)
    atajadas del portero  = su tasa de atajada × tiros a puerta esperados del rival

Cada parte se encoge hacia la media de su posición (delantero, medio, defensa) con una
previa de A_* unidades del equipo (la de goles, hacia lo que dicen sus tiros a puerta), y cada tasa de atajada hacia la de la liga: con pocos
partidos el jugador queda cerca de lo típico de su puesto. Pesos con decaimiento temporal.
Todo es "si es titular": la alineación se confirma ~60 min antes del partido, después de
publicar. Se marca "duda" al titular habitual que no jugó el partido anterior del equipo.

"Principales" = delanteros y medios titulares habituales (titular en ≥ 50% de los últimos
8 partidos del equipo); se publican los N_PRINCIPALES con más tiros a puerta esperados.
"""
from __future__ import annotations

from collections import defaultdict

import numpy as np
import pandas as pd

XI_J = 0.003          # decaimiento por día (vida media ≈ 230 días)
# Previas (en tiros / tiros a puerta / goles del equipo). Backtest oct-2026 (Premier y LaLiga,
# ago-2025 a oct-2026, 10,971 titulares): A_G 5 → 20 calibra mejor P(anota) en los tramos
# altos (log loss +2.3% → +3.0% sobre la media de la posición).
# 5-nov-2026: la parte de goles ya no se encoge hacia la media de la posición sino hacia lo que
# predicen los tiros a puerta del propio jugador (su parte de tiros a puerta, ya encogida, × la
# conversión de su posición), con A_G 20 → 40. La media de la posición subestimaba a los goleadores
# (publicados: 19.5% previsto vs 20.6% real; medios 14.6% vs 16.0%; en vivo 18.9% vs 24.9%).
# Walk-forward ago-2025 a oct-2026, 11 competiciones, 38,749 titulares (24,135 publicables):
# log loss de los publicables −0.87% en la prueba feb–oct 2026 (IC −1.19% a −0.55%, bootstrap por
# semana) y −0.49% en el entrenamiento; previsto 20.7% vs 21.4% real.
A_SH, A_SOT, A_G = 30.0, 12.0, 40.0
# La tasa de atajada de cada portero no predijo mejor que la de la liga (log loss −0.1%): se
# usa la de la liga; las atajadas esperadas dependen de los tiros a puerta del rival.
A_SV = 1e9
N_REG, MIN_REG = 8, 0.5
N_PRINCIPALES = 4
# Probabilidad de ser titular según la regularidad (titular en los últimos 8) y si jugó el
# partido anterior. Frecuencias del backtest oct-2026 (Premier, LaLiga, Liga MX; 12,622
# casos): sin duda 62% / 76% / 85% para regularidad 50–62% / 63–87% / 88–100%; con duda
# (no jugó el anterior) 15% / 27%.
P_TITULAR_POR = {False: ((0.625, 0.62), (0.875, 0.76), (1.01, 0.85)), True: ((0.625, 0.15), (1.01, 0.27))}
# 30-nov-2026: recalibrada con el registro en vivo (oct–nov 2026, ligas, 5,531 delanteros y medios principales sin
# duda): previsto 62/76/85% → real 53/68/82% (952 / 1,750 / 2,813 casos). Los porteros siguen con la tabla anterior
# (en vivo 80% previsto, 82% real). Con duda hay pocos casos (16): 27% → 23%.
# 3-dic-2026: buena parte de esa caída venía de la jornada posterior a la fecha FIFA (real/previsto 0.76 en 1,280
# casos; fuera de esa semana 0.96–0.99). Con la tabla del 30-nov, los casos nuevos quedaron cortos (1.07, 230), así
# que la tabla sube 5% y la semana tras la fecha FIFA va aparte (FACTOR_TRAS_FIFA).
P_TITULAR = {False: ((0.625, 0.555), (0.875, 0.71), (1.01, 0.855)), True: ((0.625, 0.15), (1.01, 0.23))}
# Primer partido de liga después de una ventana de selecciones (sin partido de club en 9+ días y con partidos de la
# Liga de Naciones en medio): vuelven los seleccionados cansados o tocados. Real/previsto 0.76; encogido a 0.80.
FACTOR_TRAS_FIFA = 0.80


# Copas (18-nov-2026): los equipos rotan y la regularidad sale de la liga. Registro en vivo oct–nov 2026,
# titulares habituales sin duda: Copa del Rey 10% titulares (previsto 76%, 125 casos), Carabao 40% (81%, 60),
# Europa League 67% (76%, 159), Champions 70% (78%, 212); en las ligas, previsto 77–80% y real 73–83%.
# Factor encogido hacia 1 por lo pocos casos; solo cambia P(titular), no los mercados "si es titular".
# 30-nov-2026: recalculado sobre la nueva tabla de liga con todo el registro de copas (oct–nov 2026): real / previsto
# Copa del Rey 0.11/0.71, Carabao 0.40/0.76, Champions 0.59/0.67, Europa League 0.52/0.65, Conference 0.61/0.66
# (la Conference no tenía factor).
FACTOR_TITULAR = {"CDR": 0.15, "CRB": 0.55, "CIT": 0.60, "FAC": 0.60, "SCC": 0.70, "UCL": 0.89, "UEL": 0.80, "UECL": 0.92}

# Tiros por jugador (30-nov-2026): en el registro en vivo (4,844 titulares, oct–nov 2026) el modelo esperaba 1.75 tiros
# y hubo 1.89, y la dispersión es mayor que la de Poisson. Validación cruzada por semanas: escala ×1.08 y binomial
# negativa con r = 13 calibran las líneas (4+ tiros: 15.5% previsto y real; antes 12.4%) y mejoran el log loss
# +1.0% (3+), +1.5% (4+) y +2.3% (5+). En tiros a puerta el cambio no mejora (±0.2%): siguen con Poisson.
ESCALA_TIROS, R_TIROS = 1.08, 13.0


def p_tiros(media: float, k: int) -> float:
    """P(k o más tiros) con binomial negativa de dispersión R_TIROS."""
    from scipy.stats import nbinom
    mu = max(float(media), 1e-6)
    return float(1 - nbinom.cdf(k - 1, R_TIROS, R_TIROS / (R_TIROS + mu)))


def p_titular(reg: float, duda: bool, liga: str | None = None, portero: bool = False) -> float:
    return _p_titular(reg, duda, P_TITULAR_POR if portero else P_TITULAR) * FACTOR_TITULAR.get(str(liga).upper(), 1.0)


def _p_titular(reg: float, duda: bool, tabla=P_TITULAR) -> float:
    for tope, p in tabla[bool(duda)]:
        if reg < tope:
            return p
    return tabla[bool(duda)][-1][1]

DEF = {"LB", "RB", "LWB", "RWB", "SW", "D"}
DEL = {"F", "LF", "RF", "ST", "FW", "LW", "RW", "RCF", "LCF"}


def grupo(pos: str) -> str:
    p = (pos or "").upper()
    if p == "G":
        return "POR"
    if p.startswith("CD") or p in DEF:
        return "DEF"
    if p.startswith("CF") or p in DEL:
        return "DEL"
    return "MED"


def team_matches(L: pd.DataFrame) -> pd.DataFrame:
    """Totales por equipo y partido (tiros, tiros a puerta, goles, atajadas) y los del rival."""
    L = L.copy()
    for c in ("sh", "sot", "g", "sv", "og"):
        if c not in L:
            L[c] = 0.0
    T = L.groupby(["eid", "team_es"], as_index=False).agg(date=("date", "first"), side=("side", "first"),
                                                        t_sh=("sh", "sum"), t_sot=("sot", "sum"),
                                                        t_g=("g", "sum"), t_og=("og", "sum"), t_sv=("sv", "sum"))
    opp = T.rename(columns={"team_es": "rival", "t_sh": "r_sh", "t_sot": "r_sot", "t_g": "r_g", "t_og": "r_og",
                            "t_sv": "r_sv", "side": "r_side"}).drop(columns="date")
    T = T.merge(opp, on="eid")
    T = T[T.team_es != T.rival]
    T["goles"] = T.t_g + T.r_og        # goles a favor = propios + autogoles del rival
    return T.reset_index(drop=True)


class PlayerState:
    """Acumuladores con decaimiento por jugador, procesando partidos en orden de fecha."""

    def __init__(self):
        self.p = defaultdict(lambda: {"t": None, "sh": 0.0, "sot": 0.0, "g": 0.0, "T_sh": 0.0, "T_sot": 0.0,
                                      "T_g": 0.0, "sv": 0.0, "faced": 0.0, "n": 0.0})
        self.grp = defaultdict(lambda: {"sh": 0.0, "sot": 0.0, "g": 0.0, "T_sh": 0.0, "T_sot": 0.0, "T_g": 0.0})
        self.liga_sv = [0.0, 0.0]      # atajadas, tiros a puerta recibidos (porteros titulares)
        self.team_hist = defaultdict(list)   # team -> [(date, {pid: started}, {pid: (name, grupo)})]

    @staticmethod
    def _decay(acc, date):
        if acc["t"] is not None:
            f = np.exp(-XI_J * max((date - acc["t"]).days, 0))
            for k in acc:
                if k != "t":
                    acc[k] *= f
        acc["t"] = date

    def update(self, rows: pd.DataFrame, tm: dict):
        """rows: jugadores de un equipo en un partido; tm: totales de ese equipo y su rival."""
        date = rows.date.iloc[0]
        for r in rows.itertuples():
            g = grupo(r.pos)
            if r.starter:
                a = self.p[r.pid]
                self._decay(a, date)
                if g == "POR":
                    a["sv"] += r.sv
                    a["faced"] += tm["r_sot"]
                    self.liga_sv[0] += r.sv
                    self.liga_sv[1] += tm["r_sot"]
                else:
                    a["sh"] += r.sh; a["sot"] += r.sot; a["g"] += r.g
                    a["T_sh"] += tm["t_sh"]; a["T_sot"] += tm["t_sot"]; a["T_g"] += tm["goles"]
                    gg = self.grp[g]
                    gg["sh"] += r.sh; gg["sot"] += r.sot; gg["g"] += r.g
                    gg["T_sh"] += tm["t_sh"]; gg["T_sot"] += tm["t_sot"]; gg["T_g"] += tm["goles"]
                a["n"] += 1
        self.team_hist[rows.team_es.iloc[0]].append(
            (date, {r.pid: bool(r.starter) for r in rows.itertuples()},
             {r.pid: (r.name, grupo(r.pos)) for r in rows.itertuples()},
             {r.pid for r in rows.itertuples() if r.starter or r.sub_in}))

    def prior(self, g, k):
        gg = self.grp[g]
        return gg[k] / gg["T_" + k] if gg["T_" + k] > 0 else 0.0

    def shares(self, pid, g):
        a = self.p.get(pid)
        out = {}
        for k, A in (("sh", A_SH), ("sot", A_SOT), ("g", A_G)):
            mu = self.prior(g, k)
            if k == "g":  # previa de goles desde sus tiros a puerta (ver A_G)
                p_sot = self.prior(g, "sot")
                mu = out["sot"] * mu / p_sot if p_sot > 0 else mu
            S, T = (a[k], a["T_" + k]) if a else (0.0, 0.0)
            out[k] = (S + A * mu) / (T + A)
        return out

    def save_rate(self, pid):
        lr = self.liga_sv[0] / self.liga_sv[1] if self.liga_sv[1] > 0 else 0.7
        a = self.p.get(pid)
        sv, faced = (a["sv"], a["faced"]) if a else (0.0, 0.0)
        return (sv + A_SV * lr) / (faced + A_SV)

    def regulars(self, team):
        """Titulares habituales de un equipo: [(pid, nombre, grupo, regularidad, jugó_el_último)]."""
        h = self.team_hist.get(team, [])
        if not h:
            return []
        last = h[-N_REG:]
        starts, info = defaultdict(int), {}
        for _, st, nm, _ in last:
            for pid, s in st.items():
                starts[pid] += int(s)
            info.update(nm)
        played_last = h[-1][3]
        out = [(pid, info[pid][0], info[pid][1], n / len(last), pid in played_last)
               for pid, n in starts.items() if n / len(last) >= MIN_REG]
        return sorted(out, key=lambda x: -x[3])


def build_state(L: pd.DataFrame, until=None) -> PlayerState:
    """Estado con todos los partidos anteriores a `until` (o todos)."""
    T = team_matches(L)
    if until is not None:
        T = T[T.date < pd.Timestamp(until)]
        L = L[L.date < pd.Timestamp(until)]
    st = PlayerState()
    tmi = T.set_index(["eid", "team_es"])
    for (d, eid, team), rows in L.sort_values("date").groupby(["date", "eid", "team_es"], sort=True):
        if (eid, team) in tmi.index:
            st.update(rows, tmi.loc[(eid, team)].to_dict())
    return st


def load_all(codes, cache_root, years=None) -> pd.DataFrame:
    """Alineaciones de varias competiciones juntas: el historial de un equipo incluye sus
    partidos de liga y de copa europea (ESPN usa el mismo nombre y los mismos ids de jugador)."""
    import alineaciones as al
    years = years or range(pd.Timestamp.now().year - 3, pd.Timestamp.now().year + 1)
    frames = [al.load_lineups(c, years, cache_root).assign(comp=c) for c in codes]
    frames = [f for f in frames if len(f)]
    return pd.concat(frames, ignore_index=True).drop_duplicates(["eid", "pid"]) if frames else pd.DataFrame()


def fd_to_espn(code: str, cache_root, pool=()) -> dict:
    """Nombre football-data → nombre ESPN de los equipos de una liga (names.json); para la
    Champions, los de las ligas del conjunto europeo. Un nombre sin mapa se usa tal cual."""
    import json
    from espn import SLUGS
    out = {}
    for c in (code, *pool):
        f = cache_root / "espn_cache" / SLUGS.get(c, "") / "names.json"
        if c in SLUGS and f.exists():
            for fd, es in json.loads(f.read_text(encoding="utf-8")).items():
                out.setdefault(fd, es)
    return out


def team_players(st: PlayerState, team: str, exp_goals: float, exp_sot: float, exp_shots: float,
                 opp_exp_sot: float, n: int = N_PRINCIPALES, liga: str | None = None,
                 factor_titular: float = 1.0) -> list[dict]:
    """Principales (delanteros y medios habituales) y portero habitual de un equipo, con sus
    esperados para un partido dados los esperados del equipo (y los tiros a puerta del rival)."""
    regs = st.regulars(team)
    out = []
    for pid, name, g, reg, jugo in regs:
        if g not in ("DEL", "MED"):
            continue
        s = st.shares(pid, g)
        lam = s["g"] * exp_goals
        e_sot, e_sh = s["sot"] * exp_sot, s["sh"] * exp_shots * ESCALA_TIROS
        out.append({"pid": pid, "jugador": name, "posicion": "Delantero" if g == "DEL" else "Medio",
                    "regularidad": reg, "duda": not jugo, "p_titular": p_titular(reg, not jugo, liga) * factor_titular,
                    "tiros": e_sh, "tiros_puerta": e_sot, "p_2_tiros": p_tiros(e_sh, 2), "p_3_tiros": p_tiros(e_sh, 3),
                    "p_tiro_puerta": 1 - np.exp(-e_sot), "p_2_tiros_puerta": 1 - np.exp(-e_sot) * (1 + e_sot),
                    "p_anota": 1 - np.exp(-lam), "goles": lam})
    # primero los que jugaron el partido anterior; una "duda" solo entra si faltan principales
    out = sorted(out, key=lambda x: (x["duda"], -x["tiros_puerta"]))[:n]
    gks = sorted([x for x in regs if x[2] == "POR"], key=lambda x: (not x[4], -x[3]))
    h = st.team_hist.get(team, [])
    if h:  # el portero titular del último partido manda, aunque aún no sea habitual
        _, starts, info, _ = h[-1]
        ult = [pid for pid, s in starts.items() if s and info[pid][1] == "POR"]
        if ult and (not gks or gks[0][0] != ult[0]):
            last = h[-N_REG:]
            reg = sum(int(x[1].get(ult[0], False)) for x in last) / len(last)
            gks = [(ult[0], info[ult[0]][0], "POR", reg, True)] + gks
    if gks:
        pid, name, _, reg, jugo = gks[0]
        e_sv = st.save_rate(pid) * opp_exp_sot
        from scipy.stats import poisson
        out.append({"pid": pid, "jugador": name, "posicion": "Portero", "regularidad": reg, "duda": not jugo,
                    "p_titular": p_titular(reg, not jugo, liga, portero=True) * factor_titular, "atajadas": e_sv,
                    "p_atajadas_mas_2_5": float(1 - poisson.cdf(2, e_sv)),
                    "p_atajadas_mas_3_5": float(1 - poisson.cdf(3, e_sv))})
    return out
