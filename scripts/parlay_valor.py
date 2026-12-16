"""Parlays con valor (uso personal) y bitácora de tipsters.

Reglas (ver informes/valor_mercado.md y la conversación del 16-dic):
  * Precio justo de cada pata = Pinnacle sin margen. Una pata solo entra si la casa paga
    al menos +3% sobre ese precio (EV = momio * p_justa - 1), con momio entre 1.50 y 3.00
    y EV <= 15% (más que eso suele ser un momio viejo o un error).
  * Todas las patas en LA MISMA casa (un parlay no se puede repartir entre casas).
  * Partidos distintos y sin equipos repetidos -> patas independientes: EV = prod(p_i * o_i) - 1.
  * 2 o 3 patas (con más, el margen de la casa se multiplica y la varianza se dispara).
  * Monto: Kelly fraccional (1/4) con tope de 0.5% del bank.

Uso:
  python3 scripts/parlay_valor.py proponer [--bank 1000] [--casas bet365,williamhill] [--top 5]
  python3 scripts/parlay_valor.py evaluar "Sparta Rotterdam@2.75" "Stoke City@2.90" [--bank 1000]
        (para revisar un parlay con los momios de TU casa, p. ej. Caliente, contra el precio justo)
  python3 scripts/parlay_valor.py tipsters
        (resume datos/tipsters.csv: aciertos, ROI plano, valor al envío y CLV; veredicto tras 50 patas)

Necesita datos/momios_casas_<fecha>.json, que genera scripts/valor_hoy.py.
"""
import argparse, difflib, glob, itertools, json, math, os, sys, unicodedata
from datetime import datetime, timezone

import pandas as pd

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EV_PATA, EV_MAX, MOMIO_MIN, MOMIO_MAX = 0.03, 0.15, 1.50, 3.00
TOPE_STAKE, KELLY_FRAC = 0.005, 0.25
MIN_PATAS_VEREDICTO = 50


