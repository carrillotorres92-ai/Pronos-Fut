#!/usr/bin/env python3
"""Nivel «Alta confianza»: una selección por partido con 80–90 % de probabilidad (3-dic-2026).

Regla (validada fuera de muestra, ver reportes/alta_confianza_2026-12-03.md):
  - Grupos elegibles: resultado, doble oportunidad, goles, goles por equipo, hándicap, mitades, amarillas,
    tiros a puerta, empate no válido y ambos marcan. Córners y jugadores no entran: tienen pocas opciones de 80 %+
    y las de córners prometían de más.
  - Probabilidad final entre PROB_MIN y PROB_MAX.
  - En las ligas parejas (LIGAS_PAREJAS), resultado y doble oportunidad necesitan PROB_MIN_PAREJA. Ahí la doble
    oportunidad de 75–85 % se cumplía 1–2 puntos por debajo de lo prometido; en las desiguales, por encima.
  - Solo si la probabilidad supera la frecuencia de la liga en ese mercado (prob ≥ base). Las que quedaban por
    debajo de la liga cumplían 0.9 puntos menos de lo prometido; las de arriba, 0.7–3.5 puntos más.
  - Entre las que quedan, la que más se aparta de la liga (prob − base).
  - Ligas excluidas (LIGAS_EXCLUIDAS): Austria (76 % y 78 % de acierto en cada mitad, prometiendo 85 %) y Copa del
    Rey (76 % prometiendo 85 %; el 1X2 de las copas va sin cuotas). Tampoco los partidos «solo modelo».

Walk-forward sep-2024 a dic-2026 (20 competiciones, una selección por partido): 2ª mitad 84.6 % de acierto con
84.1 % prometido, en el 72 % de los partidos; cuota justa media 1.19. Ninguna combinación liga × mercado prometía
de más de forma significativa en la 1ª mitad.
"""
from __future__ import annotations

GRUPOS = {"Resultado", "Doble oportunidad", "Goles", "Goles por equipo", "Hándicap", "1er tiempo", "2º tiempo",
          "Amarillas", "Tiros a puerta", "Empate no válido", "Ambos marcan"}
PROB_MIN, PROB_MAX = 0.80, 0.90
PROB_MIN_PAREJA = 0.85
LIGAS_PAREJAS = {"MEX", "USA", "ARG", "B1", "E0"}  # RPS del mercado ≥ 0.204 y poca diferencia entre equipos
LIGAS_EXCLUIDAS = {"AUT", "CDR"}


def minimo(code: str, grupo: str) -> float:
    if code in LIGAS_PAREJAS and grupo in ("Resultado", "Doble oportunidad"):
        return PROB_MIN_PAREJA
    return PROB_MIN


def elegir(sels: list[dict], code: str, solo_modelo: bool = False) -> dict | None:
    """sels: filas de dashboard_export.market_rows ({codigo, grupo, mercado, prob, base}). Devuelve la elegida o None."""
    if solo_modelo or code in LIGAS_EXCLUIDAS:
        return None
    cands = [s for s in sels if s["grupo"] in GRUPOS and s.get("base") is not None
             and minimo(code, s["grupo"]) <= s["prob"] <= PROB_MAX and s["prob"] >= s["base"]]
    return max(cands, key=lambda s: (s["prob"] - s["base"], s["prob"]), default=None)


if __name__ == "__main__":
    s = [{"codigo": "1X", "grupo": "Doble oportunidad", "mercado": "A o empate", "prob": 0.83, "base": 0.70},
         {"codigo": "goles_menos:3.5", "grupo": "Goles", "mercado": "Menos de 3.5", "prob": 0.86, "base": 0.78},
         {"codigo": "cor_mas:7.5", "grupo": "Córners", "mercado": "Más de 7.5 córners", "prob": 0.85, "base": 0.50},
         {"codigo": "hc_v:+1.5", "grupo": "Hándicap", "mercado": "B +1.5", "prob": 0.91, "base": 0.70}]
    assert elegir(s, "I1")["codigo"] == "1X"          # más ventaja sobre la liga; córners y >90 % fuera
    assert elegir(s, "MEX")["codigo"] == "goles_menos:3.5"  # liga pareja: doble oportunidad necesita 85 %
    assert elegir(s, "AUT") is None and elegir(s, "I1", solo_modelo=True) is None
    print("ok")
