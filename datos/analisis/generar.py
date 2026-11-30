import html, math, os, sys
import pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from contenido import A, B

AQUI = os.path.dirname(__file__)
P = pd.read_csv(os.path.join(AQUI, "partidos38.csv"))
FX = pd.concat([pd.read_csv(os.path.expanduser(f"~/.claude/skills/futbol-predictor/datos/{c}_fixtures.csv")).assign(comp=c) for c in ("SP1", "E0")])
esc = html.escape
DIAS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def fecha(d, h):
    t = pd.Timestamp(d)
    return f"{DIAS[t.day_of_week]} {t.day} {MESES[t.month - 1]} · {h}"


def pois(l, k):
    return math.exp(-l) * l ** k / math.factorial(k)


def matriz(lh, la, n=10):
    return [[pois(lh, i) * pois(la, j) for j in range(n)] for i in range(n)]


def extras(r):
    M = matriz(r.goles_local, r.goles_visita)
    fav_local = r.p_local_aj >= r.p_visita_aj
    m2 = sum(M[i][j] for i in range(10) for j in range(10) if (i - j if fav_local else j - i) >= 2)
    i, j = max(((i, j) for i in range(7) for j in range(7)), key=lambda x: M[x[0]][x[1]])
    return fav_local, m2, f"{i}-{j}"


def barra(pl, pe, pv, nl, nv):
    seg = lambda cls, p, lab: f'<span class="seg {cls}" style="flex-basis:{p*100:.1f}%" title="{esc(lab)} {p:.0%}"><b>{p:.0%}</b></span>'
    return (f'<div class="bar" role="img" aria-label="{esc(nl)} {pl:.0%}, empate {pe:.0%}, {esc(nv)} {pv:.0%}">'
            + seg("l", pl, nl) + seg("e", pe, "Empate") + seg("v", pv, nv) + "</div>"
            + f'<div class="barlab"><span>{esc(nl)}</span><span>Empate</span><span>{esc(nv)}</span></div>')


def nivel_rot(t):
    t = t.lower()
    return "alta" if t.startswith("alta") else "media" if t.startswith("media") else "baja"


def tarjeta(r, jornada):
    k = f"{r.local}|{r.visitante}"
    a = A[k]
    fav_local, m2, ms = extras(r)
    fav = r.local if fav_local else r.visitante
    pmax = max(r.p_local_aj, r.p_empate_aj, r.p_visita_aj)
    pareja = pmax < 0.45
    nr = nivel_rot(a["rot"])
    stats = [("Goles esperados", f"{r.goles_local:.1f} – {r.goles_visita:.1f}"),
             ("Más de 2.5", f"{r.over_2_5:.0%}"), ("Ambos marcan", f"{r.ambos_marcan:.0%}"),
             (f"{fav} gana por 2+", f"{m2:.0%}"), ("Marcador más probable", ms)]
    st = "".join(f'<div class="st"><span>{esc(a_)}</span><b>{esc(b_)}</b></div>' for a_, b_ in stats)
    chips = f'<span class="chip rot-{nr}">Rotación {esc(a["rot"])}</span>'
    if pareja:
        chips += '<span class="chip parejo">Sin favorito claro</span>'
    if r.clasico:
        chips += '<span class="chip derbi">Clásico / derbi</span>'
    return f'''<article class="match" id="m-{abs(hash(k)) % 10**8}">
  <header class="mh"><div class="when">{esc(fecha(r.fecha, r.hora))} · {esc(jornada)}</div>
    <h3><span>{esc(r.local)}</span> <i>vs</i> <span>{esc(r.visitante)}</span></h3>
    <p class="tag">{esc(a["tag"])}</p><div class="chips">{chips}</div></header>
  {barra(r.p_local_aj, r.p_empate_aj, r.p_visita_aj, r.local, r.visitante)}
  <div class="stats">{st}</div>
  <dl class="txt">
    <div><dt>Contexto</dt><dd>{esc(a["ctx"])}</dd></div>
    <div><dt>Bajas y dudas</dt><dd>{esc(a["bajas"])}</dd></div>
    <div class="lect"><dt>Lectura</dt><dd>{esc(a["lectura"])}</dd></div>
    <div class="risk"><dt>Riesgo</dt><dd>{esc(a["riesgo"])}</dd></div>
  </dl>
</article>'''


def seccion(liga, sid, titulo, sub):
    x = P[P.liga == liga].sort_values(["fecha", "hora"])
    jor = {"LaLiga": "Jornada 13", "Premier League": "Jornada 11", "Champions League": "Fase de liga, jornada 5 de 8"}[liga]
    cards = "\n".join(tarjeta(r, jor) for r in x.itertuples(index=False))
    return f'<section id="{sid}"><div class="sh"><h2>{esc(titulo)}</h2><p>{esc(sub)}</p></div>{cards}</section>'


