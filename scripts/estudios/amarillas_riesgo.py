"""Amarillas de jugadores a una de la suspensión en la Premier (17-dic-2026). Ver informes/amarillas_riesgo_suspension.md."""
import json, glob, os
import pandas as pd, numpy as np
# Calendarios de ESPN (quién vio amarilla): scoreboard?dates=<año>&limit=1000 guardados como sb_<año>.json
D=os.environ.get('SB_DIR','/tmp/tarea/sb_eng1')
L=os.path.join(os.path.dirname(os.path.abspath(__file__)),'../../datos/espn_cache/eng.1/lineups2')
ev=[]
for f in sorted(glob.glob(f'{D}/sb_*.json')):
    for e in json.load(open(f))['events']:
        c=e['competitions'][0]
        if not c['status']['type'].get('completed'): continue
        teams={t['team']['id']:t['team']['displayName'] for t in c['competitors']}
        am=[]
        for x in c.get('details',[]):
            if x['type']['text']=='Yellow Card':
                for a in x.get('athletesInvolved',[]): am.append(a['id'])
        ev.append(dict(eid=e['id'],fecha=e['date'][:10],equipos=list(teams.values()),amarillas=am))
ev=pd.DataFrame(ev).drop_duplicates('eid')
ev['fecha']=pd.to_datetime(ev.fecha); ev['temp']=ev.fecha.dt.year-(ev.fecha.dt.month<8)
filas=[]
for r in ev.itertuples():
    p=f'{L}/{r.eid}.json'
    if not os.path.exists(p): continue
    for j in json.load(open(p)):
        if j['starter'] or j['sub_in']:
            filas.append(dict(eid=r.eid,fecha=r.fecha,temp=r.temp,equipo=j['team_es'],pid=j['pid'],nombre=j['name'],tit=j['starter'],am=int(j['pid'] in r.amarillas)))
A=pd.DataFrame(filas)
print('partidos con alineación:',A.eid.nunique(),'de',len(ev),'| temporadas',sorted(A.temp.unique()))
# número de partido de liga del equipo en la temporada (todos los partidos jugados, con o sin alineación)
A=A.sort_values('fecha')
nro={}
for (t,eq),g in A.groupby(['temp','equipo']):
    for i,e in enumerate(g.drop_duplicates('eid').sort_values('fecha').eid,1): nro[(eq,e)]=i
A['n_eq']=[nro[(a,b)] for a,b in zip(A.equipo,A.eid)]
# amarillas acumuladas ANTES del partido (por temporada), contadas desde el calendario (incluye partidos sin alineación)
yel=[(r.temp,r.fecha,pid) for r in ev.itertuples() for pid in r.amarillas]
Y=pd.DataFrame(yel,columns=['temp','fecha','pid'])
A['acum']=[((Y.temp==t)&(Y.pid==p)&(Y.fecha<f)).sum() for t,p,f in zip(A.temp,A.pid,A.fecha)]
A['riesgo']=((A.acum==4)&(A.n_eq<=19))|((A.acum==9)&(A.n_eq<=32))
A['riesgo_tweet']=(A.acum==4)&(A.n_eq.between(16,19))
A.to_pickle('/tmp/tarea/amarillas.pkl')
T=A[A.tit]
# base: ritmo del mismo jugador en la misma temporada en partidos SIN riesgo de suspensión
base=T[~T.riesgo].groupby(['temp','pid']).agg(b=('am','mean'),nb=('am','size')).reset_index()
T=T.merge(base,on=['temp','pid'],how='left')
def comp(mask,nombre):
    g=T[mask & (T.nb>=8)]
    obs,esp=g.am.sum(),g.b.sum()
    se=np.sqrt(esp)
    print(f'{nombre:58} n={len(g):5} amarillas {obs:4} esperadas {esp:6.1f} ratio {obs/esp:4.2f}  ({g.am.mean():.1%} vs {g.b.mean():.1%})  z={(obs-esp)/se:+.1f}')
print('\nTitulares, comparados con su propio ritmo en partidos sin riesgo de la misma temporada:')
comp(T.riesgo,'En riesgo (4 amarillas hasta el partido 19, o 9 hasta el 32)')
comp((T.acum==4)&(T.n_eq<=19),'Con 4 amarillas, partido 19 o antes')
comp(T.riesgo_tweet,'Con 4 amarillas, partidos 16-19 (caso del tweet)')
comp((T.acum==4)&(T.n_eq>=20),'Con 4 amarillas, después del partido 19 (sin riesgo)')
comp((T.acum==3)&(T.n_eq<=19),'Con 3 amarillas, partido 19 o antes (control)')
