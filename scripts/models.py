"""Modelos de predicción: Dixon-Coles (Poisson bivariado corregido, con decaimiento
temporal) y Elo con margen de goles + logit ordenado para convertir Elo a 1X2.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import brentq, minimize
from scipy.stats import poisson

MAX_GOALS = 10


# --------------------------------------------------------------------------- #
# Dixon-Coles
# --------------------------------------------------------------------------- #
class DixonColes:
    """Ataque/defensa por equipo, ventaja local y correlación rho en marcadores bajos.

    xi: decaimiento temporal por día (0.0019 ≈ vida media de ~1 año).
    ridge: penalización L2 que estabiliza equipos con pocos partidos (ascendidos).
    """

    def __init__(self, xi: float = 0.0019, ridge: float = 0.5):
        self.xi = xi
        self.ridge = ridge
        self.fitted = False

    def fit(self, df: pd.DataFrame, ref_date=None):
        df = df.dropna(subset=["hg", "ag"])
        teams = sorted(set(df["home"]) | set(df["away"]))
        self.teams = teams
        idx = {t: i for i, t in enumerate(teams)}
        n = len(teams)
        h = df["home"].map(idx).to_numpy()
        a = df["away"].map(idx).to_numpy()
        x = df["hg"].to_numpy(dtype=float)
        y = df["ag"].to_numpy(dtype=float)
        ref = pd.Timestamp(ref_date) if ref_date is not None else df["date"].max()
        days = (ref - df["date"]).dt.days.clip(lower=0).to_numpy(dtype=float)
        w = np.exp(-self.xi * days)
        self.n_eff = w.sum()

        m00 = (x == 0) & (y == 0)
        m01 = (x == 0) & (y == 1)
        m10 = (x == 1) & (y == 0)
        m11 = (x == 1) & (y == 1)
        lam_ridge = self.ridge

        # log λ = c + ataque_local + defensa_visitante + ventaja_local, con ataque y defensa
        # centrados: así el ridge los acerca a la media de la liga. (Antes la defensa no
        # estaba centrada y el ridge la empujaba hacia log 1 = 1 gol, subestimando los goles.)
        def unpack(p):
            att = p[:n] - p[:n].mean()
            dfn = p[n:2 * n] - p[n:2 * n].mean()
            return att, dfn, p[2 * n], p[2 * n + 1], p[2 * n + 2]

        def nll(p):
            att, dfn, home, rho, c = unpack(p)
            ll_ = c + att[h] + dfn[a] + home
            lm_ = c + att[a] + dfn[h]
            lam, mu = np.exp(ll_), np.exp(lm_)
            tau = np.ones_like(lam)
            tau[m00] = 1 - lam[m00] * mu[m00] * rho
            tau[m01] = 1 + lam[m01] * rho
            tau[m10] = 1 + mu[m10] * rho
            tau[m11] = 1 - rho
            tau = np.clip(tau, 1e-10, None)
            ll = w * (x * ll_ - lam + y * lm_ - mu + np.log(tau))
            pen = lam_ridge * (np.sum(att ** 2) + np.sum(dfn ** 2))
            val = -ll.sum() + pen

            # gradiente analítico
            g_l = w * (x - lam)
            g_m = w * (y - mu)
            g_rho = np.zeros_like(lam)
            g_l[m00] += w[m00] * (-lam[m00] * mu[m00] * rho / tau[m00])
            g_m[m00] += w[m00] * (-lam[m00] * mu[m00] * rho / tau[m00])
            g_rho[m00] = -lam[m00] * mu[m00] / tau[m00]
            g_l[m01] += w[m01] * (lam[m01] * rho / tau[m01])
            g_rho[m01] = lam[m01] / tau[m01]
            g_m[m10] += w[m10] * (mu[m10] * rho / tau[m10])
            g_rho[m10] = mu[m10] / tau[m10]
            g_rho[m11] = -1 / tau[m11]
            g_rho = (w * g_rho).sum()

            g_att = np.bincount(h, g_l, n) + np.bincount(a, g_m, n)
            g_def = np.bincount(a, g_l, n) + np.bincount(h, g_m, n)
            g_att = g_att - 2 * lam_ridge * att
            g_def = g_def - 2 * lam_ridge * dfn
            g_att = g_att - g_att.mean()  # por el centrado de att
            g_def = g_def - g_def.mean()  # y de dfn
            grad = np.concatenate([g_att, g_def, [g_l.sum(), g_rho, g_l.sum() + g_m.sum()]])
            return val, -grad

        mean_goals = np.log(max((x.mean() + y.mean()) / 2, 0.1))
        p0 = np.concatenate([np.zeros(2 * n), [0.25, -0.05, mean_goals]])
        bounds = [(None, None)] * (2 * n) + [(-1, 1), (-0.2, 0.2), (None, None)]
        res = minimize(nll, p0, jac=True, method="L-BFGS-B", bounds=bounds,
                       options={"maxiter": 2000})
        att, dfn, home, rho, c = unpack(res.x)
        self.attack = dict(zip(teams, att))
        self.defence = dict(zip(teams, dfn))
        self.home_adv = float(home)
        self.rho = float(rho)
        self.intercept = float(c)
        self.converged = bool(res.success)
        self._nll = nll
        self._p = res.x
        self.fitted = True
        return self

    def expected_goals(self, home: str, away: str):
        lam = np.exp(self.intercept + self.attack[home] + self.defence[away] + self.home_adv)
        mu = np.exp(self.intercept + self.attack[away] + self.defence[home])
        return float(lam), float(mu)

    def score_matrix(self, home: str, away: str, max_goals: int = MAX_GOALS):
        lam, mu = self.expected_goals(home, away)
        return score_matrix_from(lam, mu, self.rho, max_goals)

    def ratings(self) -> pd.DataFrame:
        """Tabla de fuerza: ataque > 0 marca más que la media; defensa < 0 concede menos."""
        avg_def = np.mean(list(self.defence.values()))
        rows = [{"equipo": t,
                 "ataque": self.attack[t],
                 "defensa": -(self.defence[t] - avg_def),
                 "fuerza": self.attack[t] - (self.defence[t] - avg_def)} for t in self.teams]
        return pd.DataFrame(rows).sort_values("fuerza", ascending=False).reset_index(drop=True)


def score_matrix_from(lam: float, mu: float, rho: float = 0.0, max_goals: int = MAX_GOALS):
    """Matriz de marcadores Dixon-Coles para goles esperados (lam, mu) dados."""
    g = np.arange(max_goals + 1)
    m = np.outer(poisson.pmf(g, lam), poisson.pmf(g, mu))
    m[0, 0] *= max(1 - lam * mu * rho, 1e-10)
    m[0, 1] *= max(1 + lam * rho, 1e-10)
    m[1, 0] *= max(1 + mu * rho, 1e-10)
    m[1, 1] *= max(1 - rho, 1e-10)
    return m / m.sum()


def markets(m: np.ndarray) -> dict:
    """Mercados derivados de una matriz de marcadores (filas=local, columnas=visitante)."""
    n = m.shape[0]
    i, j = np.indices(m.shape)
    tot = i + j
    out = {
        "p_home": float(m[i > j].sum()),
        "p_draw": float(np.trace(m)),
        "p_away": float(m[i < j].sum()),
        "xg_home": float((m.sum(1) * np.arange(n)).sum()),
        "xg_away": float((m.sum(0) * np.arange(n)).sum()),
        "btts": float(m[1:, 1:].sum()),
    }
    for line in (1.5, 2.5, 3.5):
        out[f"over_{line}"] = float(m[tot > line].sum())
    flat = [((a, b), m[a, b]) for a in range(n) for b in range(n)]
    flat.sort(key=lambda t: -t[1])
    out["top_scores"] = [(f"{a}-{b}", float(p)) for (a, b), p in flat[:6]]
    return out


# --------------------------------------------------------------------------- #
# Elo
# --------------------------------------------------------------------------- #
class Elo:
    """Elo con margen de goles (estilo World Football Elo) y regresión a la media
    entre temporadas. Convierte la diferencia de Elo a 1X2 con un logit ordenado
    ajustado a los propios datos de la liga."""

    def __init__(self, k: float = 20.0, hfa: float = 65.0, regress: float = 0.25,
                 new_team: float = 1450.0):
        self.k, self.hfa, self.regress, self.new_team = k, hfa, regress, new_team

    @staticmethod
    def _gmult(gd: int) -> float:
        gd = abs(gd)
        return 1.0 if gd <= 1 else 1.5 if gd == 2 else (11 + gd) / 8

    def fit(self, df: pd.DataFrame):
        df = df.dropna(subset=["hg", "ag"]).sort_values("date")
        r: dict[str, float] = {}
        diffs, outcomes = [], []
        last_season = None
        first_date = df["date"].min()
        s0 = df["season"].iloc[0]
        founders = set(df.loc[df["season"] == s0, "home"]) | set(df.loc[df["season"] == s0, "away"])
        init = lambda t: 1500.0 if t in founders else self.new_team
        for row in df.itertuples(index=False):
            if last_season is not None and row.season != last_season and r:
                mean = np.mean(list(r.values()))
                r = {t: v + self.regress * (mean - v) for t, v in r.items()}
            last_season = row.season
            rh = r.setdefault(row.home, init(row.home))
            ra = r.setdefault(row.away, init(row.away))
            d = rh + self.hfa - ra
            if (row.date - first_date).days > 120:  # período de calentamiento
                diffs.append(d)
                outcomes.append(0 if row.hg < row.ag else 1 if row.hg == row.ag else 2)
            exp_h = 1 / (1 + 10 ** (-d / 400))
            res = 1.0 if row.hg > row.ag else 0.5 if row.hg == row.ag else 0.0
            delta = self.k * self._gmult(int(row.hg - row.ag)) * (res - exp_h)
            r[row.home] = rh + delta
            r[row.away] = ra - delta
        self.ratings = r
        self._fit_ordered_logit(np.array(diffs), np.array(outcomes))
        return self

    def _fit_ordered_logit(self, d, o):
        if len(d) < 50:  # muy pocos datos: valores típicos
            self.beta, self.c1, self.c2 = 0.55, -0.55, 0.65
            return
        d = d / 100.0
        sig = lambda z: 1 / (1 + np.exp(-z))

        def nll(p):
            beta, c1, g = p
            c2 = c1 + np.exp(g)
            pa = sig(c1 - beta * d)
            ph = 1 - sig(c2 - beta * d)
            pd_ = 1 - pa - ph
            pr = np.choose(o, [pa, pd_, ph])
            return -np.log(np.clip(pr, 1e-12, None)).sum()

        res = minimize(nll, [0.5, -0.6, np.log(1.2)], method="Nelder-Mead",
                       options={"maxiter": 4000, "xatol": 1e-6, "fatol": 1e-8})
        beta, c1, g = res.x
        self.beta, self.c1, self.c2 = beta, c1, c1 + np.exp(g)

    def rating(self, team: str) -> float:
        return self.ratings.get(team, self.new_team)

    def probs(self, home: str, away: str):
        d = (self.rating(home) + self.hfa - self.rating(away)) / 100.0
        sig = lambda z: 1 / (1 + np.exp(-z))
        pa = sig(self.c1 - self.beta * d)
        ph = 1 - sig(self.c2 - self.beta * d)
        return float(ph), float(1 - ph - pa), float(pa)


# --------------------------------------------------------------------------- #
# Ensamble
# --------------------------------------------------------------------------- #
def blend(dc_p, elo_p, w_dc: float = 0.65):
    p = w_dc * np.asarray(dc_p) + (1 - w_dc) * np.asarray(elo_p)
    return tuple(float(v) for v in p / p.sum())


def implied_probs(oh, od, oa):
    """Probabilidades implícitas de cuotas decimales sin margen, por el método de Shin (1993).

    El margen de las casas no se reparte en proporción: recargan más a los resultados improbables
    (sesgo favorito-longshot). Shin modela una fracción z de apostadores con información y resuelve
    p_i = (sqrt(z² + 4(1−z)·q_i²/S) − z) / (2(1−z)), con q_i = 1/cuota_i y S = Σq_i, eligiendo z para
    que Σp_i = 1. Frente a la normalización proporcional (2-nov-2026, 7 ligas europeas + MEX + USA):
    RPS −0.08% con cuotas previas (IC −0.14%/−0.02%, 7,726 partidos) y −0.04% con cuotas de cierre
    (10,568), y menos sobreestimación de los resultados de <10%."""
    if any(pd.isna(v) or v <= 1 for v in (oh, od, oa)):
        return None
    q = np.array([1 / oh, 1 / od, 1 / oa])
    s = q.sum()
    if s <= 1:  # sin margen (o cuotas atípicas): normalización simple
        return tuple(float(v) for v in q / s)
    f = lambda z: (np.sqrt(z * z + 4 * (1 - z) * q * q / s) - z).sum() / (2 * (1 - z)) - 1
    try:
        z = brentq(f, 0.0, 0.4)
    except ValueError:
        return tuple(float(v) for v in q / s)
    p = (np.sqrt(z * z + 4 * (1 - z) * q * q / s) - z) / (2 * (1 - z))
    return tuple(float(v) for v in p / p.sum())