def norm(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    return ' '.join(s.replace('.', ' ').replace('-', ' ').split())


def cargar(fecha=None):
    archivos = sorted(glob.glob(os.path.join(RAIZ, 'datos/momios_casas_*.json')))
    if fecha:
        archivos = [a for a in archivos if fecha in a]
    if not archivos:
        sys.exit('No hay datos/momios_casas_*.json: corre primero python3 scripts/valor_hoy.py 3')
    d = json.load(open(archivos[-1]))
    df = pd.DataFrame(d['selecciones'])
    df['inicio'] = pd.to_datetime(df.inicio_utc, utc=True)
    df = df[df.inicio > datetime.now(timezone.utc)]  # solo partidos que no han empezado
    df['equipos'] = df.partido.str.split(' vs ')
    print(f'Momios de {os.path.basename(archivos[-1])} (generado {d["generado_utc"]}); '
          f'{df.partido.nunique()} partidos aún por jugar.\n')
    return df


def stake(p, o, bank):
    """Kelly fraccional para una apuesta de probabilidad p y momio o, con tope."""
    k = (p * o - 1) / (o - 1) if o > 1 else 0
    return max(0.0, min(KELLY_FRAC * k, TOPE_STAKE)) * bank


def proponer(a):
    df = cargar(a.fecha)
    casas = set(a.casas.split(',')) if a.casas else None
    patas = []  # una fila por (selección, casa) que cumple las reglas
    for r in df.itertuples():
        for casa, o in r.precios.items():
            if casas and casa not in casas:
                continue
            ev = o * r.prob_justa - 1
            if MOMIO_MIN <= o <= MOMIO_MAX and a.ev_min <= ev <= EV_MAX:
                patas.append(dict(casa=casa, partido=r.partido, equipos=r.equipos, seleccion=r.seleccion,
                                  competicion=r.competicion, fecha=r.fecha_mx, p=r.prob_justa, o=o, ev=ev,
                                  justo=r.momio_justo, suerte=r.suerte_equipo))
    if not patas:
        print('Hoy ninguna selección cumple (momio 1.50-3.00 y +3% sobre Pinnacle). No se juega parlay.')
        return
    P = pd.DataFrame(patas)
    print(f'{len(P)} patas candidatas ({P.partido.nunique()} partidos, {P.casa.nunique()} casas).')

    propuestas = []
    for casa, g in P.groupby('casa'):
        filas = g.sort_values('ev', ascending=False).head(25).to_dict('records')
        for n in (2, 3):
            for combo in itertools.combinations(filas, n):
                eq = [e for c in combo for e in c['equipos']]
                if len(set(eq)) != len(eq):  # mismo partido o mismo equipo -> no independientes
                    continue
                prob = math.prod(c['p'] for c in combo)
                mom = math.prod(c['o'] for c in combo)
                propuestas.append(dict(casa=casa, n=n, patas=combo, prob=prob, momio=mom, ev=prob * mom - 1,
                                       ev_min=min(c['ev'] for c in combo),
                                       ligas=len({c['competicion'] for c in combo})))
    if not propuestas:
        print('Hay patas con valor, pero ninguna casa reúne 2 independientes. No se juega parlay.')
        return
    # Orden: primero la pata más débil (robustez: si un precio justo está mal, no tumba el parlay),
    # luego el EV total. Se limita a que cada pata aparezca como mucho 2 veces en la lista.
    propuestas.sort(key=lambda x: (round(x['ev_min'], 3), x['ev']), reverse=True)
    for n in (2, 3):
        usadas, mostradas = {}, 0
        print(f'\n=== Parlays de {n} patas ===')
        for x in (q for q in propuestas if q['n'] == n):
            claves = [(c['partido'], c['seleccion']) for c in x['patas']]
            if any(usadas.get(k, 0) >= 2 for k in claves):
                continue
            for k in claves:
                usadas[k] = usadas.get(k, 0) + 1
            mostradas += 1
            monto = stake(x['prob'], x['momio'], a.bank)
            print(f'\n#{mostradas}  casa: {x["casa"]}  momio {x["momio"]:.2f}  prob. justa {x["prob"]:.1%}  '
                  f'EV {x["ev"]:+.1%}  ligas distintas: {x["ligas"]}/{n}  monto sugerido: ${monto:.2f}')
            for c in x['patas']:
                extra = ' (mala racha: doble señal)' if c['suerte'] is not None and not pd.isna(c['suerte']) and c['suerte'] <= -0.4 else ''
                print(f'   {c["fecha"]}  {c["competicion"]}: {c["partido"]} -> {c["seleccion"]} @ {c["o"]:.2f} '
                      f'(justo {c["justo"]:.2f}, {c["ev"]:+.1%}){extra}')
            if mostradas >= a.top:
                break
        if not mostradas:
            print('  ninguno')
    print('\nRecordatorio: juega como máximo UNO al día y anota el momio de cierre para medir CLV.')


def evaluar(a):
    df = cargar(a.fecha)
    nombres = {norm(s): s for s in df.seleccion.unique()}
    filas, prob, mom = [], 1.0, 1.0
    for t in a.patas:
        if '@' not in t:
            sys.exit(f'Formato "Equipo@momio" (o "Empate:Equipo A@3.2"): {t}')
        sel, o = t.rsplit('@', 1); o = float(o)
        if sel.lower().startswith('empate:'):
            eq = norm(sel.split(':', 1)[1])
            cand = df[(df.seleccion == 'Empate') & df.partido.map(norm).str.contains(eq, regex=False)]
        else:
            m = difflib.get_close_matches(norm(sel), list(nombres), n=1, cutoff=0.6)
            cand = df[df.seleccion == nombres[m[0]]] if m else df.iloc[0:0]
        if cand.empty:
            print(f'  {sel}: sin precio de Pinnacle en los datos de hoy -> no se puede medir el valor; NO jugar a ciegas.')
            return
        r = cand.iloc[0]; ev = o * r.prob_justa - 1
        nota = 'OK' if MOMIO_MIN <= o <= MOMIO_MAX and ev >= EV_PATA else \
               ('sin valor' if ev < EV_PATA else 'momio fuera de 1.50-3.00')
        print(f'  {r.partido} -> {r.seleccion} @ {o:.2f}  justo {r.momio_justo:.2f}  EV {ev:+.1%}  [{nota}]')
        filas.append(nota); prob *= r.prob_justa; mom *= o
    ev = prob * mom - 1
    print(f'\nParlay: momio {mom:.2f}  prob. justa {prob:.1%}  EV {ev:+.1%}  monto sugerido ${stake(prob, mom, a.bank):.2f}')
    if any(f != 'OK' for f in filas):
        print('Hay patas que no cumplen: quítalas o cámbialas antes de jugar.')


def tipsters(a):
    ruta = os.path.join(RAIZ, 'datos/tipsters.csv')
    t = pd.read_csv(ruta)
    t = t[t.resultado.isin(['G', 'P', 'N'])]
    if t.empty:
        print('Sin patas con resultado todavía.'); return
    t['ganancia'] = t.apply(lambda r: r.momio - 1 if r.resultado == 'G' else (0 if r.resultado == 'N' else -1), axis=1)
    t['ev_envio'] = t.momio / t.momio_justo - 1      # valor del momio publicado contra Pinnacle sin margen
    t['clv'] = t.momio / t.momio_cierre - 1           # le ganó al cierre?
    for nombre, g in t.groupby('tipster'):
        n = len(g)
        print(f'\n{nombre}: {n} patas | aciertos {(g.resultado == "G").mean():.0%} | momio medio {g.momio.mean():.2f} | '
              f'ROI plano {g.ganancia.mean():+.1%}')
        fmt = lambda x: 'sin dato' if pd.isna(x.mean()) else f'{x.mean():+.1%} ({x.notna().sum()} con dato)'
        print(f'   valor al envío vs Pinnacle: {fmt(g.ev_envio)} | CLV: {fmt(g.clv)} | '
              f'verificadas por nosotros: {(g.verificado == "si").sum()}/{n}')
        if n < MIN_PATAS_VEREDICTO:
            print(f'   veredicto: faltan {MIN_PATAS_VEREDICTO - n} patas; todavía es ruido, no seguirlo con dinero.')
        elif g.clv.notna().sum() >= 30 and g.clv.mean() > 0.01:
            print('   veredicto: le gana al cierre de forma sostenida -> vale la pena comparar sus picks con el modelo.')
        else:
            print('   veredicto: sin ventaja medible contra el mercado -> no seguirlo.')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    p1 = sub.add_parser('proponer'); p1.add_argument('--casas'); p1.add_argument('--top', type=int, default=5)
    p1.add_argument('--ev-min', type=float, default=EV_PATA, help='valor mínimo por pata (0.03 = 3%%); bajarlo solo para pruebas')
    p2 = sub.add_parser('evaluar'); p2.add_argument('patas', nargs='+')
    sub.add_parser('tipsters')
    for p in (p1, p2):
        p.add_argument('--bank', type=float, default=1000.0); p.add_argument('--fecha')
    a = ap.parse_args()
    {'proponer': proponer, 'evaluar': evaluar, 'tipsters': tipsters}[a.cmd](a)
