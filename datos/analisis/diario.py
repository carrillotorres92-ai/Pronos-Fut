"""Análisis diario (desde el 22-nov-2026): reemplaza a exportar.py para el sitio y el dashboard.

Los textos viven en textos.json (una entrada por partido, clave "Local|Visitante|AAAA-MM-DD") y las claves de la
semana en claves.json. Las cifras salen siempre de lo último publicado (dashboard/partidos.json) y los marcadores de
resultados.json. Así la tarea diaria solo escribe texto; nunca toca código.

Comandos (desde esta carpeta, con FUTBOL_DATA_DIR definido):
  python diario.py sembrar              crea textos.json y claves.json a partir de contenido*.py + actualizacion.py (una vez)
  python diario.py pendientes [--dias 3] lista en JSON los partidos de las 7 ligas de hoy a +dias: si tienen texto y de cuándo
  python diario.py guardar ARCHIVO.json  agrega o reemplaza fichas (lista de objetos con local, visitante, fecha y campos)
  python diario.py claves ARCHIVO.json   reemplaza claves.json ({"general": [[titulo, texto]...], "ligas": {liga: [...]}})
  python diario.py armar                 escribe dashboard/analisis.json: fichas de hoy a +3 días, vistas previas de +4 a +7
"""
import json, math, os, sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

AQUI = os.path.dirname(os.path.abspath(__file__))
DATOS = os.environ.get("FUTBOL_DATA_DIR") or os.path.dirname(AQUI)
TEXTOS = os.path.join(AQUI, "textos.json")
CLAVES = os.path.join(AQUI, "claves.json")
CRUCES = os.path.join(AQUI, "cruces.json")   # scripts/cruces.py proximos: incentivo por posición final
# Desde el 22-nov-2026 el análisis cubre todas las ligas del modelo menos las de LIGAS_FUERA.
# ORDEN solo fija cuáles van primero; las demás siguen en orden alfabético.
ORDEN = ["LaLiga", "Premier League", "Champions League", "Liga MX", "Serie A", "Bundesliga", "Ligue 1",
         "Europa League", "Conference League", "MLS", "Brasileirão", "Liga Profesional Argentina", "Eredivisie",
         "Primeira Liga", "Superliga de Turquía", "Primera División de Bélgica", "Bundesliga de Austria", "2. Bundesliga", "Eliteserien", "Segunda División", "Eerste Divisie", "Saudi Pro League"]
LIGAS_FUERA = {"Copa del Rey"}


def cubre(liga):
    return bool(liga) and liga not in LIGAS_FUERA


def orden_ligas(ligas):
    """Posición de cada liga: primero las de ORDEN, luego las demás en orden alfabético."""
    return {l: i for i, l in enumerate(sorted(set(ligas), key=lambda l: (l not in ORDEN, ORDEN.index(l) if l in ORDEN else 0, l)))}


def _p(x):
    return f"{round((x or 0) * 100)}%"


