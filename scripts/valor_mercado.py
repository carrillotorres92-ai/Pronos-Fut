"""¿Dónde infla el mercado los momios? Cuatro pruebas tipo finanzas sobre 12 temporadas x 22 ligas (football-data.co.uk).

1. Consenso vs casa (arbitraje de precio): precio justo = promedio de casas sin margen; se apuesta donde una casa
   paga más que el justo + umbral.
2. Fundamentales vs precio (value investing, estilo Benham/Brentford): el mercado se fija en resultados (goles);
   los fundamentales son los tiros a puerta. Si un equipo tiene "mala suerte" (goles < lo que dicen sus tiros),
   ¿el mercado le infla el momio?
3. Sesgo favorito-longshot: rendimiento por rango de momio y por división.
4. Sobrerreacción de la semana: momios que se alargan de apertura a cierre (Pinnacle).
Entrenamiento: temporadas 2015-16 a 2022-23. Prueba: 2023-24 a 2026-27 (fuera de muestra).
"""
import glob, os, sys, numpy as np, pandas as pd
from pathlib import Path
RAW = Path(sys.argv[1] if len(sys.argv) > 1 else '/tmp/tarea/fd_raw')
PRIMERA = {'E0', 'SC0', 'D1', 'I1', 'SP1', 'F1', 'N1', 'B1', 'P1', 'T1', 'G1'}
NOMBRE = {'E0': 'Premier', 'E1': 'Championship', 'E2': 'League One', 'E3': 'League Two', 'EC': 'National League',
          'SC0': 'Escocia 1', 'SC1': 'Escocia 2', 'SC2': 'Escocia 3', 'SC3': 'Escocia 4', 'D1': 'Bundesliga', 'D2': '2. Bundesliga',
          'I1': 'Serie A', 'I2': 'Serie B', 'SP1': 'LaLiga', 'SP2': 'LaLiga 2', 'F1': 'Ligue 1', 'F2': 'Ligue 2',
          'N1': 'Eredivisie', 'B1': 'Bélgica', 'P1': 'Portugal', 'T1': 'Turquía', 'G1': 'Grecia'}

def col(d, *names):
    for n in names:
        if n in d: return pd.to_numeric(d[n], errors='coerce')
    return pd.Series(np.nan, index=d.index)

fr = []
for f in sorted(RAW.glob('*.csv')):
    lg, s = f.stem.split('_')
    try: d = pd.read_csv(f, encoding='latin-1', on_bad_lines='skip', low_memory=False)
    except Exception: continue
    if 'HomeTeam' not in d: continue
    x = pd.DataFrame({'liga': lg, 'temp': s, 'date': pd.to_datetime(d.Date, dayfirst=True, errors='coerce', format='mixed'),
                      'home': d.HomeTeam, 'away': d.AwayTeam, 'hg': col(d, 'FTHG'), 'ag': col(d, 'FTAG'),
                      'hst': col(d, 'HST'), 'ast': col(d, 'AST')})
    for k in 'HDA':
        x['ps' + k] = col(d, 'PS' + k, 'PSC' + k)          # Pinnacle previo (viernes/martes)
        x['psc' + k] = col(d, 'PSC' + k)                   # Pinnacle cierre
        x['b365' + k] = col(d, 'B365' + k)
        x['avg' + k] = col(d, 'Avg' + k, 'BbAv' + k)
        x['max' + k] = col(d, 'Max' + k, 'BbMx' + k)
    fr.append(x)
D = pd.concat(fr).dropna(subset=['date', 'hg', 'ag']).sort_values('date').reset_index(drop=True)
D['nivel'] = np.where(D.liga.isin(PRIMERA), 'Primera', 'Inferiores')
D['res'] = np.select([D.hg > D.ag, D.hg == D.ag], ['H', 'D'], 'A')
D['test'] = D.temp >= '2324'
print(f"{len(D)} partidos, {D.liga.nunique()} ligas, {D.temp.min()}..{D.temp.max()}; prueba: {D.test.sum()} partidos")

def justo(dd, p):
    o = dd[[p + 'H', p + 'D', p + 'A']].to_numpy(float); q = 1 / o
    return q / q.sum(1, keepdims=True)

def roi(gan):
    gan = np.asarray(gan, float); n = len(gan)
    return (n, gan.mean() if n else np.nan, gan.std(ddof=1) / np.sqrt(n) if n > 1 else np.nan)

def apuestas(dd, mask, odds):
    """mask y odds: arrays (n,3) por H/D/A. Devuelve ganancias por unidad."""
    out = []
    for j, k in enumerate('HDA'):
        m = mask[:, j] & ~np.isnan(odds[:, j])
        out.append(np.where(dd.res.values[m] == k, odds[m, j] - 1, -1.0))
    return np.concatenate(out)

