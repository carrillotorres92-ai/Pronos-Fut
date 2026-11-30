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
import actualizacion as UP  # 21-nov: última hora, bajas corregidas, claves nuevas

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


CLAVES = UP.CLAVES
CLAVES_LIGA = {**C2.CLAVES_LIGA, **UP.CLAVES_LIGA}
CAMPO = {"nov": "nov", "bajas": "bajas", "lectura": "lectura", "riesgo": "riesgo", "ctx": "ctx", "tag": "tag"}

# probabilidades más recientes publicadas (partidos aún por jugar); los ya jugados conservan las de antes del pitido
PUB = {(r["local"], r["visitante"]): r for r in json.load(open(os.path.join(DATOS, "dashboard", "partidos.json"), encoding="utf-8"))}
RES = {}
_rf = os.path.join(AQUI, "resultados.json")
if os.path.exists(_rf):
    RES = json.load(open(_rf, encoding="utf-8"))


def nota_resultado(r, gl, gv):
    p = {"L": r.p_local_aj, "E": r.p_empate_aj, "V": r.p_visita_aj}
    o = "L" if gl > gv else "V" if gv > gl else "E"
    fav = max(p, key=p.get)
    nom = {"L": "la victoria del " + r.local, "E": "el empate", "V": "la victoria del " + r.visitante}
    a_nom = "al empate" if o == "E" else "a " + nom[o]
    txt = f"Final {r.local} {gl}-{gv} {r.visitante}. El pronóstico daba {round(p[o] * 100)}% {a_nom}"
    if o == fav:
        txt += ", el resultado más probable."
    elif p[o] < 0.25:
        txt += f": fue una sorpresa (el favorito era {nom[fav].replace('la victoria del ', '')}, con {round(p[fav] * 100)}%)."
    else:
        txt += f"; el más probable era {nom[fav]} ({round(p[fav] * 100)}%)."
    return txt


rows = [{"tipo": "clave", "liga": None, "orden": k, "titulo": t, "texto": d} for k, (t, d) in enumerate(CLAVES)]
for liga, cl in CLAVES_LIGA.items():
    rows += [{"tipo": "clave", "liga": liga, "orden": k, "titulo": t, "texto": d} for k, (t, d) in enumerate(cl)]

P = pd.concat([pd.read_csv(os.path.join(AQUI, "partidos38.csv")), pd.read_csv(os.path.join(AQUI, "partidos_b.csv"))])
A = {k: dict(v) for k, v in {**C1.A, **C2.A}.items()}
falta = [f"{r.local}|{r.visitante}" for r in P.itertuples() if f"{r.local}|{r.visitante}" not in A]
assert not falta, falta
sobra = [k for k in UP.U if k not in A]
assert not sobra, sobra
for k, cambios in UP.U.items():
    for c, v in cambios.items():
        A[k][CAMPO[c]] = v
# refresca cifras con lo publicado más reciente
NUM = ["p_local_aj", "p_empate_aj", "p_visita_aj", "goles_local", "goles_visita", "over_2_5", "ambos_marcan"]
P = P.reset_index(drop=True)
n_ref = 0
for i, r in P.iterrows():
    k = f"{r.local}|{r.visitante}"
    q = PUB.get((r.local, r.visitante))
    if q is None or k in RES:
        continue
    for c in NUM:
        if q.get(c) is not None:
            P.at[i, c] = q[c]
    P.at[i, "fuente"] = "modelo" if q.get("solo_modelo") else "mercado"
    n_ref += 1
print("cifras refrescadas:", n_ref, "· resultados:", len(RES))
for r in P.sort_values(["fecha", "hora"]).itertuples(index=False):
    k = f"{r.local}|{r.visitante}"
    a = A[k]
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
    if a.get("nov"):
        rows[-1]["novedades"] = a["nov"]
        rows[-1]["actualizado"] = UP.FECHA
    if k in RES:
        gl, gv = RES[k]["gl"], RES[k]["gv"]
        rows[-1]["resultado"] = f"{gl}-{gv}"
        rows[-1]["resultado_nota"] = nota_resultado(r, gl, gv)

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