def ficha_auto(r, fav, m2, ms):
    """Ficha escrita solo con lo que sabe el modelo, para partidos sin texto de noticias.
    No inventa bajas ni contexto: lo que no se revisó lo dice."""
    loc, vis = r["local"], r["visitante"]
    ps = {loc: r["p_local_aj"], "Empate": r["p_empate_aj"], vis: r["p_visita_aj"]}
    top = max(ps, key=ps.get)
    pf = ps[top]
    if top == "Empate":
        tag = f"Partido cerrado: el empate es lo más probable ({_p(pf)})."
    elif pf >= 0.6:
        tag = f"{top} parte como favorito claro ({_p(pf)})."
    elif pf >= 0.45:
        tag = f"Ventaja para {top} ({_p(pf)}), sin margen amplio."
    else:
        tag = f"Partido parejo: nadie pasa de 45% ({loc} {_p(ps[loc])}, {vis} {_p(ps[vis])})."
    ctx = []
    if r.get("jornada"):
        ctx.append(f"{r['jornada']}.")
    if r.get("desc_local") is not None and r.get("desc_visita") is not None:
        ctx.append(f"{loc} llega con {r['desc_local']} días de descanso y {vis} con {r['desc_visita']}.")
    for lado, eq in (("local", loc), ("visita", vis)):
        if r.get(f"sig_{lado}") and r.get(f"sig_{lado}_dias") is not None:
            ctx.append(f"Después, {eq} tiene {r[f'sig_{lado}']} (en {r[f'sig_{lado}_dias']} días).")
    if r.get("arbitro"):
        ctx.append(f"Árbitro: {r['arbitro']}.")
    lectura = (f"El modelo espera {r['goles_local']:.1f} goles de {loc} y {r['goles_visita']:.1f} de {vis}: "
               f"más de 2.5 goles tiene {_p(r['over_2_5'])} y ambos marcan {_p(r['ambos_marcan'])}. "
               f"Marcador más probable: {ms}. {fav} gana por 2 o más: {_p(m2)}.")
    if r.get("solo_modelo"):
        lectura += " Sin cuotas de casas publicadas: es solo el modelo."
    cerca = [r.get(f"sig_{l}_dias") for l in ("local", "visita") if r.get(f"sig_{l}_dias") is not None]
    carga = max(r.get("carga14_local") or 0, r.get("carga14_visita") or 0)
    if (cerca and min(cerca) <= 3) or carga >= 4:
        rot = "Media: hay otro partido cercano que puede llevar a rotar."
    else:
        rot = "Baja: sin un partido cercano que obligue a rotar."
    if pf < 0.45:
        riesgo = "Alto: ningún resultado se separa; mejor mercados de goles o doble oportunidad que el ganador."
    elif rot.startswith("Media"):
        riesgo = "Medio: el favorito puede rotar por el calendario; revisa la alineación."
    elif r.get("solo_modelo"):
        riesgo = "Medio: sin cuotas para contrastar al modelo."
    else:
        riesgo = "Normal para un partido con favorito; revisa la alineación antes de apostar."
    return {"tag": tag, "ctx": " ".join(ctx) or "Sin contexto adicional revisado.",
            "bajas": "Sin parte de bajas revisado para este partido: confirma las alineaciones antes de apostar.",
            "lectura": lectura, "riesgo": riesgo, "rot": rot}
CAMPOS = ["tag", "ctx", "bajas", "lectura", "riesgo", "rot", "nov"]
MX = ZoneInfo("America/Mexico_City")


def leer(p, defecto=None):
    if not os.path.exists(p):
        return defecto
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def escribir(p, datos):
    with open(p, "w", encoding="utf-8", newline="") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1)


def hoy():
    return datetime.now(MX).date()


def clave(local, visitante, fecha):
    return f"{local}|{visitante}|{fecha}"


def partidos():
    return leer(os.path.join(DATOS, "dashboard", "partidos.json"), [])


# ---------------------------------------------------------------- sembrar
def sembrar():
    sys.path.insert(0, AQUI)
    import pandas as pd
    import contenido as C1, contenido_b as C2, actualizacion as UP
    A = {k: dict(v) for k, v in {**C1.A, **C2.A}.items()}
    for k, cambios in UP.U.items():
        if k in A:
            A[k].update(cambios)
    P = pd.concat([pd.read_csv(os.path.join(AQUI, "partidos38.csv")), pd.read_csv(os.path.join(AQUI, "partidos_b.csv"))])
    textos = leer(TEXTOS, {})
    for r in P.itertuples():
        a = A.get(f"{r.local}|{r.visitante}")
        if not a:
            continue
        e = {c: a.get(c, "") for c in CAMPOS}
        e.update(liga=r.liga, local=r.local, visitante=r.visitante, fecha=r.fecha, escrito=UP.FECHA if a.get("nov") else "19 nov 2026")
        textos[clave(r.local, r.visitante, r.fecha)] = e
    # notas de las vistas previas (sin fecha en la clave: se buscan por nombres)
    previas = {}
    for (h, a), (nh, na, nota) in C1.B.items():
        previas[f"{nh}|{na}"] = nota
    for (c, h, a), (nh, na, nota) in C2.B.items():
        previas[f"{nh}|{na}"] = nota
    textos["__previas__"] = previas
    escribir(TEXTOS, textos)
    ligas = {**C2.CLAVES_LIGA, **UP.CLAVES_LIGA}
    escribir(CLAVES, {"escrito": UP.FECHA, "general": [list(x) for x in UP.CLAVES], "ligas": {k: [list(x) for x in v] for k, v in ligas.items()}})
    print(f"textos.json: {len(textos) - 1} fichas, {len(previas)} notas de vistas previas · claves.json listo")


# ---------------------------------------------------------------- cruces
def textos_cruce(cruces, r):
    """Textos de incentivo por posición (siguiente ronda) de cada equipo del partido, o lista vacía."""
    c = cruces.get(clave(r["local"], r["visitante"], r["fecha"])) or {}
    return [{"equipo": k, "texto": v["texto"], "especula": bool(v.get("especula"))}
            for k, v in c.items() if k != "liga" and isinstance(v, dict) and v.get("texto")]


