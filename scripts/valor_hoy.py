"""Detector de momios inflados para los próximos días (fútbol).

Método (validado en 87,737 partidos de 22 ligas, 2015-2027, ver informes/valor_mercado.md):
  1. Precio justo = momio de Pinnacle sin margen (como el "valor intrínseco" de una acción).
  2. Momio inflado = la mejor casa paga más que el precio justo: EV = mejor_momio * p_justa - 1.
     Se marca si EV >= 2% y el momio es < 4 (los momios largos están sobrevaluados en todas las ligas).
  3. Contexto de fundamentales: índice de suerte de cada equipo = (dif. de goles - conversión de la liga
     x dif. de tiros a puerta) en sus últimos 8 partidos. El mercado castiga de más al equipo con mala suerte
     (coeficiente negativo en 21 de 21 ligas), así que un momio inflado de un equipo "desafortunado" tiene
     doble motivo.

Uso: python3 scripts/valor_hoy.py [dias=3]            (todas las casas de las regiones eu y uk: 2 créditos por liga)
     python3 scripts/valor_hoy.py --rutina             (rutina diaria: hasta el fin de mañana, hora de México, solo las
                                                        ligas con partidos y CASAS_RUTINA: 1 crédito por liga)
La clave de The Odds API la inyecta el proxy del entorno (cabecera x-api-key); nunca se guarda aquí.
Respuestas en caché en /tmp/tarea/odds_cache para no gastar créditos al repetir.
"""
import csv, difflib, json, os, sys, time, unicodedata, urllib.request
from datetime import datetime, timedelta, timezone
import warnings; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd

RUTINA = '--rutina' in sys.argv
_num = [a for a in sys.argv[1:] if a.isdigit()]
DIAS = int(_num[0]) if _num else 3
# Rutina: hasta 10 casas = 1 crédito por liga. Pinnacle (precio justo) + casas con operación en México o muy usadas.
CASAS_RUTINA = 'pinnacle,onexbet,codere_it,betway,betsson,williamhill,sport888,marathonbet,leovegas,unibet_uk'
CREDITOS_MIN = 25  # si quedan menos, no se gasta más (se avisa)
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = '/tmp/tarea/odds_cache'; FD = '/tmp/tarea/fd_raw'
os.makedirs(CACHE, exist_ok=True); os.makedirs(FD, exist_ok=True)
TEMP = '2627'
EV_MIN, EV_MAX, MOMIO_MAX, SUERTE_MALA = 0.02, 0.15, 4.0, -0.4
EXCHANGES = {'betfair_ex_eu', 'betfair_ex_uk', 'matchbook', 'smarkets', 'betfair_ex_au'}

# Odds API -> código football-data (para el índice de suerte); None = sin datos de tiros
DEPORTES = {
    'soccer_epl': 'E0', 'soccer_efl_champ': 'E1', 'soccer_england_league1': 'E2', 'soccer_england_league2': 'E3',
    'soccer_spain_la_liga': 'SP1', 'soccer_spain_segunda_division': 'SP2', 'soccer_italy_serie_a': 'I1',
    'soccer_italy_serie_b': 'I2', 'soccer_germany_bundesliga': 'D1', 'soccer_germany_bundesliga2': 'D2',
    'soccer_france_ligue_one': 'F1', 'soccer_netherlands_eredivisie': 'N1', 'soccer_portugal_primeira_liga': 'P1',
    'soccer_spl': 'SC0', 'soccer_belgium_first_div': 'B1', 'soccer_turkey_super_league': 'T1',
    'soccer_greece_super_league': 'G1', 'soccer_england_efl_cup': '*', 'soccer_spain_copa_del_rey': '*',
    'soccer_italy_coppa_italia': '*', 'soccer_germany_dfb_pokal': '*', 'soccer_france_coupe_de_france': '*',
    'soccer_uefa_champs_league': '*', 'soccer_uefa_europa_league': '*', 'soccer_uefa_europa_conference_league': '*',
    'soccer_saudi_arabia_pro_league': None, 'soccer_switzerland_superleague': None, 'soccer_poland_ekstraklasa': None,
    'soccer_germany_liga3': None, 'soccer_usa_mls': None,
}
INFERIORES = {'E1', 'E2', 'E3', 'SP2', 'I2', 'D2'}