L = []
def informe(titulo, filas):
    L.append(f'\n## {titulo}\n'); L.append('| ' + ' | '.join(filas[0]) + ' |'); L.append('|' + '---|' * len(filas[0]))
    for r in filas[1:]: L.append('| ' + ' | '.join(str(v) for v in r) + ' |')
fmt = lambda t: [t[0], f"{t[1]*100:+.1f}%" if t[0] else '-', f"±{t[2]*100:.1f}" if t[0] > 1 else '-']

# ---------- 1. Consenso vs casa
filas = [['Prueba', 'Muestra', 'Apuestas', 'ROI', 'Error (1 sd)']]
for alpha in (0.02, 0.05, 0.08):
    for casa in ('max', 'b365'):
        for div in ('Primera', 'Inferiores'):
            dd = D[D.test & (D.nivel == div)].dropna(subset=['avgH', 'avgD', 'avgA', casa + 'H', casa + 'D', casa + 'A'])
            p = justo(dd, 'avg'); o = dd[[casa + 'H', casa + 'D', casa + 'A']].to_numpy(float)
            r = roi(apuestas(dd, o * p > 1 + alpha, o))
            filas.append([f'{casa.upper()} paga > justo +{int(alpha*100)}%', div, *fmt(r)])
informe('1. Consenso del mercado vs una casa (fuera de muestra 2023-27)', filas)

# ---------- 2. Fundamentales (tiros a puerta) vs resultados
long = pd.concat([D[['date', 'liga', 'temp', 'home', 'hg', 'ag', 'hst', 'ast']].set_axis(['date', 'liga', 'temp', 'team', 'gf', 'ga', 'sf', 'sa'], axis=1).assign(idx=D.index, lado='h'),
                  D[['date', 'liga', 'temp', 'away', 'ag', 'hg', 'ast', 'hst']].set_axis(['date', 'liga', 'temp', 'team', 'gf', 'ga', 'sf', 'sa'], axis=1).assign(idx=D.index, lado='a')]).sort_values(['date', 'idx'])
long['gd'] = long.gf - long.ga; long['sd'] = long.sf - long.sa
N = 8
g = long.groupby(['liga', 'team'])
for c in ('gd', 'sd'):
    long[c + '_r'] = g[c].transform(lambda s: s.shift(1).rolling(N, min_periods=6).mean())
# conversión de tiros a goles por liga (entrenamiento)
tr = long[long.temp < '2324'].dropna(subset=['gd', 'sd'])
conv = tr.groupby('liga').apply(lambda t: np.polyfit(t.sd, t.gd, 1)[0], include_groups=False)
import json; json.dump({k: round(float(v), 4) for k, v in conv.items()}, open('datos/valor_conv.json', 'w'), indent=1)
long['suerte'] = long.gd_r - long.liga.map(conv) * long.sd_r          # >0: resultados mejores que sus tiros
w = long.pivot_table(index='idx', columns='lado', values=['suerte', 'sd_r'])
D['suerte_dif'] = w[('suerte', 'h')] - w[('suerte', 'a')]
D['sd_dif'] = w[('sd_r', 'h')] - w[('sd_r', 'a')]
# ¿el mercado sobreponderá la suerte? logit(resultado) ~ logit(p_mercado) + suerte_dif (entrenamiento)
from numpy.linalg import lstsq
def ajuste(dd):
    import statsmodels.api as sm
    p = justo(dd, 'ps'); lh = np.log(p[:, 0] / p[:, 2])
    m = (dd.res != 'D').values
    X = sm.add_constant(np.c_[lh, dd.suerte_dif.values])[m]
    r = sm.Logit((dd.res.values[m] == 'H').astype(float), X).fit(disp=0)
    return r.params, r.bse
base = D.dropna(subset=['psH', 'psD', 'psA', 'suerte_dif'])
base = base[(base[['psH', 'psD', 'psA']] > 1).all(1) & np.isfinite(base.suerte_dif)]
filas = [['Muestra', 'Partidos (sin empates)', 'Coef. momio', 'Coef. suerte', 'z suerte']]
for nm, dd in (('Entrenamiento 2015-23', base[~base.test]), ('Prueba 2023-27', base[base.test]),
               ('Prueba: Primera', base[base.test & (base.nivel == 'Primera')]), ('Prueba: Inferiores', base[base.test & (base.nivel == 'Inferiores')])):
    b, se = ajuste(dd)
    filas.append([nm, int((dd.res != 'D').sum()), f'{b[1]:.3f}', f'{b[2]:+.3f}', f'{b[2]/se[2]:+.1f}'])
