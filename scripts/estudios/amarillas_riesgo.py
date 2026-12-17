"""Amarillas de jugadores a una de la suspensión (17-dic-2026). Ver informes/amarillas_riesgo_suspension.md.

Calendarios de ESPN (quién vio amarilla): scoreboard?dates=<año>&limit=1000 guardados como <liga>_<año>.json en
SB_DIR (por defecto /tmp/tarea/sb). Alineaciones: datos/espn_cache/<liga>/lineups2/<evento>.json.

Reglas de suspensión por acumulación (solo amarillas de liga):
  corte  (Inglaterra, Premier y EFL): 5 amarillas antes del partido 19 del equipo -> 1 partido; 10 antes del 32.
         Pasado el corte el umbral se borra, así que evitar la 5.ª unos partidos más "sale gratis".
  ciclo5 (España, Alemania): suspensión en cada 5.ª amarilla de la temporada (5, 10, 15...).
Cada titular se compara con su propio ritmo en la misma temporada en partidos SIN riesgo de suspensión. El ratio de
un grupo de control (una amarilla menos) mide el sesgo de selección, que se descuenta en el ratio neto.

Uso: python3 scripts/estudios/amarillas_riesgo.py [liga ...]
"""
import json, glob, os, sys
import numpy as np, pandas as pd

SB = os.environ.get('SB_DIR', '/tmp/tarea/sb')
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../datos/espn_cache')
REGLA = {'eng.1': 'corte', 'eng.2': 'corte', 'eng.3': 'corte', 'eng.4': 'corte',
         'esp.1': 'ciclo5', 'esp.2': 'ciclo5', 'ger.1': 'ciclo5', 'ger.2': 'ciclo5'}


def en_riesgo(regla, acum, n):
    if regla == 'corte':
        return ((acum == 4) & (n <= 19)) | ((acum == 9) & (n <= 32))
    return (acum >= 4) & (acum % 5 == 4)


def control(regla, acum, n):  # una amarilla antes del umbral: mismo tipo de jugador, sin amenaza
    if regla == 'corte':
        return ((acum == 3) & (n <= 19)) | ((acum == 8) & (n <= 32))
    return (acum >= 3) & (acum % 5 == 3)


def datos(lg):
    ev = []
    for f in sorted(glob.glob(f'{SB}/{lg}_*.json')):
        for e in json.load(open(f)).get('events', []):
            c = e['competitions'][0]
            if not c['status']['type'].get('completed'):
                continue
            am = [a['id'] for x in c.get('details', []) if x['type']['text'] == 'Yellow Card' for a in x.get('athletesInvolved', [])]
            ev.append(dict(eid=e['id'], fecha=e['date'][:10], amarillas=am,
                           equipos=[t['team']['displayName'] for t in c['competitors']]))
    ev = pd.DataFrame(ev).drop_duplicates('eid')
    ev['fecha'] = pd.to_datetime(ev.fecha); ev['temp'] = ev.fecha.dt.year - (ev.fecha.dt.month < 7)
    filas = []
    for r in ev.itertuples():
        p = f'{CACHE}/{lg}/lineups2/{r.eid}.json'
        if not os.path.exists(p):
            continue
        for j in json.load(open(p)) or []:
            if j.get('starter') or j.get('sub_in'):
                filas.append(dict(eid=r.eid, fecha=r.fecha, temp=r.temp, equipo=j['team_es'], pid=str(j['pid']),
                                  nombre=j['name'], tit=bool(j['starter']), am=int(str(j['pid']) in r.amarillas)))
    A = pd.DataFrame(filas)
    if A.empty:
        return A, 0, len(ev)
    # número de partido de liga del equipo en la temporada
    A = A.sort_values('fecha')
    tm = A.drop_duplicates(['temp', 'equipo', 'eid'])[['temp', 'equipo', 'eid', 'fecha']].sort_values('fecha')
    tm['n_eq'] = tm.groupby(['temp', 'equipo']).cumcount() + 1
    A = A.merge(tm[['temp', 'equipo', 'eid', 'n_eq']], on=['temp', 'equipo', 'eid'])
    # amarillas acumuladas antes del partido (del calendario completo, aunque falte la alineación)
    Y = pd.DataFrame([(r.temp, r.fecha, pid) for r in ev.itertuples() for pid in r.amarillas], columns=['temp', 'fecha', 'pid'])
    yd = {k: np.sort(g.fecha.values) for k, g in Y.groupby(['temp', 'pid'])}
    A['acum'] = [np.searchsorted(yd.get((t, p), np.array([], dtype='datetime64[ns]')), np.datetime64(f), 'left')
                 for t, p, f in zip(A.temp, A.pid, A.fecha)]
    return A, A.eid.nunique(), len(ev)


def medir(A, regla):
    T = A[A.tit].copy()
    T['riesgo'] = en_riesgo(regla, T.acum, T.n_eq); T['control'] = control(regla, T.acum, T.n_eq)
    base = T[~T.riesgo].groupby(['temp', 'pid']).agg(b=('am', 'mean'), nb=('am', 'size')).reset_index()
    T = T.merge(base, on=['temp', 'pid'], how='left'); T = T[T.nb >= 8]
    out = {}
    for k in ('riesgo', 'control'):
        g = T[T[k]]
        out[k] = (len(g), int(g.am.sum()), float(g.b.sum()))
    return out


if __name__ == '__main__':
    ligas = sys.argv[1:] or list(REGLA)
    tot = {'corte': np.zeros(6), 'ciclo5': np.zeros(6)}
    print(f'{"liga":6} {"regla":6} {"partidos":>9} | {"en riesgo: n  obs  esp  ratio":>32} | {"control: n  obs  esp  ratio":>30} | neto')
    for lg in ligas:
        A, n_al, n_ev = datos(lg)
        if A.empty:
            print(lg, 'sin datos'); continue
        m = medir(A, REGLA[lg])
        (nr, orr, er), (nc, oc, ec) = m['riesgo'], m['control']
        tot[REGLA[lg]] += [nr, orr, er, nc, oc, ec]
        print(f'{lg:6} {REGLA[lg]:6} {n_al:4}/{n_ev:4} | {nr:5} {orr:4} {er:6.1f} {orr / er:5.2f} | {nc:5} {oc:4} {ec:6.1f} {oc / ec:5.2f} | {(orr / er) / (oc / ec):.2f}')
    for r, v in tot.items():
        if v[2]:
            z = (v[1] - v[2]) / np.sqrt(v[2])
            print(f'TOTAL {r:6}: en riesgo {int(v[0])} titularidades, ratio {v[1] / v[2]:.2f} (z={z:+.1f}); '
                  f'control {v[4] / v[5]:.2f}; neto {(v[1] / v[2]) / (v[4] / v[5]):.2f}')