# ---------------------------------------------------------------- pendientes
def pendientes(dias=3):
    t = hoy()
    textos = leer(TEXTOS, {})
    cruces = leer(CRUCES, {})
    ahora = datetime.now(MX).strftime("%H:%M")
    out = []
    for r in sorted(partidos(), key=lambda x: (x["fecha"], x["hora"] or "")):
        if not cubre(r["liga"]):
            continue
        f = date.fromisoformat(r["fecha"])
        if not (t <= f <= t + timedelta(days=dias)):
            continue
        if f == t and (r["hora"] or "23:59") <= ahora:
            continue  # ya empezó
        e = textos.get(clave(r["local"], r["visitante"], r["fecha"]))
        out.append({"liga": r["liga"], "fecha": r["fecha"], "hora": r["hora"], "local": r["local"], "visitante": r["visitante"],
                    "p_local": round(r["p_local_aj"], 3), "p_empate": round(r["p_empate_aj"], 3), "p_visita": round(r["p_visita_aj"], 3),
                    "goles": [round(r["goles_local"], 2), round(r["goles_visita"], 2)], "solo_modelo": bool(r.get("solo_modelo")),
                    "tiene_texto": bool(e), "escrito": e.get("escrito") if e else None, "nota_modelo": r.get("nota") or "",
                    "cruce": textos_cruce(cruces, r)})
    print(json.dumps(out, ensure_ascii=False, indent=1))


# ---------------------------------------------------------------- guardar / claves
def guardar(ruta, fecha_texto=None):
    nuevos = leer(ruta, [])
    textos = leer(TEXTOS, {})
    meses = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
    d = hoy()
    fecha_texto = fecha_texto or f"{d.day} {meses[d.month - 1]} {d.year}"
    n = 0
    for e in nuevos:
        falta = [c for c in ("local", "visitante", "fecha", "liga") if not e.get(c)]
        if falta:
            sys.exit(f"Ficha sin {falta}: {e}")
        k = clave(e["local"], e["visitante"], e["fecha"])
        base = textos.get(k, {})
        base.update({c: e[c] for c in CAMPOS + ["liga", "local", "visitante", "fecha"] if c in e and e[c] not in (None,)})
        base["escrito"] = e.get("escrito") or fecha_texto
        for c in ("tag", "ctx", "bajas", "lectura", "riesgo", "rot"):
            if not base.get(c):
                sys.exit(f"La ficha {k} no tiene «{c}»; una ficha nueva necesita los seis campos.")
        textos[k] = base
        n += 1
    escribir(TEXTOS, textos)
    print(f"guardadas {n} fichas en textos.json ({len(textos) - 1} en total)")


def guardar_claves(ruta):
    c = leer(ruta)
    assert isinstance(c.get("general"), list) and isinstance(c.get("ligas", {}), dict), "formato: {general: [[t, x]], ligas: {liga: [[t, x]]}}"
    c.setdefault("escrito", hoy().isoformat())
    escribir(CLAVES, c)
    print("claves.json actualizado")


# ---------------------------------------------------------------- armar
def pois(l, k):
    return math.exp(-l) * l ** k / math.factorial(k)


def extras(r):
    gl, gv = r["goles_local"], r["goles_visita"]
    M = [[pois(gl, i) * pois(gv, j) for j in range(10)] for i in range(10)]
    fl = r["p_local_aj"] >= r["p_visita_aj"]
    m2 = sum(M[i][j] for i in range(10) for j in range(10) if (i - j if fl else j - i) >= 2)
    i, j = max(((i, j) for i in range(7) for j in range(7)), key=lambda x: M[x[0]][x[1]])
    return (r["local"] if fl else r["visitante"]), m2, f"{i}-{j}"


def nivel(t):
    t = (t or "").lower()
    return "alta" if t.startswith("alta") else "media" if t.startswith("media") else "baja"


def nota_resultado(r, gl, gv):
    p = {"L": r["p_local_aj"], "E": r["p_empate_aj"], "V": r["p_visita_aj"]}
    o = "L" if gl > gv else "V" if gv > gl else "E"
    fav = max(p, key=p.get)
    nom = {"L": "la victoria del " + r["local"], "E": "el empate", "V": "la victoria del " + r["visitante"]}
    a_nom = "al empate" if o == "E" else "a " + nom[o]
    txt = f"Final {r['local']} {gl}-{gv} {r['visitante']}. El pronóstico daba {round(p[o] * 100)}% {a_nom}"
    if o == fav:
        return txt + ", el resultado más probable."
    if p[o] < 0.25:
        return txt + f": fue una sorpresa (el favorito era {nom[fav].replace('la victoria del ', '')}, con {round(p[fav] * 100)}%)."
    return txt + f"; el más probable era {nom[fav]} ({round(p[fav] * 100)}%)."