informe('2a. ¿El mercado premia la suerte? (coef. negativo = el mercado infla el momio del equipo con mala suerte)', filas)
# estrategia: apostar al equipo con peor suerte cuando la diferencia es grande
filas = [['Regla (apuesta al "desafortunado")', 'Muestra', 'Apuestas', 'ROI Pinnacle', 'Error', 'ROI B365', 'Error', 'ROI mejor precio', 'Error']]
for u in (0.5, 0.8, 1.2):
    for div in ('Primera', 'Inferiores', 'Todas'):
        dd = base[base.test & ((base.nivel == div) | (div == 'Todas'))]
        m = np.zeros((len(dd), 3), bool); m[:, 0] = dd.suerte_dif.values < -u; m[:, 2] = dd.suerte_dif.values > u
        rr = []
        for casa in ('ps', 'b365', 'max'):
            rr += fmt(roi(apuestas(dd, m, dd[[casa + 'H', casa + 'D', casa + 'A']].to_numpy(float))))[1:]
        filas.append([f'suerte rival - suerte propia > {u} goles/partido', div, int(m.sum()), *rr])
informe('2b. Estrategia "comprar al desafortunado" (fuera de muestra)', filas)

# ---------- 3. Favorito-longshot
dd = D[D.test].dropna(subset=['pscH', 'pscD', 'pscA'])
filas = [['Momio Pinnacle cierre', 'Muestra', 'Apuestas', 'ROI', 'Error']]
for lo, hi in ((1, 1.5), (1.5, 2), (2, 3), (3, 5), (5, 10), (10, 100)):
    for div in ('Primera', 'Inferiores'):
        x = dd[dd.nivel == div]; o = x[['pscH', 'pscD', 'pscA']].to_numpy(float)
        filas.append([f'{lo}–{hi}', div, *fmt(roi(apuestas(x, (o >= lo) & (o < hi), o)))])
informe('3. Rendimiento por rango de momio (Pinnacle cierre, 2023-27)', filas)

# ---------- 4. Sobrerreacción apertura -> cierre
dd = D[D.test].dropna(subset=['psH', 'psA', 'pscH', 'pscA', 'pscD'])
filas = [['Movimiento del momio (apertura->cierre)', 'Muestra', 'Apuestas', 'ROI al cierre', 'Error']]
for div in ('Primera', 'Inferiores'):
    x = dd[dd.nivel == div]
    for nm, cond in (('se alargó >10%', lambda a, c: c > a * 1.10), ('se alargó 3-10%', lambda a, c: (c > a * 1.03) & (c <= a * 1.10)),
                     ('estable ±3%', lambda a, c: (c >= a * 0.97) & (c <= a * 1.03)), ('se acortó >10%', lambda a, c: c < a * 0.90)):
        a = x[['psH', 'psD', 'psA']].to_numpy(float); c = x[['pscH', 'pscD', 'pscA']].to_numpy(float)
        m = cond(a, c); m[:, 1] = False
        filas.append([nm, div, *fmt(roi(apuestas(x, m, c)))])
informe('4. ¿El mercado sobrerreacciona en la semana? (local y visitante, Pinnacle)', filas)

# eficiencia por liga: log loss del mercado al cierre
dd = D[D.test].dropna(subset=['pscH', 'pscD', 'pscA'])
p = justo(dd, 'psc'); yi = dd.res.map({'H': 0, 'D': 1, 'A': 2}).values
dd = dd.assign(ll=-np.log(p[np.arange(len(dd)), yi]), marg=(1 / dd[['b365H', 'b365D', 'b365A']]).sum(1) - 1)
t = dd.groupby('liga').agg(n=('ll', 'size'), ll=('ll', 'mean'), margen_b365=('marg', 'mean')).sort_values('ll')
filas = [['Liga', 'Partidos', 'Log loss mercado (menor = más eficiente)', 'Margen Bet365']]
for lg, r in t.iterrows(): filas.append([NOMBRE.get(lg, lg), int(r.n), f'{r.ll:.3f}', f'{r.margen_b365*100:.1f}%'])
informe('5. Qué tan bien predice el mercado cada liga (2023-27)', filas)

out = Path('/home/user/pronos-fut/informes/valor_mercado_tablas.md')
out.write_text('# Pruebas de valor en el mercado\n' + '\n'.join(L), encoding='utf-8'); print('\n'.join(L))
D.to_pickle('/tmp/tarea/fd_all.pkl')
