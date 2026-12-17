"""Top 3 por partido: primera canasta (NBA), tarjeta amarilla y primer gol (fútbol). Uso único 16-dic-2026.

Primera canasta NBA: P(equipo anota primero) con la tasa del equipo en la temporada encogida a 50% (10 partidos
de peso) x reparto entre titulares probables por puntos por minuto (últimos 15). Titulares: los del último partido,
sin los "Out" del parte de ESPN (se rellena con el de más minutos). Backtest 229 partidos: top 3 acierta 39% (azar 27%).

Tarjeta: tasa por aparición de amarillas y de faltas (mezcla 50/50, encogidas a la liga con 10 partidos) x
P(juega) = apariciones en los últimos 5 del equipo, calibrada con el backtest (2160 equipo-partido, nov-dic) y
ajustada por las amarillas esperadas del partido. 17-dic-2026: jugador a una amarilla de la suspensión -> x0.69
(Inglaterra: 4 antes del partido 19 o 9 antes del 32) o x0.77 (España/Alemania: 4, 9, 14... amarillas), medido en
8 ligas y 5 temporadas (informes/amarillas_riesgo_suspension.md); solo en partidos de esa misma liga. Primer gol: lambda_i = -ln(1 - p_anota) de cada jugador;
P(primer gol) = lambda_i / lambda_partido x (1 - e^-lambda_partido), verificada con 200 000 simulaciones.
"""
import json, re, math, glob, os, sys, urllib.request
import numpy as np, pandas as pd
from pathlib import Path

FUT = Path('/home/user/pronos-fut'); DEP = Path('/home/user/pronos-deportes'); WEB = Path('/home/user/pronos')
DIAS = sys.argv[1:] or ['2026-12-16', '2026-12-17']
rng = np.random.default_rng(16)
filas = []
justa = lambda p: round(1 / p, 2) if p > 0 else None

# ---------------- NBA ----------------
d = pd.read_csv(DEP / '_datos/JUG_NBA.csv'); d['pid'] = d.pid.astype(float).astype(int).astype(str); d['gid'] = d.gid.astype(str)
cur = d[(d.season == 2027) & (d.stype == 'reg')].sort_values('date')
fc = json.load(open(DEP / '_datos/nba_primera_canasta.json'))
fb_team, g_team = {}, {}
for gid, v in fc.items():
    if not v: continue
    box = cur[cur.gid == gid]
    for t in box.team.unique(): g_team[t] = g_team.get(t, 0) + 1
    t = box.loc[box.pid == v['pid'], 'team']
    if len(t): fb_team[t.iloc[0]] = fb_team.get(t.iloc[0], 0) + 1
try:
    iny = json.loads(urllib.request.urlopen(urllib.request.Request(
        'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries', headers={'User-Agent': 'Mozilla/5.0'}), timeout=30).read())
except Exception:
    iny = {'injuries': []}
estado = {}
for t in iny['injuries']:
    for i in t['injuries']:
        m = re.search(r'/id/(\d+)/', json.dumps(i['athlete'].get('links', [])))
        if m: estado[m.group(1)] = i['status']
props = json.load(open(WEB / 'public/datos-demo/usa/props.json'))['jugadores']
juegos = sorted({(j['id'], j['fecha'], j['hora'], j['partido']) for j in props if j['liga'] == 'NBA' and j['fecha'] in DIAS})
nombre = cur.groupby('pid').name.last().to_dict()

def titulares(abbr):
    h = cur[cur.team == abbr]
    last = h[h.date == h.date.max()]
    st = [p for p in last[last.starter].pid if estado.get(p) != 'Out']
    if len(st) < 5:
        rec = h[h.date >= sorted(h.date.unique())[-5]].groupby('pid')['min'].mean().sort_values(ascending=False)
        st += [p for p in rec.index if p not in st and estado.get(p) != 'Out'][:5 - len(st)]
    return st

