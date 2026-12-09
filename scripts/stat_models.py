"""Modelos con estadísticas de partido: tiros a puerta, córners y goles por mitad.

- CountStrength: ataque/defensa por equipo + ventaja local (Poisson ponderado por recencia,
  con ridge) para cualquier conteo por lado. Estima además la sobredispersión φ
  (varianza/media) y usa binomial negativa para las líneas cuando φ > 1.05.
- Goles con tiros a puerta: λ = α·λ_DC + (1−α)·conversión·E[tiros a puerta]. Los tiros a
  puerta son más estables que los goles y reflejan mejor la fuerza real (≈ proxy de xG).
- Mitades: un CountStrength para goles del 1T y otro para los del 2T dan el reparto de los
  goles esperados de cada equipo entre mitades; con eso salen 1X2 al descanso,
  más/menos por mitad, mitad con más goles y descanso/final.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import brentq, minimize
from scipy.stats import nbinom, poisson

from fd_common import has_stats
from models import DixonColes, Elo, blend, markets, score_matrix_from

# Peso de Dixon-Coles frente al modelo de tiros a puerta en los goles esperados. Óptimo por
# RPS en backtests oct-2026: Liga MX 0.3, Premier 0.1 (backtest.py lo reporta por liga).
ALPHA = 0.3
# Peso del modelo en los mercados de totales (más/menos de goles, córners, tiros, por mitad
# y ambos marcan); el resto es la frecuencia histórica de la liga. En backtests de Liga MX y
# Premier el modelo puro perdía contra esa frecuencia: las diferencias entre equipos en
# totales son sobre todo ruido. 0.4 quedó igual o mejor que la base en ambas ligas.
W_TOTALS = 0.4
# Decaimiento temporal por liga donde el backtest encontró otro óptimo (resto: 0.0019).
LEAGUE_XI = {"USA": 0.006}
# Peso de las cuotas en la probabilidad 1X2 final cuando el partido tiene cuotas: el
# mercado fue más preciso que el modelo en todas las ligas probadas (óptimo 0.7–1.0).
W_MARKET = 1.0  # 2-nov-2026: con cuotas previas y desmarginado de Shin, 0.9 supera a 0.8 (Europa −0.20%,
#                IC −0.31%/−0.10%; MEX+USA −0.18%, IC −0.34%/−0.03%; misma dirección en ambas mitades)
# 24-nov-2026: 1.0 supera a 0.9 en las tres pruebas (RPS 1.0 − 0.9): cierre, 14 ligas desde jul-2025, 5,615
# partidos −0.00021 (ee 0.00007; 12 de 14 ligas); cuotas previas, 9 ligas europeas, 3,913 partidos −0.00013
# (ee 0.00007); lo publicado en 2026-27, 540 partidos −0.00014 (ee 0.00020). Con cuotas, el 1X2 es el mercado.
# Excepción: en la Saudi Pro League las cuotas de ESPN (DraftKings, la única fuente) no superaron
# al modelo (ago–oct 2026, 94 partidos: RPS 0.1704 modelo, 0.1726 mercado, 0.1704 mitad y mitad);
# en Champions sí (53 partidos: 0.1962 → 0.1804 con 0.8). Provisional: revisar con más partidos.
W_MARKET_LIGA = {"SAU": 0.5}
# 3-dic-2026 (auditoría): peso por liga con cuotas de cierre, entrenado antes de jul-2026 y probado después (14 ligas,
# 1,871 partidos): RPS −0.00008 (z −0.44); solo Premier (0.75) y Eredivisie (0.5) apuntaban a menos mercado, sin
# significancia (z −0.47 y −0.65). Se queda 1.0. Recalibrar el 1X2 del mercado (potencia y factor de empate) tampoco
# mejora fuera de muestra (4,255 partidos, +0.00009); sin cuotas, la potencia óptima reentrenada mes a mes es 1.16
# (RPS −0.00044, z −2.2), en línea con CALIB_SIN_CUOTAS.


# Recalibración del 1X2 cuando NO hay cuotas (1-nov-2026): el modelo solo subestima a los favoritos claros
# (backtest de 1,189 partidos sin cuotas, Saudi y Champions). p^a normalizado con a = 1.2 (validado fuera de
# muestra con a = 1.17 entrenado en la primera mitad: RPS −1.1%, z −2.8; a óptimo con todo = 1.26). Con cuotas
# no se aplica: ahí no cambiaba nada (RPS −0.07%, z −0.75).
CALIB_SIN_CUOTAS = 1.2

# Mercados de goles con las cuotas de más/menos 2.5 (9-nov-2026). Lo publicado (0.4 modelo + 0.6 frecuencia de la
# liga) apenas le ganaba a la frecuencia (Brier 0.2417 vs 0.2449); el mercado de apertura daba 0.2379. Walk-forward
# de 2,967 partidos de 7 ligas europeas: peso óptimo del mercado 0.9 en la 1ª mitad; en la 2ª, Brier de más 2.5
# −1.8% (IC −2.9% a −0.7%). Los goles esperados se escalan hasta igualar esa probabilidad y de la matriz escalada,
# sin mezclar con la liga, salen las demás líneas: más 1.5 −0.8% (IC −1.7% a +0.1%), más 3.5 −1.9% (−3.2% a −0.6%),
# ambos marcan −0.4% (−1.2% a +0.4%). Factor típico 1.03 (90% entre 0.91 y 1.17). Sin cuotas de goles, como antes.
W_MARKET_OU = 0.9
# 3-dic-2026 (auditoría): binomial negativa en lugar de Poisson para los goles (r = 37 entrenado en la 1ª mitad del
# walk-forward, 8.5 mil partidos): peor en la 2ª mitad (más 1.5 +0.13%, más 2.5 +0.05%, ambos marcan +0.11% de log
# loss; 1X2 +0.00013 de RPS). Escalar los goles esperados tampoco (óptimo 1.00). Se queda Dixon-Coles con Poisson.


# Potencia por copa (9-dic-2026, a pedido del usuario; scratchpad copas.py sobre backtest_dump): entrenada antes de
# jul-2025 y probada después contra la potencia general 1.2. Champions: k 1.31 entrenada (1.49 con todo), RPS −0.0015
# (ee 0.0007, 277 partidos). Europa League −0.0002, Conference +0.0001, Carabao −0.0005 (ee 0.0005), Copa del Rey
# −0.0017 (ee 0.0017), Liga de Naciones 0.0000: ruido, se quedan con 1.2. FA Cup: la potencia entrenada (0.60) empeoró
# +0.0152. Copa Italia y Copa de Escocia: pocos partidos. Solo Champions, con 1.4 (entre la entrenada y la de todo).
CALIB_COPA = {"UCL": 1.4}


def a_sin_cuotas(code: str | None) -> float:
    """Potencia de la recalibración sin cuotas para una competición."""
    return CALIB_COPA.get(str(code or "").upper(), CALIB_SIN_CUOTAS)


def calibrar(p, a: float = CALIB_SIN_CUOTAS) -> list[float]:
    q = [max(float(x), 1e-9) ** a for x in p]
    s = sum(q)
    return [x / s for x in q]


def w_market(code: str) -> float:
    return W_MARKET_LIGA.get(code.upper(), W_MARKET)
# Peso de los efectos de equipo en las estadísticas publicadas (la media de la liga pone el
# resto, en escala logarítmica). Walk-forward de 12 meses en 9 ligas (oct-2026): en córners
# y amarillas el modelo por equipo no superaba a la media de la liga y en tiros a puerta
# apenas; encogidos a la mitad mejoran a ambos. Las faltas sí distinguen equipos (+5.7 %).
# Solo afecta a las estadísticas mostradas, no a los goles esperados ni al 1X2.
TEAM_WEIGHT = {"tiros_puerta": 0.5, "corners": 0.5, "amarillas": 0.5, "faltas": 1.0}
# Árbitro (solo donde los datos lo traen: Premier y Escocia en football-data). Walk-forward de
# 2 años (oct-2026), previa m = 20: faltas +0.4% MAE en Premier y +1.6% en Escocia, y el
# estilo del árbitro persiste entre temporadas (correlación 0.43–0.44). En amarillas no
# se usa: el efecto no persiste en la Premier (correlación 0.03) y el resultado cambia de
# signo según la liga y la configuración.
REF_PRIOR = 20
# Contexto del partido (contexto.py) sobre amarillas y faltas esperadas. Walk-forward oct-2026,
# 9 ligas, 7,698 partidos (coeficientes con todos; en la prueba ago-2025+ mejoraron el log
# loss de los partidos afectados): clásico +9.0% amarillas (z 3.6), +4.7% faltas (z 4.4);
# "nada en juego" para algún equipo −14.8% amarillas (z −5.8), −6.9% faltas (z −6.6). En goles
# y 1X2 ninguna variable de contexto mejoró (clásico, necesidad, localía por equipo).
CTX_EFFECT = {"amarillas": {"clasico": 1.090, "nada": 0.852}, "faltas": {"clasico": 1.047, "nada": 0.931}}
MODEL_VERSION = "dc-tiros-elo 2026.10d"


def xi_for(code: str) -> float:
    return LEAGUE_XI.get(code.upper(), 0.0019)


class CountStrength:
    def __init__(self, hcol: str, acol: str, xi: float = 0.0019, ridge: float = 0.5):
        self.hcol, self.acol, self.xi, self.ridge = hcol, acol, xi, ridge

    def fit(self, df: pd.DataFrame, ref_date=None):
        df = df.dropna(subset=[self.hcol, self.acol])
        teams = sorted(set(df["home"]) | set(df["away"]))
        idx = {t: i for i, t in enumerate(teams)}
        n = len(teams)
        h = df["home"].map(idx).to_numpy()
        a = df["away"].map(idx).to_numpy()
        x = df[self.hcol].to_numpy(dtype=float)
        y = df[self.acol].to_numpy(dtype=float)
        ref = pd.Timestamp(ref_date) if ref_date is not None else df["date"].max()
        w = np.exp(-self.xi * (ref - df["date"]).dt.days.clip(lower=0).to_numpy(dtype=float))
        r = self.ridge

        def unpack(p):  # ataque y defensa centrados; c = intercepto sin penalizar
            return p[:n] - p[:n].mean(), p[n:2 * n] - p[n:2 * n].mean(), p[2 * n], p[2 * n + 1]

        def nll(p):
            att, dfn, home, c = unpack(p)
            ll_, lm_ = c + att[h] + dfn[a] + home, c + att[a] + dfn[h]
            lam, mu = np.exp(ll_), np.exp(lm_)
            val = -(w * (x * ll_ - lam + y * lm_ - mu)).sum() + r * (np.sum(att ** 2) + np.sum(dfn ** 2))
            g_l, g_m = w * (x - lam), w * (y - mu)
            g_att = np.bincount(h, g_l, n) + np.bincount(a, g_m, n) - 2 * r * att
            g_def = np.bincount(a, g_l, n) + np.bincount(h, g_m, n) - 2 * r * dfn
            return val, -np.concatenate([g_att - g_att.mean(), g_def - g_def.mean(),
                                         [g_l.sum(), g_l.sum() + g_m.sum()]])

        base = np.log(max((x.mean() + y.mean()) / 2, 0.05))
        res = minimize(nll, np.concatenate([np.zeros(2 * n), [0.1, base]]), jac=True,
                       method="L-BFGS-B", options={"maxiter": 2000})
        att, dfn, home, c = unpack(res.x)
        self.teams = teams
        self.attack, self.defence = dict(zip(teams, att)), dict(zip(teams, dfn))
        self.home_adv, self.intercept = float(home), float(c)
        self.mean_def = 0.0
        lam = np.exp(c + att[h] + dfn[a] + home)
        mu = np.exp(c + att[a] + dfn[h])
        pearson = (w * ((x - lam) ** 2 / lam + (y - mu) ** 2 / mu)).sum() / (2 * w.sum())
        self.phi = float(max(pearson, 1.0))
        self.league_mean = (float((w * x).sum() / w.sum()), float((w * y).sum() / w.sum()))
        return self

    def known(self, team: str) -> bool:
        return team in self.attack

    def expected(self, home: str, away: str, k: float = 1.0):
        """k < 1 mezcla con la media ponderada de la liga como local y como visitante
        (k = 0: solo la media)."""
        ah, aa = self.attack.get(home, 0.0), self.attack.get(away, 0.0)
        dh, da = self.defence.get(home, self.mean_def), self.defence.get(away, self.mean_def)
        c = self.intercept
        lh, la = float(np.exp(c + ah + da + self.home_adv)), float(np.exp(c + aa + dh))
        return k * lh + (1 - k) * self.league_mean[0], k * la + (1 - k) * self.league_mean[1]

    def pmf(self, mean: float, kmax: int = 60) -> np.ndarray:
        k = np.arange(kmax + 1)
        if self.phi <= 1.05:
            return poisson.pmf(k, mean)
        n_ = mean / (self.phi - 1)
        return nbinom.pmf(k, n_, 1 / self.phi)

    def lines(self, home: str, away: str, lines, k: float = 1.0, scale: float = 1.0) -> dict:
        lh, la = self.expected(home, away, k)
        lh, la = lh * scale, la * scale
        tot = np.convolve(self.pmf(lh), self.pmf(la))
        k = np.arange(len(tot))
        ph, pa = self.pmf(lh), self.pmf(la)
        joint = np.outer(ph, pa)
        i, j = np.indices(joint.shape)
        return {"exp": (lh, la),
                "over": {ln: float(tot[k > ln].sum()) for ln in lines},
                "mas_local": float(joint[i > j].sum()), "igual": float(np.trace(joint)),
                "mas_visit": float(joint[i < j].sum())}


class RefereeEffect:
    """Factor multiplicativo por árbitro sobre un conteo del partido (faltas), empírico-
    bayesiano: f = (Σ w·real + m·Ē) / (Σ w·esperado + m·Ē), con `esperado` el total que da el
    modelo de equipos en cada partido de entrenamiento que dirigió y Ē su media. m = 20
    equivale a 20 partidos de un árbitro promedio: con pocos partidos, f ≈ 1."""

    def __init__(self, model: CountStrength, k: float = 1.0, xi: float = 0.0019, m: float = REF_PRIOR):
        self.model, self.k, self.xi, self.m = model, k, xi, m

    def fit(self, df: pd.DataFrame, ref_date=None):
        d = df.dropna(subset=["referee", self.model.hcol, self.model.acol])
        ref = pd.Timestamp(ref_date) if ref_date is not None else d["date"].max()
        E = np.array([sum(self.model.expected(h, a, self.k)) for h, a in zip(d.home, d.away)])
        O = (d[self.model.hcol] + d[self.model.acol]).to_numpy(dtype=float)
        w = np.exp(-self.xi * (ref - d["date"]).dt.days.clip(lower=0).to_numpy(dtype=float))
        g = pd.DataFrame({"r": d["referee"].to_numpy(), "wO": w * O, "wE": w * E}).groupby("r").sum()
        prior = self.m * float(E.mean())
        self.factor_ = ((g.wO + prior) / (g.wE + prior)).to_dict()
        self.games_ = d["referee"].value_counts().to_dict()
        return self

    def factor(self, referee) -> float:
        return float(self.factor_.get(referee, 1.0)) if isinstance(referee, str) else 1.0


def default_lines(df: pd.DataFrame, hcol: str, acol: str) -> list[float]:
    """Tres líneas centradas en la mediana del total de la liga (p. ej. 8.5/9.5/10.5)."""
    med = float(np.median((df[hcol] + df[acol]).dropna()))
    c = np.floor(med) + 0.5
    return [c - 1, c, c + 1]


def _ht_ft(l1h, l1a, l2h, l2a, kmax: int = 8) -> dict:
    g = np.arange(kmax + 1)
    m1 = np.outer(poisson.pmf(g, l1h), poisson.pmf(g, l1a))
    m2 = np.outer(poisson.pmf(g, l2h), poisson.pmf(g, l2a))
    out = {}
    lab = lambda d: "1" if d > 0 else "X" if d == 0 else "2"
    for i in g:
        for j in g:
            if m1[i, j] < 1e-9:
                continue
            for k in g:
                for l in g:
                    p = m1[i, j] * m2[k, l]
                    key = f"{lab(i - j)}/{lab(i + k - j - l)}"
                    out[key] = out.get(key, 0.0) + p
    s = sum(out.values())
    return {k: v / s for k, v in sorted(out.items(), key=lambda t: -t[1])}


def scenarios(m: np.ndarray, p_final) -> list[dict]:
    """Tres escenarios, uno por resultado (gana local / empate / gana visitante), con el
    marcador más probable dentro de cada uno, ordenados del menos al más probable.
    La probabilidad del escenario es la del modelo final (ensamble); la del marcador sale
    de la matriz de goles."""
    i, j = np.indices(m.shape)
    out = []
    for k, (label, mask) in enumerate((("Gana local", i > j), ("Empate", i == j), ("Gana visitante", i < j))):
        sub = np.where(mask, m, 0)
        a, b = np.unravel_index(sub.argmax(), sub.shape)
        out.append({"escenario": label, "prob": float(p_final[k]), "marcador": f"{a}-{b}",
                    "prob_marcador": float(m[a, b]), "goles": int(a + b)})
    return sorted(out, key=lambda s: s["prob"])


class MatchModel:
    """Todos los modelos de una liga entrenados con los mismos datos."""

    def __init__(self, xi: float = 0.0019, w_dc: float = 0.65, alpha: float = ALPHA,
                 w_totals: float = W_TOTALS):
        self.xi, self.w_dc, self.alpha, self.w_totals = xi, w_dc, alpha, w_totals

    def fit(self, df: pd.DataFrame, ref_date=None, freq_df: pd.DataFrame | None = None):
        """freq_df: partidos de los que salen las frecuencias de la liga para los totales
        (en el conjunto europeo, solo los de Champions). Por defecto, df."""
        df = df.dropna(subset=["hg", "ag"])
        self.dc = DixonColes(xi=self.xi).fit(df, ref_date=ref_date)
        self.elo = Elo().fit(df)
        self.sot = self.corners = self.h1 = self.h2 = None
        self._train = df if freq_df is None or freq_df.empty else freq_df.dropna(subset=["hg", "ag"])
        if has_stats(df, ("h_sot", "a_sot")):
            self.sot = CountStrength("h_sot", "a_sot", self.xi).fit(df, ref_date)
            s = df.dropna(subset=["h_sot", "a_sot"])
            w = np.exp(-self.xi * ((pd.Timestamp(ref_date) if ref_date is not None else s.date.max())
                                   - s.date).dt.days.clip(lower=0))
            self.conv = ((w * s.hg).sum() / (w * s.h_sot).sum(), (w * s.ag).sum() / (w * s.a_sot).sum())
            self.sot_lines = default_lines(self._train, "h_sot", "a_sot")
        if has_stats(df, ("h_corners", "a_corners")):
            self.corners = CountStrength("h_corners", "a_corners", self.xi).fit(df, ref_date)
            self.corner_lines = default_lines(self._train, "h_corners", "a_corners")
        # faltas y amarillas: "ataque" = las que comete el equipo, "defensa" = las que provoca en el rival
        self.fouls = self.yellows = None
        self.ref_fouls = None
        if has_stats(df, ("h_fouls", "a_fouls")):
            self.fouls = CountStrength("h_fouls", "a_fouls", self.xi).fit(df, ref_date)
            self.foul_lines = default_lines(self._train, "h_fouls", "a_fouls")
            if "referee" in df and df["referee"].notna().mean() >= 0.6:
                self.ref_fouls = RefereeEffect(self.fouls, TEAM_WEIGHT["faltas"], self.xi).fit(df, ref_date)
        if has_stats(df, ("h_yellow", "a_yellow")):
            self.yellows = CountStrength("h_yellow", "a_yellow", self.xi, ridge=1.0).fit(df, ref_date)
            self.yellow_lines = default_lines(self._train, "h_yellow", "a_yellow")
        if has_stats(df, ("hthg", "htag")):
            d = df.dropna(subset=["hthg", "htag"]).assign(h2g=lambda t: t.hg - t.hthg, a2g=lambda t: t.ag - t.htag)
            self.h1 = CountStrength("hthg", "htag", self.xi, ridge=1.0).fit(d, ref_date)
            self.h2 = CountStrength("h2g", "a2g", self.xi, ridge=1.0).fit(d, ref_date)
        return self

    def goals(self, home: str, away: str):
        """Goles esperados (λ local, μ visitante): DC solo o mezclado con tiros a puerta."""
        lam, mu = self.dc.expected_goals(home, away)
        if self.sot is not None and self.sot.known(home) and self.sot.known(away) and self.alpha < 1:
            sh, sa = self.sot.expected(home, away)
            lam = self.alpha * lam + (1 - self.alpha) * self.conv[0] * sh
            mu = self.alpha * mu + (1 - self.alpha) * self.conv[1] * sa
        return lam, mu

    def freq(self, kind: str, line: float | None = None) -> float:
        """Frecuencia histórica (sin ponderar) de un mercado de totales en los datos de entrenamiento."""
        d = self._train
        if kind == "btts":
            return float(((d.hg > 0) & (d.ag > 0)).mean())
        tot = {"goles": d.hg + d.ag, "corners": d.h_corners + d.a_corners, "sot": d.h_sot + d.a_sot,
               "faltas": d.h_fouls + d.a_fouls, "amarillas": d.h_yellow + d.a_yellow,
               "1t": d.hthg + d.htag, "2t": d.hg - d.hthg + d.ag - d.htag}[kind].dropna()
        return float((tot > line).mean())

    def mix(self, p: float, kind: str, line: float | None = None) -> float:
        return self.w_totals * p + (1 - self.w_totals) * self.freq(kind, line)

    def predict(self, home: str, away: str, referee: str | None = None, contexto: dict | None = None,
                ou_mercado: float | None = None) -> dict:
        """referee: árbitro designado, si se conoce (ajusta las faltas donde hay datos).
        contexto: {"clasico": bool, "nada": bool} (contexto.py), ajusta amarillas y faltas.
        ou_mercado: probabilidad sin margen de más 2.5 según las cuotas; si se da, los mercados de goles se
        calculan con los goles esperados escalados hacia el mercado (W_MARKET_OU)."""
        contexto = contexto or {}
        lam, mu = self.goals(home, away)
        mk = markets(score_matrix_from(lam, mu, self.dc.rho))
        p_goal = (mk["p_home"], mk["p_draw"], mk["p_away"])
        p_elo = self.elo.probs(home, away)
        for ln in (1.5, 2.5, 3.5):
            mk[f"over_{ln}"] = self.mix(mk[f"over_{ln}"], "goles", ln)
        mk["btts"] = self.mix(mk["btts"], "btts")
        ou_info = None
        if ou_mercado is not None and np.isfinite(ou_mercado) and 0.05 < ou_mercado < 0.95:
            objetivo = W_MARKET_OU * ou_mercado + (1 - W_MARKET_OU) * mk["over_2.5"]
            f = lambda s: markets(score_matrix_from(lam * s, mu * s, self.dc.rho))["over_2.5"] - objetivo
            try:
                s = brentq(f, 0.3, 3.0)
            except ValueError:
                s = None
            if s is not None:
                lam, mu = lam * s, mu * s
                mk2 = markets(score_matrix_from(lam, mu, self.dc.rho))
                for k in ("over_1.5", "over_2.5", "over_3.5", "btts", "top_scores"):
                    mk[k] = mk2[k]
                ou_info = {"mercado": float(ou_mercado), "factor": float(s)}
        out = {"goles": mk, "p_goles": p_goal, "elo": p_elo, "final": blend(p_goal, p_elo, self.w_dc),
               "xg": (lam, mu), "usa_tiros": self.sot is not None and self.alpha < 1}
        if ou_info:
            out["goles_mercado"] = ou_info
        mdc = markets(self.dc.score_matrix(home, away))
        out["dixon_coles"] = (mdc["p_home"], mdc["p_draw"], mdc["p_away"])
        out["escenarios"] = scenarios(score_matrix_from(lam, mu, self.dc.rho), out["final"])
        for attr, key, kind, lines in (("sot", "tiros_puerta", "sot", "sot_lines"),
                                       ("corners", "corners", "corners", "corner_lines"),
                                       ("fouls", "faltas", "faltas", "foul_lines"),
                                       ("yellows", "amarillas", "amarillas", "yellow_lines")):
            model = getattr(self, attr)
            if model is not None:
                f = self.ref_fouls.factor(referee) if key == "faltas" and self.ref_fouls is not None else 1.0
                c = 1.0
                for var, mult in CTX_EFFECT.get(key, {}).items():
                    if contexto.get(var):
                        c *= mult
                k_tw = TEAM_WEIGHT.get(key, 1.0)
                r0 = model.lines(home, away, getattr(self, lines), k_tw, f)
                r = model.lines(home, away, getattr(self, lines), k_tw, f * c) if c != 1.0 else r0
                if key == "faltas" and self.ref_fouls is not None and isinstance(referee, str):
                    r["arbitro"] = {"nombre": referee, "factor": f,
                                    "partidos": int(self.ref_fouls.games_.get(referee, 0))}
                # el contexto se midió sobre el total real: su efecto entra completo, no diluido
                # por la mezcla con la frecuencia de la liga
                r["over"] = {ln: float(np.clip(self.mix(r0["over"][ln], kind, ln) + (p - r0["over"][ln]), 0.01, 0.99))
                             for ln, p in r["over"].items()}
                if c != 1.0:
                    r["contexto"] = c
                out[key] = r
        if self.h1 is not None:
            hv = self.halves(home, away, lam, mu)
            for k in ("1t_over_0.5", "1t_over_1.5", "2t_over_0.5", "2t_over_1.5"):
                hv[k] = self.mix(hv[k], k[:2], float(k[-3:]))
            out["mitades"] = hv
        return out

    def halves(self, home, away, lam, mu) -> dict:
        a1, b1 = self.h1.expected(home, away)
        a2, b2 = self.h2.expected(home, away)
        sh, sa = a1 / (a1 + a2), b1 / (b1 + b2)
        l1h, l1a, l2h, l2a = lam * sh, mu * sa, lam * (1 - sh), mu * (1 - sa)
        m1 = score_matrix_from(l1h, l1a, 0.0, 8)
        i, j = np.indices(m1.shape)
        t1, t2 = poisson.pmf(np.arange(15), l1h + l1a), poisson.pmf(np.arange(15), l2h + l2a)
        J = np.outer(t1, t2)
        a_, b_ = np.indices(J.shape)
        return {"xg_1t": (l1h, l1a), "xg_2t": (l2h, l2a),
                "ht_1x2": (float(m1[i > j].sum()), float(np.trace(m1)), float(m1[i < j].sum())),
                "1t_over_0.5": float(1 - t1[0]), "1t_over_1.5": float(1 - t1[:2].sum()),
                "2t_over_0.5": float(1 - t2[0]), "2t_over_1.5": float(1 - t2[:2].sum()),
                "mitad_mas_goles": (float(J[a_ > b_].sum()), float(np.trace(J)), float(J[a_ < b_].sum())),
                "ht_ft": _ht_ft(l1h, l1a, l2h, l2a)}