def siguiente():
    rows = []
    for (h, a), (nh, na, nota) in B.items():
        f = FX[(FX.home == h) & (FX.away == a)].iloc[0]
        o = [f.odds_h, f.odds_d, f.odds_a]
        inv = [1 / x for x in o]
        s = sum(inv)
        p = [x / s for x in inv]
        comp = "LaLiga · J14" if f.comp == "SP1" else "Premier · J12"
        rows.append((f.date, f.hora, f'''<article class="mini">
  <div class="when">{esc(fecha(f.date, f.hora))} · {comp}</div>
  <h4>{esc(nh)} <i>vs</i> {esc(na)}</h4>
  {barra(p[0], p[1], p[2], nh, na)}
  <p>{esc(nota)}</p></article>'''))
    rows.sort(key=lambda x: (x[0], x[1]))
    return "\n".join(r[2] for r in rows)


CLAVES = [
    ("Bajas que cambian partidos", "Igor Thiago (Brentford, sancionado), Xhaka (Sunderland), Saka y quizá Zubimendi (Arsenal), la defensa del Napoli, seis titulares del Galatasaray y Andrés Martín (Racing)."),
    ("Dónde se rota", "El Villarreal en el Camp Nou (el miércoles se juega la vida en Praga), el Betis en Bratislava, el Barça en Bakú y el Celta en el Bernabéu (Europa League el jueves)."),
    ("Sin favorito claro", "Coventry–Palace, Feyenoord–Porto, Shakhtar–Fenerbahçe, Galatasaray–Villa y Alavés–Deportivo: ninguno pasa de 45%."),
    ("El modelo discrepa del mercado", "Brujas–Liverpool y Sporting–United: el modelo ve al local más fuerte de lo que dicen las casas."),
    ("Goles", "Muchos: Racing–Real Sociedad, Liverpool–United, Leipzig–Lens, Madrid–PSV. Pocos: Getafe–Atlético, Athletic–Espanyol, Alavés–Deportivo."),
    ("Tras el parón", "Es la primera jornada después de las selecciones: los sudamericanos vuelven el jueves y varios jugadores regresaron tocados. Las alineaciones se confirman unos 60 minutos antes."),
]

claves = "".join(f'<li><b>{esc(t)}</b><span>{esc(d)}</span></li>' for t, d in CLAVES)
css = open(os.path.join(AQUI, "estilo.css"), encoding="utf-8").read()
page = f'''<title>Pronósticos 20–30 noviembre</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700&family=Source+Sans+3:wght@400;600;700&display=swap">
<style>{css}</style>
<div class="wrap">
<header class="top">
  <p class="eyebrow">Análisis partido a partido · actualizado 18 nov 2026</p>
  <h1>LaLiga, Premier y Champions<br>del 20 al 30 de noviembre</h1>
  <p class="lede">Probabilidades del modelo (mezcla con las casas de apuestas donde hay cuotas), con la lectura de contexto: bajas, rotaciones por el calendario europeo, lo que cada equipo se juega y los riesgos. Horas en tiempo local.</p>
  <nav class="nav"><a href="#laliga">LaLiga · J13</a><a href="#premier">Premier · J11</a><a href="#champions">Champions · J5</a><a href="#siguiente">27–30 nov</a></nav>
</header>
<section class="claves"><h2>Claves de la semana</h2><ul>{claves}</ul></section>
{seccion("LaLiga", "laliga", "LaLiga · Jornada 13", "20 al 23 de noviembre. Ningún equipo juega entre semana antes; seis tienen Europa entre el 24 y el 26.")}
{seccion("Premier League", "premier", "Premier League · Jornada 11", "21 al 23 de noviembre, la primera jornada después del parón de selecciones.")}
{seccion("Champions League", "champions", "Champions League · Jornada 5", "24 y 25 de noviembre. Los ocho primeros van directo a octavos; del 9º al 24º, play-off; del 25º en adelante, eliminados.")}
<section id="siguiente"><div class="sh"><h2>Fin de semana del 27 al 30 de noviembre</h2>
<p>Vista previa con las probabilidades de las casas (sin el margen). El análisis completo con el modelo saldrá en el dashboard cuando entren en su horizonte de pronóstico, y dependerá de cómo salgan de la Champions y la Europa League.</p></div>
<div class="minis">{siguiente()}</div></section>
<footer class="foot"><p>Fuentes de bajas al 18 de noviembre: Fantasy Football Scout, Jornada Perfecta y Soccernews; pueden cambiar antes de cada partido. El modelo combina Dixon-Coles, tiros a puerta y Elo, y pesa 90% las cuotas cuando existen.</p>
<p>Son probabilidades, no consejos de apuesta. Si apuestas, hazlo con dinero que puedas perder.</p></footer>
</div>'''
open(os.path.join(AQUI, "pronosticos_20_30_nov.html"), "w", encoding="utf-8").write(page)
print("ok", len(page))