for gid, fecha, hora, partido in juegos:
    a, b = gid.split('-')[2].upper(), gid.split('-')[3].upper()   # visita @ local
    cand = []
    for t in (a, b):
        if t not in set(cur.team): continue
        pt = (fb_team.get(t, 0) + 5) / (g_team.get(t, 0) + 10)
        st = titulares(t)
        w = []
        for p in st:
            pp = cur[cur.pid == p].tail(15); m = pp['min'].sum()
            w.append(pp.pts.sum() / m if m > 60 else 0.45)
        w = np.array(w)
        for p, wi in zip(st, w): cand.append([p, t, pt * wi / w.sum()])
    if not cand: continue
    c = pd.DataFrame(cand, columns=['pid', 'team', 'p']); c['p'] /= c.p.sum()
    sim = rng.choice(len(c), size=200000, p=c.p.values); c['p_sim'] = np.bincount(sim, minlength=len(c)) / 200000
    for r, (_, x) in enumerate(c.sort_values('p', ascending=False).head(3).iterrows(), 1):
        nota = 'duda (Day-To-Day)' if estado.get(x.pid) == 'Day-To-Day' else 'titular probable (abrió el último partido)'
        filas.append(dict(fecha=fecha, hora=hora, deporte='Básquetbol', liga='NBA', partido=partido, mercado='Primera canasta',
                          rank=r, jugador=nombre.get(x.pid, x.pid), equipo=x.team, probabilidad=round(x.p, 3),
                          prob_simulada=round(x.p_sim, 3), cuota_justa=justa(x.p), nota=nota))

# ---------------- Fútbol ----------------
P = [p for p in json.load(open(FUT / 'datos/dashboard/partidos.json')) if p['fecha'] in DIAS]
J = json.load(open(FUT / 'datos/dashboard/jugadores_1.json')) + json.load(open(FUT / 'datos/dashboard/jugadores_2.json'))
J = [j for j in J if j['fecha'] in DIAS]
aj = json.load(open(FUT / 'datos/ajustes.json'))
bajas = {}
for e in aj:
    k = (e['liga'], re.sub(r'[^a-z]', '', e['local'].lower())[:5])
    bajas[k] = bajas.get(k, []) + [b['jugador'].lower() for b in e['bajas'] if not b['jugador'].startswith('Rotación')]

# historial de tarjetas (caché de ESPN usada por Tendencias)
C = FUT / 'datos/espn_cache'; rows = []
for slug in os.listdir(C):
    if not (C / slug / 'jug_tend').is_dir(): continue
    fechas = {}
    for f in glob.glob(str(C / slug / 'tend_ids*.json')):
        for x in json.load(open(f)): fechas[str(x['eid'])] = x['fecha']
    for f in (C / slug / 'jug_tend').glob('*.json'):
        if f.stem not in fechas: continue
        try: L = json.load(open(f))
        except Exception: continue
        for p in L or []: rows.append(dict(slug=slug, eid=f.stem, fecha=fechas[f.stem], **p))
H = pd.DataFrame(rows); H['yc1'] = (H.yc >= 1).astype(int)
liga_rate = H.groupby('slug').yc1.mean(); conv_liga = (H.groupby('slug').yc1.sum() / H.groupby('slug').fc.sum().clip(lower=1))
ama_liga = H.groupby(['slug', 'eid', 'equipo']).yc.sum().groupby('slug').mean()

def tasa(past, slug, k=10):
    a = past.groupby('pid').agg(ap=('eid', 'count'), yc=('yc1', 'sum'), fc=('fc', 'sum'))
    pl = liga_rate[slug]
    r1 = (a.yc + k * pl) / (a.ap + k); r2 = (a.fc + k * 1.0) / (a.ap + k) * conv_liga[slug]
    return 0.5 * r1 + 0.5 * r2

