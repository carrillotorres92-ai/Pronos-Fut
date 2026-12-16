"""Parlays con valor (USO PERSONAL, no se publican) y bitácora de tipsters.

Reglas (ver informes/valor_mercado.md y la conversación del 16-dic-2026):
  * Precio justo de cada pata = Pinnacle sin margen. Una pata solo entra si la casa paga
    al menos +3% sobre ese precio (EV = momio * p_justa - 1), con momio entre 1.50 y 3.00
    y EV <= 15% (más que eso suele ser un momio viejo o un error).
  * Todas las patas en LA MISMA casa (un parlay no se puede repartir entre casas).
  * Partidos distintos y sin equipos repetidos -> patas independientes: EV = prod(p_i * o_i) - 1.
  * 2 o 3 patas (con más, el margen de la casa se multiplica y la varianza se dispara).
  * Monto: Kelly fraccional (1/4) con tope de 0.5% del bank.

Uso:
  python3 scripts/parlay_valor.py proponer [--bank 1000] [--casas bet365,williamhill] [--top 5] [--png DIR]
        --png escribe DIR/parlay_valor_<fecha>.png (1080x1920, mismo estilo que los parlays del día) y
        DIR/parlay_valor_<fecha>.json. Es para el usuario: NO va a x_diario ni al sitio.
  python3 scripts/parlay_valor.py evaluar "Sparta Rotterdam@2.75" "Stoke City@2.90" [--bank 1000]
        (para revisar un parlay con los momios de TU casa, p. ej. Caliente, contra el precio justo)
  python3 scripts/parlay_valor.py tipsters
        (resume datos/tipsters.csv, que lleva el usuario a mano: aciertos, ROI plano, valor al envío y CLV)

Necesita datos/momios_casas_<fecha>.json, que genera scripts/valor_hoy.py.
"""
import argparse, difflib, glob, html, itertools, json, math, os, subprocess, sys, unicodedata
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EV_PATA, EV_MAX, MOMIO_MIN, MOMIO_MAX = 0.03, 0.15, 1.50, 3.00
TOPE_STAKE, KELLY_FRAC = 0.005, 0.25
MIN_PATAS_VEREDICTO = 50
MESES = 'ene feb mar abr may jun jul ago sep oct nov dic'.split()
DIAS = 'lunes martes miércoles jueves viernes sábado domingo'.split()