def norm(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    for w in (' fc', 'fc ', ' afc', ' cf', 'cf ', ' sc', ' ac', 'ac ', ' cd', 'cd ', ' ud', 'ud ', 'sv ', ' 1.', 'rcd '):
        s = s.replace(w, ' ')
    return ' '.join(s.replace('.', ' ').replace('-', ' ').split())


def bajar(url, archivo):
    if os.path.exists(archivo) and time.time() - os.path.getmtime(archivo) < 6 * 3600:
        return open(archivo, 'rb').read()
    req = urllib.request.Request(url, headers={'x-api-key': os.environ.get('ODDS_API_KEY', 'proxy'), 'User-Agent': 'pronos'})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read(); rest = r.headers.get('x-requests-remaining')
    if rest is not None and rest.replace('.', '').isdigit():
        RESTANTES[0] = int(float(rest))
    open(archivo, 'wb').write(data)
    print(f'  {os.path.basename(archivo)}: créditos restantes {rest}', file=sys.stderr)
    return data


# ---------- índice de suerte por equipo (temporada actual, football-data)
conv = json.load(open(os.path.join(RAIZ, 'datos/valor_conv.json')))
suerte = {}  # liga -> {equipo: (suerte, partidos)}
for lg in set(v for v in DEPORTES.values() if v and v != '*'):
    f = f'{FD}/{lg}_{TEMP}.csv'
    if not os.path.exists(f) or time.time() - os.path.getmtime(f) > 24 * 3600:
        os.system(f'curl -sL -o {f} https://www.football-data.co.uk/mmz4281/{TEMP}/{lg}.csv')
    try:
        d = pd.read_csv(f, encoding='latin-1')
        d['date'] = pd.to_datetime(d.Date, dayfirst=True, format='mixed')
    except Exception:
        continue
    d = d.dropna(subset=['FTHG', 'HST'])
    L = pd.concat([d[['date', 'HomeTeam', 'FTHG', 'FTAG', 'HST', 'AST']].set_axis(['date', 't', 'gf', 'ga', 'sf', 'sa'], axis=1),
                   d[['date', 'AwayTeam', 'FTAG', 'FTHG', 'AST', 'HST']].set_axis(['date', 't', 'gf', 'ga', 'sf', 'sa'], axis=1)]).sort_values('date')
    out = {}
    for t, g in L.groupby('t'):
        g = g.tail(8)
        if len(g) >= 6:
            out[t] = (round(float((g.gf - g.ga).mean() - conv[lg] * (g.sf - g.sa).mean()), 2), len(g),
                      round(float((g.gf - g.ga).mean()), 2), round(float((g.sf - g.sa).mean()), 2))
    suerte[lg] = out
todos = {(lg, t): v for lg, m in suerte.items() for t, v in m.items()}
nombres = {norm(t): (lg, t) for lg, t in todos}


ALIAS = {'manchester city': 'man city', 'manchester united': 'man united', 'nottingham forest': "nott'm forest",
         'wolverhampton wanderers': 'wolves', 'sheffield wednesday': 'sheffield weds', 'queens park rangers': 'qpr',
         'paris saint germain': 'paris sg', 'athletic bilbao': 'ath bilbao', 'atletico madrid': 'ath madrid',
         'borussia monchengladbach': "m'gladbach", 'eintracht frankfurt': 'ein frankfurt', 'bayer leverkusen': 'leverkusen',
         'inter milan': 'inter', 'internazionale': 'inter'}
# palabras que pueden sobrar en un nombre sin cambiar de equipo (solo se usan en copas, donde se mezclan ligas)
GENERICAS = set('fc afc cf sc sk club ac as cd ud sd ca bc fk kf pfc aif if bk ksv sv vfl tsg fsv rb town county '
                'city athletic 1 05 04 1899 1907 1909'.split())


def _encaja(k, n):
    """Cada palabra de k es una palabra (o el inicio de una palabra) de n, en el mismo orden."""
    tn = n.split(); pos = 0
    for w in k.split():
        while pos < len(tn) and not tn[pos].startswith(w):
            pos += 1
        if pos == len(tn):
            return False
        pos += 1
    return True


def buscar(equipo, lg, completo=False):
    """Índice de suerte del equipo. 16-dic-2026: antes 'Stoke City' caía en 'Hull City' por parecido de texto;
    ahora se exige que las palabras coincidan (o alias explícito) y solo al final se usa difflib con corte alto."""
    pool = {norm(t): (l, t) for (l, t) in todos if lg == '*' or l == lg}
    n = norm(equipo); n = ALIAS.get(n, n)
    m = [n] if n in pool else []
    if not m:
        cand = [k for k in pool if k and (_encaja(k, n) or _encaja(n, k))]
        if lg == '*':  # copas: solo si lo que sobra son palabras genéricas (evita Inter Club d'Escaldes -> Inter)
            cand = [k for k in cand if set(n.split()) ^ set(k.split()) <= GENERICAS
                    or all(any(a.startswith(b) or b.startswith(a) for b in k.split()) for a in n.split() if a not in GENERICAS)]
        m = sorted(cand, key=len, reverse=True)[:1] if len(cand) == 1 or cand and len(set(cand)) == 1 else []
        if len(cand) > 1:  # varias (p. ej. 'man city' y 'man united'): solo si una sola encaja palabra por palabra en ambos sentidos
            exact = [k for k in cand if _encaja(k, n) and len(k.split()) == len(n.split())]
            m = exact[:1] if len(exact) == 1 else []
    if not m:  # siglas: Queens Park Rangers -> qpr
        sig = ''.join(w[0] for w in n.split())
        m = [k for k in pool if len(sig) >= 3 and k.replace(' ', '') == sig][:1]
    if not m:
        m = difflib.get_close_matches(n, list(pool), n=1, cutoff=0.88)
    if not m:
        return None
    v = todos[pool[m[0]]]
    return {'suerte': v[0], 'partidos': v[1], 'dif_goles': v[2], 'dif_tiros_puerta': v[3], 'equipo_fd': v and pool[m[0]][1]} if completo else v[0]


# ---------- momios
ahora = datetime.now(timezone.utc)
if RUTINA:  # fin de mañana en México (UTC-6)
    mx = ahora - timedelta(hours=6)
    hasta_dt = datetime(mx.year, mx.month, mx.day, tzinfo=timezone.utc) + timedelta(days=2, hours=6) - timedelta(seconds=1)
else:
    hasta_dt = ahora + timedelta(days=DIAS)
hasta = hasta_dt.strftime('%Y-%m-%dT%H:%M:%SZ')
filas = []
RESTANTES = [None]
for dep, lg in DEPORTES.items():
    if RUTINA:
        try:  # /events no gasta créditos: solo se piden momios de ligas con partidos en la ventana
            evs = json.loads(bajar(f'https://api.the-odds-api.com/v4/sports/{dep}/events?commenceTimeTo={hasta}',
                                   f'{CACHE}/{dep}_eventos_{ahora:%Y%m%d%H}.json'))
            if not [e for e in evs if e['commence_time'] > ahora.strftime('%Y-%m-%dT%H:%M:%SZ')]:
                continue
        except Exception as e:
            print('  error eventos', dep, e, file=sys.stderr); continue
        if RESTANTES[0] is not None and RESTANTES[0] < CREDITOS_MIN:
            print(f'  AVISO: quedan {RESTANTES[0]} créditos de The Odds API; no se piden más momios ({dep} y siguientes)', file=sys.stderr)
            break
        url = (f'https://api.the-odds-api.com/v4/sports/{dep}/odds/?bookmakers={CASAS_RUTINA}&markets=h2h'
               f'&oddsFormat=decimal&commenceTimeTo={hasta}')
        archivo = f'{CACHE}/{dep}_rutina_{ahora:%Y%m%d}.json'
    else:
        url = (f'https://api.the-odds-api.com/v4/sports/{dep}/odds/?regions=eu,uk&markets=h2h&oddsFormat=decimal'
               f'&commenceTimeTo={hasta}')
        archivo = f'{CACHE}/{dep}_{ahora:%Y%m%d}.json'
    try:
        evs = json.loads(bajar(url, archivo))
    except Exception as e:
        print('  error', dep, e, file=sys.stderr); continue
    for ev in evs:
        if datetime.fromisoformat(ev['commence_time'].replace('Z', '+00:00')) <= ahora:
            continue  # ya empezó: momios en vivo o viejos
        precios = {}  # casa -> {nombre: momio}
        for b in ev.get('bookmakers', []):
            for m in b['markets']:
                if m['key'] == 'h2h':
                    precios[b['key']] = {o['name']: o['price'] for o in m['outcomes']}
        pin = precios.get('pinnacle')
        if not pin or len(pin) != 3:
            continue
        inv = {k: 1 / v for k, v in pin.items()}; s = sum(inv.values())
        justa = {k: v / s for k, v in inv.items()}
        local, visita = ev['home_team'], ev['away_team']
        su = {local: buscar(local, lg) if lg else None, visita: buscar(visita, lg) if lg else None}
        forma = {local: buscar(local, lg, True) if lg else None, visita: buscar(visita, lg, True) if lg else None}
        for lado, p in justa.items():
            ofertas = [(v[lado], c) for c, v in precios.items() if c not in EXCHANGES and c != 'pinnacle' and lado in v]
            if not ofertas:
                continue
            mejor, casa = max(ofertas)
            ev_ = mejor * p - 1
            rival = visita if lado == local else local if lado == visita else None
            s_lado = su.get(lado); s_rival = su.get(rival) if rival else None
            filas.append({
                'fecha_mx': (datetime.fromisoformat(ev['commence_time'].replace('Z', '+00:00')) - timedelta(hours=6)).strftime('%Y-%m-%d %H:%M'),
                'competicion': ev['sport_title'], 'nivel': 'Inferiores' if lg in INFERIORES else 'Primera/Copa',
                'partido': f'{local} vs {visita}', 'seleccion': 'Empate' if lado == 'Draw' else lado,
                'prob_justa': round(p, 3), 'momio_justo': round(1 / p, 2), 'pinnacle': pin[lado],
                'mejor_momio': mejor, 'casa': casa, 'casas': len(ofertas), 'ev_pct': round(ev_ * 100, 1),
                'suerte_equipo': s_lado, 'suerte_rival': s_rival,
                'inicio_utc': ev['commence_time'], 'precios': {c: o for o, c in ofertas},
                'local': local, 'visitante': visita, 'forma_equipo': forma.get(lado), 'forma_rival': forma.get(rival) if rival else None,
                'forma_local': forma[local], 'forma_visitante': forma[visita],
            })

df = pd.DataFrame(filas)
if df.empty:
    sys.exit('sin partidos con momio de Pinnacle')


def etiqueta(r):
    if r.ev_pct < EV_MIN * 100 or r.mejor_momio >= MOMIO_MAX:
        return ''
    if r.ev_pct > EV_MAX * 100:
        return 'revisar: diferencia demasiado grande (momio viejo o error de la casa)'
    if r.suerte_equipo is not None and not pd.isna(r.suerte_equipo) and r.suerte_equipo <= SUERTE_MALA:
        return 'INFLADO + mala racha (doble señal)'
    return 'INFLADO'


df['senal'] = df.apply(etiqueta, axis=1)
# momios de todas las casas por selección (para armar parlays en una sola casa: scripts/parlay_valor.py)
casas_json = os.path.join(RAIZ, f'datos/momios_casas_{ahora - timedelta(hours=6):%Y-%m-%d}.json')
with open(casas_json, 'w') as fh:
    json.dump({'generado_utc': ahora.strftime('%Y-%m-%dT%H:%M:%SZ'),
               'selecciones': json.loads(df.drop(columns=['senal']).to_json(orient='records'))}, fh, ensure_ascii=False)
df = df.drop(columns=['precios', 'inicio_utc', 'local', 'visitante', 'forma_equipo', 'forma_rival', 'forma_local', 'forma_visitante'])
df = df.sort_values(['senal', 'ev_pct'], ascending=[False, False])
os.makedirs(os.path.join(RAIZ, 'informes'), exist_ok=True)
sal = os.path.join(RAIZ, f'informes/momios_inflados_{ahora - timedelta(hours=6):%Y-%m-%d}.csv')
df.to_csv(sal, index=False, quoting=csv.QUOTE_MINIMAL)
f = df[df.senal != '']
print(f'{len(df)} selecciones revisadas en {df.partido.nunique()} partidos; {len(f)} con momio inflado -> {sal}')
print(f[['fecha_mx', 'competicion', 'partido', 'seleccion', 'momio_justo', 'mejor_momio', 'casa', 'ev_pct', 'suerte_equipo', 'senal']].to_string(index=False))