# calibración con backtest (nov-dic, walk-forward)
tm = H.groupby(['slug', 'equipo', 'eid']).fecha.first().reset_index().sort_values('fecha')
tm['n'] = tm.groupby(['slug', 'equipo']).cumcount(); H = H.merge(tm[['slug', 'equipo', 'eid', 'n']], on=['slug', 'equipo', 'eid'])
idx = H.set_index(['slug', 'equipo']).sort_index(); bt = []
for _, r in tm[(tm.fecha >= '2026-11-01') & (tm.n >= 6)].iterrows():
    h = idx.loc[(r.slug, r.equipo)]; past = h[h.n < r.n]; l5 = past[past.n >= r.n - 5]
    act = h[h.n == r.n].set_index('pid').yc1
    ap5 = l5.groupby('pid').eid.count() / 5; t = tasa(past, r.slug).reindex(ap5.index)
    for pid, p in (ap5 * t).items(): bt.append((p, act.get(pid, 0)))
bt = pd.DataFrame(bt, columns=['p', 'y']); bt['q'] = pd.qcut(bt.p, 10, duplicates='drop')
g = bt.groupby('q', observed=True).agg(p=('p', 'mean'), y=('y', 'mean'))
cal_x, cal_y = g.p.values, np.maximum.accumulate(g.y.values)
calibra = lambda p: float(np.interp(p, cal_x, cal_y))
top3_bt = None

# 17-dic-2026: suspensión por acumulación (informes/amarillas_riesgo_suspension.md). Factor sobre la probabilidad
# calibrada, medido contra una tasa previa encogida como la del modelo (riesgo / resto): 8 ligas, 2022-2026.
SUSPENSION = {'eng.1': ('corte', 0.69), 'eng.2': ('corte', 0.69), 'eng.3': ('corte', 0.69), 'eng.4': ('corte', 0.69),
              'esp.1': ('ciclo5', 0.77), 'esp.2': ('ciclo5', 0.77), 'ger.1': ('ciclo5', 0.77), 'ger.2': ('ciclo5', 0.77)}
LIGA_SLUG = {'E0': 'eng.1', 'E1': 'eng.2', 'E2': 'eng.3', 'E3': 'eng.4', 'SP1': 'esp.1', 'SP2': 'esp.2', 'D1': 'ger.1', 'D2': 'ger.2'}


def riesgo_suspension(slug, acum, n_sig):
    """Factor por estar a una amarilla de la suspensión (1.0 si no aplica). n_sig = número del próximo partido de liga."""
    regla, f = SUSPENSION.get(slug, (None, 1.0))
    if regla == 'corte' and ((acum == 4 and n_sig <= 19) or (acum == 9 and n_sig <= 32)):
        return f
    if regla == 'ciclo5' and acum >= 4 and acum % 5 == 4:
        return f
    return 1.0


ALIAS = {'Atlético de Madrid': 'Atlético Madrid', 'AEK': 'AEK Athens', 'St Truiden': 'Sint-Truidense',
         'Deportivo La Coruña': 'Deportivo', 'Bournemouth': 'AFC Bournemouth', 'Sporting de Braga': 'Braga', 'Ajax': 'Ajax Amsterdam', 'Gent': 'KAA Gent',
         'Nordsjaelland': 'FC Nordsjælland', 'Midtjylland': 'FC Midtjylland', 'Twente': 'FC Twente'}
import unicodedata
norm = lambda x: re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', x).encode('ascii', 'ignore').decode().lower())
EQUIPOS = list(H.groupby(['slug', 'equipo']).size().index)

def equipo_espn(nombre_fix, pids=None):
    """Liga y nombre de ESPN del equipo, solo por nombre (los id de jugador de las proyecciones no son de ESPN)."""
    base = norm(ALIAS.get(nombre_fix, nombre_fix))
    exact = [k for k in EQUIPOS if norm(k[1]) == base]
    if exact: return exact[0]
    parc = [k for k in EQUIPOS if len(base) > 4 and (base in norm(k[1]) or norm(k[1]) in base)]
    return parc[0] if len(parc) == 1 else None