def norm(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    return ' '.join(s.replace('.', ' ').replace('-', ' ').split())


def cargar(fecha=None):
    archivos = sorted(glob.glob(os.path.join(RAIZ, 'datos/momios_casas_*.json')))
    if fecha:
        archivos = [a for a in archivos if fecha in a]
    if not archivos:
        sys.exit('No hay datos/momios_casas_*.json: corre primero python3 scripts/valor_hoy.py')
    d = json.load(open(archivos[-1]))
    df = pd.DataFrame(d['selecciones'])
    df['inicio'] = pd.to_datetime(df.inicio_utc, utc=True)
    df = df[df.inicio > datetime.now(timezone.utc)]  # solo partidos que no han empezado
    df['equipos'] = df.partido.str.split(' vs ')
    print(f'Momios de {os.path.basename(archivos[-1])} (generado {d["generado_utc"]}); '
          f'{df.partido.nunique()} partidos aún por jugar.\n')
    return df, d['generado_utc']


def pct_stake(p, o):
    """Kelly fraccional para una apuesta de probabilidad p y momio o, con tope (fracción del bank)."""
    k = (p * o - 1) / (o - 1) if o > 1 else 0
    return max(0.0, min(KELLY_FRAC * k, TOPE_STAKE))


def armar(df, casas=None, ev_min=EV_PATA, top=5):
    """Devuelve (patas candidatas, {2: [...], 3: [...]}) con las mejores propuestas por número de patas."""
    patas = []  # una fila por (selección, casa) que cumple las reglas
    for r in df.itertuples():
        for casa, o in r.precios.items():
            if casas and casa not in casas:
                continue
            ev = o * r.prob_justa - 1
            if MOMIO_MIN <= o <= MOMIO_MAX and ev_min <= ev <= EV_MAX:
                mala = r.suerte_equipo is not None and not pd.isna(r.suerte_equipo) and r.suerte_equipo <= -0.4
                patas.append(dict(casa=casa, partido=r.partido, equipos=r.equipos, seleccion=r.seleccion,
                                  competicion=r.competicion, fecha=r.fecha_mx, p=r.prob_justa, o=o, ev=ev,
                                  justo=r.momio_justo, doble=bool(mala)))
    propuestas = []
    for casa in {p['casa'] for p in patas}:
        filas = sorted((p for p in patas if p['casa'] == casa), key=lambda x: -x['ev'])[:25]
        for n in (2, 3):
            for combo in itertools.combinations(filas, n):
                eq = [e for c in combo for e in c['equipos']]
                if len(set(eq)) != len(eq):  # mismo partido o mismo equipo -> no independientes
                    continue
                prob = math.prod(c['p'] for c in combo)
                mom = math.prod(c['o'] for c in combo)
                propuestas.append(dict(casa=casa, n=n, patas=sorted(combo, key=lambda c: c['fecha']), prob=prob,
                                       momio=mom, ev=prob * mom - 1, ev_min=min(c['ev'] for c in combo),
                                       ligas=len({c['competicion'] for c in combo}), stake=pct_stake(prob, mom)))
    # Orden: primero la pata más débil (robustez: si un precio justo está mal, no tumba el parlay),
    # luego el EV total. Cada pata aparece como mucho 2 veces en la lista.
    propuestas.sort(key=lambda x: (round(x['ev_min'], 3), x['ev']), reverse=True)
    elegidas = {}
    for n in (2, 3):
        usadas, lista = {}, []
        for x in (q for q in propuestas if q['n'] == n):
            claves = [(c['partido'], c['seleccion']) for c in x['patas']]
            if any(usadas.get(k, 0) >= 2 for k in claves):
                continue
            for k in claves:
                usadas[k] = usadas.get(k, 0) + 1
            lista.append(x)
            if len(lista) >= top:
                break
        elegidas[n] = lista
    return patas, elegidas


def proponer(a):
    df, generado = cargar(a.fecha)
    casas = set(a.casas.split(',')) if a.casas else None
    patas, elegidas = armar(df, casas, a.ev_min, a.top)
    print(f'{len(patas)} patas candidatas ({len({p["partido"] for p in patas})} partidos, '
          f'{len({p["casa"] for p in patas})} casas).')
    if not patas:
        print('Hoy ninguna selección cumple (momio 1.50-3.00 y +3% sobre Pinnacle). No se juega parlay.')
    elif not any(elegidas.values()):
        print('Hay patas con valor, pero ninguna casa reúne 2 independientes. No se juega parlay.')
    for n in (2, 3):
        if not elegidas[n]:
            continue
        print(f'\n=== Parlays de {n} patas ===')
        for i, x in enumerate(elegidas[n], 1):
            print(f'\n#{i}  casa: {x["casa"]}  momio {x["momio"]:.2f}  prob. justa {x["prob"]:.1%}  '
                  f'EV {x["ev"]:+.1%}  ligas distintas: {x["ligas"]}/{n}  monto: {x["stake"]:.2%} del bank '
                  f'(${x["stake"] * a.bank:.2f} de ${a.bank:,.0f})')
            for c in x['patas']:
                print(f'   {c["fecha"]}  {c["competicion"]}: {c["partido"]} -> {c["seleccion"]} @ {c["o"]:.2f} '
                      f'(justo {c["justo"]:.2f}, {c["ev"]:+.1%}){" (mala racha: doble señal)" if c["doble"] else ""}')
    if any(elegidas.values()):
        print('\nRecordatorio: juega como máximo UNO al día y anota el momio de cierre para medir CLV.')
    if a.png:
        imagen(Path(a.png), df, generado, patas, elegidas)


# ---------------------------------------------------------------- imagen (mismo estilo que los parlays del día)
CSS = """
:root{--bg:oklch(17% 0.055 282);--bg2:oklch(22% 0.06 282);--bg3:oklch(28% 0.06 282);--ink:oklch(96% 0.012 95);
--ink2:oklch(80% 0.02 280);--mut:oklch(68% 0.03 280);--acc:oklch(84% 0.16 85);--px:oklch(88% 0.15 92);
--p1:oklch(78% 0.17 145);--rojo:oklch(70% 0.17 25)}
*{box-sizing:border-box;margin:0;padding:0}html{background:var(--bg)}
body{width:1080px;height:1920px;background:var(--bg);color:var(--ink);font-family:'Chakra Petch',sans-serif;
padding:80px 56px 64px;display:flex;flex-direction:column;
background-image:radial-gradient(circle at 1px 1px, oklch(40% 0.06 282 / .45) 1px, transparent 0);background-size:22px 22px}
.cab{display:flex;justify-content:space-between;align-items:center;margin-bottom:22px}
.marca{font-family:'Press Start 2P';font-size:22px;color:var(--px)}
.marca b{background:var(--px);color:var(--bg);padding:3px 6px;margin-left:6px;font-weight:400}
.fecha{font-size:24px;color:var(--ink2)}
.privado{align-self:center;border:3px dashed var(--rojo);color:var(--rojo);font-size:24px;font-weight:700;
letter-spacing:.08em;padding:8px 22px;margin-bottom:22px}
h1{font-family:'Jersey 15';font-weight:400;font-size:92px;line-height:.9;color:var(--acc);
text-shadow:5px 5px 0 oklch(40% 0.12 30);text-align:center;white-space:nowrap}
.sub{font-size:25px;color:var(--ink2);text-align:center;margin:14px 0 26px}
.bloque{margin-bottom:24px}
.tit{display:flex;justify-content:space-between;align-items:baseline;margin:0 4px 10px}
.tit h2{font-family:'Jersey 15';font-weight:400;font-size:46px;color:var(--px)}
.tit span{font-size:23px;color:var(--ink2)}
.lista{background:var(--bg2);border:2px solid var(--bg3)}
.fila{display:grid;grid-template-columns:1fr auto;gap:4px 18px;padding:14px 22px;border-top:2px solid var(--bg3);align-items:center}
.fila:first-child{border-top:0}
.meta{font-size:20px;color:var(--mut)}.par{font-size:26px;font-weight:600}.pick{font-size:25px;color:var(--px)}
.der{text-align:right}.mom{font-family:'Jersey 15';font-size:48px;line-height:1;color:var(--ink)}
.just{font-size:19px;color:var(--p1)}
.res{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-top:10px}
.res div{background:var(--bg2);border:2px solid var(--bg3);padding:10px 14px}
.res p{font-size:18px;color:var(--mut)}.res b{font-family:'Jersey 15';font-weight:400;font-size:40px;color:var(--p1)}
.nada{border:4px solid var(--px);background:var(--bg2);padding:26px 30px;box-shadow:6px 6px 0 oklch(10% 0.04 282);margin-bottom:24px}
.nada h2{font-family:'Jersey 15';font-weight:400;font-size:60px;color:var(--px);line-height:1}
.nada p{font-size:25px;color:var(--ink2);margin-top:10px;line-height:1.4}
.relleno{flex:1}
.reglas{font-size:21px;color:var(--mut);line-height:1.5;margin-bottom:16px}
.pie{border-top:3px solid var(--bg3);padding-top:14px;font-size:22px;color:var(--mut);line-height:1.5}
"""


def _fecha_txt(d):
    return f'{DIAS[d.weekday()]} {d.day} {MESES[d.month - 1]}'


def _filas(patas):
    e = html.escape
    out = []
    for c in patas:
        dia, hora = c['fecha'].split(' ')
        d = datetime.strptime(dia, '%Y-%m-%d')
        out.append(
            f'<div class="fila"><div><div class="meta">{e(c["competicion"])} · {DIAS[d.weekday()][:3]} {d.day} · {hora}</div>'
            f'<div class="par">{e(c["partido"])}</div>'
            f'<div class="pick">{e(c["seleccion"])}{" · doble señal" if c.get("doble") else ""}</div></div>'
            f'<div class="der"><div class="mom">{c["o"]:.2f}</div><div class="just">justo {c["justo"]:.2f} · {c["ev"]:+.1%}</div></div></div>')
    return ''.join(out)


def imagen(out, df, generado, patas, elegidas):
    out.mkdir(parents=True, exist_ok=True)
    hoy = datetime.strptime(generado[:10], '%Y-%m-%d')
    hoy_mx = (pd.Timestamp(generado) - pd.Timedelta(hours=6)).to_pydatetime()
    nombre = f'parlay_valor_{hoy_mx:%Y-%m-%d}'
    bloques = []
    for n in (2, 3):
        if elegidas[n]:
            x = elegidas[n][0]
            bloques.append(
                f'<div class="bloque"><div class="tit"><h2>{n} patas · {html.escape(x["casa"])}</h2>'
                f'<span>todas en la misma casa</span></div><div class="lista">{_filas(x["patas"])}</div>'
                f'<div class="res"><div><p>Momio</p><b>{x["momio"]:.2f}</b></div><div><p>Prob. justa</p><b>{x["prob"]:.1%}</b></div>'
                f'<div><p>Valor (EV)</p><b>{x["ev"]:+.1%}</b></div><div><p>Monto</p><b>{x["stake"]:.2%}</b></div></div></div>')
    if not bloques:
        sueltas = sorted(patas, key=lambda c: -c['ev'])
        vistas, unicas = set(), []
        for c in sueltas:  # la mejor casa de cada selección
            if (c['partido'], c['seleccion']) not in vistas:
                vistas.add((c['partido'], c['seleccion'])); unicas.append(c)
        motivo = ('Ninguna selección paga +3% sobre el precio justo con momio entre 1.50 y 3.00.' if not patas else
                  'Hay selecciones con valor, pero ninguna casa reúne dos de partidos distintos.')
        bloques.append(f'<div class="nada"><h2>Hoy no hay parlay</h2><p>{motivo} No forzarlo también es ganar.</p></div>')
        if unicas:
            bloques.append(f'<div class="bloque"><div class="tit"><h2>Patas sueltas con valor</h2><span>revisa tu casa</span></div>'
                           f'<div class="lista">{_filas(unicas[:5])}</div></div>')
    sub = f'{df.partido.nunique()} partidos revisados · {len({(p["partido"], p["seleccion"]) for p in patas})} patas con valor'
    h = out / f'{nombre}.html'
    h.write_text(f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Chakra+Petch:wght@400;600;700&family=Jersey+15&family=Press+Start+2P&display=swap" rel="stylesheet">
<style>{CSS}</style></head><body>
<div class="cab"><div class="marca">PIXELPICKS<b>MX</b></div><div class="fecha">{_fecha_txt(hoy_mx)}</div></div>
<div class="privado">USO PERSONAL · NO PUBLICAR</div>
<h1>Parlay con valor</h1><div class="sub">{sub}</div>
{''.join(bloques)}
<div class="relleno"></div>
<div class="reglas">Precio justo = Pinnacle sin margen. Cada pata paga ≥ +3% sobre él, momio 1.50–3.00, partidos
independientes. Monto = ¼ de Kelly, tope 0.5% del bank. Juega uno al día como máximo y anota el momio de cierre.
Momios de las {generado[11:16]} UTC: confírmalos antes de jugar.</div>
<div class="pie">Son probabilidades, no garantías. +18.</div>
</body></html>""", encoding='utf-8')
    png = out / f'{nombre}.png'
    chrome = os.environ.get('XDIARIO_CHROME') or next(iter(sorted(glob.glob('/opt/pw-browsers/chromium-*/chrome-linux64/chrome'))), 'chromium')
    perfil = Path(os.environ.get('TEMP', '/tmp')) / 'chrome_parlay_valor'
    cmd = [chrome] + ([] if chrome.endswith('.sh') else ['--no-sandbox']) + [
        '--headless=new', '--disable-gpu', '--hide-scrollbars', f'--user-data-dir={perfil}', '--window-size=1080,1920',
        '--virtual-time-budget=8000', f'--screenshot={png}', h.resolve().as_uri()]
    subprocess.run(cmd, check=True, capture_output=True, timeout=120)
    resumen = {'generado_utc': generado, 'patas_con_valor': len(patas),
               'parlays': {str(n): [{k: v for k, v in x.items()} for x in elegidas[n]] for n in (2, 3)}}
    for n in resumen['parlays'].values():
        for x in n:
            for c in x['patas']:
                c.pop('equipos', None)
    (out / f'{nombre}.json').write_text(json.dumps(resumen, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'\nimagen: {png}')


def evaluar(a):
    df, _ = cargar(a.fecha)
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
    s = pct_stake(prob, mom)
    print(f'\nParlay: momio {mom:.2f}  prob. justa {prob:.1%}  EV {ev:+.1%}  monto {s:.2%} del bank (${s * a.bank:.2f})')
    if any(f != 'OK' for f in filas):
        print('Hay patas que no cumplen: quítalas o cámbialas antes de jugar.')


def tipsters(a):
    t = pd.read_csv(os.path.join(RAIZ, 'datos/tipsters.csv'))
    t = t[t.resultado.isin(['G', 'P', 'N'])]
    if t.empty:
        print('Sin patas con resultado todavía.'); return
    t['ganancia'] = t.apply(lambda r: r.momio - 1 if r.resultado == 'G' else (0 if r.resultado == 'N' else -1), axis=1)
    t['ev_envio'] = t.momio / t.momio_justo - 1      # valor del momio publicado contra Pinnacle sin margen
    t['clv'] = t.momio / t.momio_cierre - 1           # le ganó al cierre?
    fmt = lambda x: 'sin dato' if x.notna().sum() == 0 else f'{x.mean():+.1%} ({x.notna().sum()} con dato)'
    for nombre, g in t.groupby('tipster'):
        n = len(g)
        print(f'\n{nombre}: {n} patas | aciertos {(g.resultado == "G").mean():.0%} | momio medio {g.momio.mean():.2f} | '
              f'ROI plano {g.ganancia.mean():+.1%}')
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
    p1.add_argument('--png', help='carpeta donde escribir la imagen y el JSON (uso personal)')
    p2 = sub.add_parser('evaluar'); p2.add_argument('patas', nargs='+')
    sub.add_parser('tipsters')
    for p in (p1, p2):
        p.add_argument('--bank', type=float, default=1000.0); p.add_argument('--fecha')
    a = ap.parse_args()
    {'proponer': proponer, 'evaluar': evaluar, 'tipsters': tipsters}[a.cmd](a)