def armar():
    t = hoy()
    textos = leer(TEXTOS, {})
    previas_notas = textos.get("__previas__", {})
    res = leer(os.path.join(AQUI, "resultados.json"), {})
    cruces = leer(CRUCES, {})
    cl = leer(CLAVES, {"general": [], "ligas": {}})
    rows = [{"tipo": "clave", "liga": None, "orden": i, "titulo": a, "texto": b} for i, (a, b) in enumerate(cl.get("general", []))]
    for liga, xs in cl.get("ligas", {}).items():
        rows += [{"tipo": "clave", "liga": liga, "orden": i, "titulo": a, "texto": b} for i, (a, b) in enumerate(xs)]
    n_p = n_v = n_a = 0
    todos = [r for r in partidos() if cubre(r["liga"])]
    posicion = orden_ligas(r["liga"] for r in todos)
    for r in sorted(todos, key=lambda x: (x["fecha"], x["hora"] or "")):
        f = date.fromisoformat(r["fecha"])
        if f < t or f > t + timedelta(days=7):
            continue
        e = textos.get(clave(r["local"], r["visitante"], r["fecha"]))
        base = {"liga": r["liga"], "orden_liga": posicion[r["liga"]], "fecha": r["fecha"], "hora": r["hora"],
                "local": r["local"], "visitante": r["visitante"],
                "p_local": round(r["p_local_aj"], 4), "p_empate": round(r["p_empate_aj"], 4), "p_visita": round(r["p_visita_aj"], 4)}
        if f <= t + timedelta(days=3):
            fav, m2, ms = extras(r)
            automatica = not e
            if automatica:  # sin noticias escritas: ficha con lo que sabe el modelo
                e = ficha_auto(r, fav, m2, ms)
                n_a += 1
            row = {"tipo": "partido", **base, "jornada": r.get("jornada") or "",
                   "fuente": "modelo" if r.get("solo_modelo") else "modelo + casas",
                   "goles_local": round(r["goles_local"], 2), "goles_visita": round(r["goles_visita"], 2),
                   "over_2_5": round(r["over_2_5"], 4), "ambos_marcan": round(r["ambos_marcan"], 4),
                   "favorito": fav, "p_gana_2_mas": round(m2, 4), "marcador_probable": ms,
                   "titular": e["tag"], "contexto": e["ctx"], "bajas": e["bajas"], "lectura": e["lectura"], "riesgo": e["riesgo"],
                   "rotacion": e["rot"], "rotacion_nivel": nivel(e["rot"]),
                   "parejo": bool(max(r["p_local_aj"], r["p_empate_aj"], r["p_visita_aj"]) < 0.45), "clasico": bool(r.get("clasico")),
                   "automatica": automatica}
            cr = textos_cruce(cruces, r)
            if cr:
                row["cruce"] = cr
            if not automatica and e.get("escrito"):
                row["revisado"] = e["escrito"]  # fecha en que se revisaron las noticias (se muestra en el sitio)
            if e.get("nov"):
                row["novedades"] = e["nov"]
                row["actualizado"] = e.get("escrito", "")
            rr = res.get(f"{r['local']}|{r['visitante']}")
            if rr and f == t:
                row["resultado"] = f"{rr['gl']}-{rr['gv']}"
                row["resultado_nota"] = nota_resultado(r, rr["gl"], rr["gv"])
            rows.append(row)
            n_p += 1
        else:
            nota = previas_notas.get(f"{r['local']}|{r['visitante']}", "")
            rows.append({"tipo": "previa", **base, "jornada": "Siguiente jornada, vista previa", "lectura": nota,
                         "fuente": "modelo" if r.get("solo_modelo") else "casas"})
            n_v += 1
    out = os.path.join(DATOS, "dashboard", "analisis.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False)
    print(f"{out}: {n_p} fichas completas ({n_a} solo con el modelo, sin noticias), {n_v} vistas previas, {len(rows) - n_p - n_v} claves")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a[0] == "sembrar":
        sembrar()
    elif a[0] == "pendientes":
        pendientes(int(a[a.index("--dias") + 1]) if "--dias" in a else 3)
    elif a[0] == "guardar":
        guardar(a[1])
    elif a[0] == "claves":
        guardar_claves(a[1])
    elif a[0] == "armar":
        armar()
    else:
        sys.exit(__doc__)
