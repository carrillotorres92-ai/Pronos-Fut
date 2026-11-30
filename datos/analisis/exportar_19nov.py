"""Escribe analisis.json (dataset «analisis» del dashboard) a partir de los textos de contenido.py y
contenido_b.py y de las cifras publicadas (partidos38.csv, partidos_b.csv) y las cuotas de los fixtures.

Filas: tipo «clave» (general, o con `liga` para las claves de una liga), «partido» (análisis completo) y
«previa» (siguiente jornada, probabilidades de las casas sin margen; nulas si aún no hay cuotas).
"""
import json, math, os, sys
import pandas as pd

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import contenido as C1
import contenido_b as C2

DATOS = os.path.dirname(AQUI)
ORDEN = ["LaLiga", "Premier League", "Champions League", "Liga MX", "Serie A", "Bundesliga", "Ligue 1"]
JORNADA = {"LaLiga": "Jornada 13", "Premier League": "Jornada 11", "Champions League": "Fase de liga · jornada 5 de 8",
           "Liga MX": "Jornada 17 (última)", "Serie A": "Jornada 12", "Bundesliga": "Jornada 10", "Ligue 1": "Jornada 11"}
COMP = {"SP1": "LaLiga", "E0": "Premier League", "F1": "Ligue 1", "I1": "Serie A", "D1": "Bundesliga"}
CLAVES = [
    ("Bajas que cambian partidos", "Igor Thiago (Brentford, sancionado), Xhaka (Sunderland), Saka y quizá Zubimendi (Arsenal), la defensa del Napoli y la del Milan, seis titulares del Galatasaray, Yildiz (Juventus) y Guirassy (Dortmund)."),
    ("Dónde se rota", "El Villarreal en el Camp Nou (el miércoles se juega la vida en Praga), el Betis en Bratislava, el Barça en Bakú, el Celta en el Bernabéu, y en Liga MX los clasificados antes de la Liguilla."),
    ("Sin favorito claro", "Coventry–Palace, Feyenoord–Porto, Shakhtar–Fenerbahçe, Santos–León, Augsburg–Mainz y Lorient–Rennes: ninguno pasa de 45%."),
    ("El modelo discrepa del mercado", "Brujas–Liverpool, Sporting–United y Elversberg–Freiburg: el modelo ve al local más fuerte que las casas."),
    ("Tras el parón", "Es la primera jornada después de las selecciones. Las bajas son las publicadas al 18–19 de noviembre, y las alineaciones se confirman unos 60 minutos antes."),
]


def pois(l, k):
    return math.exp(-l) * l ** k / math.factorial(k)


def extras(r):
    M = [[pois(r.goles_local, i) * pois(r.goles_visita, j) for j in range(10)] for i in range(10)]
    fl = r.p_local_aj >= r.p_visita_aj
    m2 = sum(M[i][j] for i in range(10) for j in range(10) if (i - j if fl else j - i) >= 2)
    i, j = max(((i, j) for i in range(7) for j in range(7)), key=lambda x: M[x[0]][x[1]])
    return (r.local if fl else r.visitante), m2, f"{i}-{j}"


def nivel(t):
    t = t.lower()
    return "alta" if t.startswith("alta") else "media" if t.startswith("media") else "baja"


rows = [{"tipo": "clave", "liga": None, "orden": k, "titulo": t, "texto": d} for k, (t, d) in enumerate(CLAVES)]
for liga, cl in C2.CLAVES_LIGA.items():
    rows += [{"tipo": "clave", "liga": liga, "orden": k, "titulo": t, "texto": d} for k, (t, d) in enumerate(cl)]

P = pd.concat([pd.read_csv(os.path.join(AQUI, "partidos38.csv")), pd.read_csv(os.path.join(AQUI, "partidos_b.csv"))])
A = {**C1.A, **C2.A}
falta = [f"{r.local}|{r.visitante}" for r in P.itertuples() if f"{r.local}|{r.visitante}" not in A]
assert not falta, falta
for r in P.sort_values(["fecha", "hora"]).itertuples(index=False):
    a = A[f"{r.local}|{r.visitante}"]
    fav, m2, ms = extras(r)
    rows.append({"tipo": "partido", "liga": r.liga, "orden_liga": ORDEN.index(r.liga), "jornada": JORNADA[r.liga],
                 "fecha": r.fecha, "hora": r.hora, "local": r.local, "visitante": r.visitante,
                 "p_local": round(r.p_local_aj, 4), "p_empate": round(r.p_empate_aj, 4), "p_visita": round(r.p_visita_aj, 4),
                 "fuente": "modelo" if r.fuente != "mercado" else "modelo + casas",
                 "goles_local": round(r.goles_local, 2), "goles_visita": round(r.goles_visita, 2),
                 "over_2_5": round(r.over_2_5, 4), "ambos_marcan": round(r.ambos_marcan, 4),
                 "favorito": fav, "p_gana_2_mas": round(m2, 4), "marcador_probable": ms,
                 "titular": a["tag"], "contexto": a["ctx"], "bajas": a["bajas"], "lectura": a["lectura"], "riesgo": a["riesgo"],
                 "rotacion": a["rot"], "rotacion_nivel": nivel(a["rot"]),
                 "parejo": bool(max(r.p_local_aj, r.p_empate_aj, r.p_visita_aj) < 0.45), "clasico": bool(r.clasico)})

FX = pd.concat([pd.read_csv(os.path.join(DATOS, f"{c}_fixtures.csv")).assign(comp=c) for c in COMP])
previas = [(("SP1" if h in set(FX[FX.comp == "SP1"].home) else "E0"), h, a, v) for (h, a), v in C1.B.items()]
previas += [(c, h, a, v) for (c, h, a), v in C2.B.items()]
for c, h, a, (nh, na, nota) in previas:
    f = FX[(FX.comp == c) & (FX.home == h) & (FX.away == a)].iloc[0]
    o = [f.odds_h, f.odds_d, f.odds_a]
    p = [None] * 3
    if all(pd.notna(x) and x > 1 for x in o):
        inv = [1 / x for x in o]
        p = [round(x / sum(inv), 4) for x in inv]
    liga = COMP[c]
    rows.append({"tipo": "previa", "liga": liga, "orden_liga": ORDEN.index(liga), "jornada": "Siguiente jornada · vista previa",
                 "fecha": f.date, "hora": f.hora, "local": nh, "visitante": na,
                 "p_local": p[0], "p_empate": p[1], "p_visita": p[2], "lectura": nota, "fuente": "casas"})

out = os.path.join(DATOS, "dashboard", "analisis.json")
json.dump(rows, open(out, "w", encoding="utf-8"), ensure_ascii=False)
print(out, len(rows), {t: sum(r["tipo"] == t for r in rows) for t in ("clave", "partido", "previa")})