for p in P:
    js = [j for j in J if j['id'] == p['id']]
    loc, vis = p['local'], p['visitante']
    baja = bajas.get((p['id'].split('-')[0], re.sub(r'[^a-z]', '', loc.lower())[:5]), [])
    # -------- tarjetas
    cand = []; con_datos = set()
    for lado, nom, ama in (('Local', loc, p['ama_local']), ('Visita', vis, p['ama_visita'])):
        pids = [j['jid'].split('|')[1] for j in js if j['lado'] == lado]
        k = equipo_espn(nom, pids)
        if not k: continue
        slug, eq = k; con_datos.add(nom)
        h = idx.loc[(slug, eq)]; nmax = h.n.max(); l5 = h[h.n > nmax - 5]
        ap5 = l5.groupby('pid').eid.count() / 5; t = tasa(h, slug).reindex(ap5.index)
        fac = math.sqrt(max(ama, 0.5) / ama_liga[slug])
        nombres = h.groupby('pid').jugador.last()
        misma_liga = LIGA_SLUG.get(p['id'].split('-')[0]) == slug  # amarillas de copa no cuentan para la liga
        acum = h.groupby('pid').yc1.sum()
        for pid, pr in (ap5 * t).items():
            nm = nombres[pid]
            if any(b and b in nm.lower() for b in baja): continue
            fs = riesgo_suspension(slug, int(acum.get(pid, 0)), int(nmax) + 2) if misma_liga else 1.0
            if fs < 1:
                print(f'  suspensión: {p["fecha"]} {nm} ({nom}) {int(acum.get(pid, 0))} amarillas, próximo partido nº {int(nmax) + 2}: '
                      f'{min(calibra(pr) * fac, 0.6):.0%} -> {min(calibra(pr) * fac * fs, 0.6):.0%}', file=sys.stderr)
            cand.append((nm, nom, min(calibra(pr) * fac * fs, 0.6), ap5[pid], int(acum.get(pid, 0)), fs))
    for r, x in enumerate(sorted(cand, key=lambda x: -x[2])[:3], 1):
        filas.append(dict(fecha=p['fecha'], hora=p['hora'], deporte='Fútbol', liga=p['liga'], partido=f'{loc} vs {vis}',
                          mercado='Recibe tarjeta amarilla', rank=r, jugador=x[0], equipo=x[1], probabilidad=round(x[2], 3),
                          prob_simulada=None, cuota_justa=justa(x[2]),
                          nota=f'jugó {int(round(x[3]*5))} de los últimos 5 de liga'
                          + (f'; a una amarilla de la suspensión ({x[4]} amarillas, x{x[5]:.2f})' if x[5] < 1 else '')
                          + ('' if len(con_datos) == 2 else f"; sin historial de {vis if x[1] == loc else loc}")))
    # -------- primer gol
    lt = p['goles_local'] + p['goles_visita']
    js = [j for j in js if j.get('p_anota')]
    if js:
        lam = np.array([-math.log(1 - min(j['p_anota'], 0.95)) for j in js])
        pf = lam / lt * (1 - math.exp(-lt))
        # simulación: goles del partido y autor del primero
        N = 200000; ng = rng.poisson(lt, N); hay = ng > 0
        resto = lt - lam.sum(); pr = np.append(lam, max(resto, 1e-9)) / lt
        quien = rng.choice(len(pr), size=hay.sum(), p=pr)
        ps = np.bincount(quien, minlength=len(pr))[:-1] / N
        orden = np.argsort(-pf)[:3]
        for r, i in enumerate(orden, 1):
            j = js[i]
            filas.append(dict(fecha=p['fecha'], hora=p['hora'], deporte='Fútbol', liga=p['liga'], partido=f'{loc} vs {vis}',
                              mercado='Primer gol', rank=r, jugador=j['jugador'], equipo=j['equipo'], probabilidad=round(pf[i], 3),
                              prob_simulada=round(ps[i], 3), cuota_justa=justa(pf[i]),
                              nota=f"titular {round(j['p_titular']*100)}%; anota en el partido {round(j['p_anota']*100)}%" + ('; duda' if j['duda'] else '')))

out = pd.DataFrame(filas).sort_values(['fecha', 'hora', 'deporte', 'partido', 'mercado', 'rank'])
f = FUT / f'informes/jugadores_primeros_{DIAS[0]}.csv'
out.to_csv(f, index=False, encoding='utf-8-sig')
print(f, len(out), 'filas'); print(out.groupby(['fecha', 'mercado']).partido.nunique())
