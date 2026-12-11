#!/usr/bin/env python3
"""Informe diario en Markdown con los pronósticos de los partidos de un día.

Para cada partido del día (fecha local) reúne lo que ya calcula y registra la skill:
  - recomendación del partido y listado completo de selecciones (mercados.json);
  - justificación estadística: 1X2 final, del modelo y del mercado, goles esperados, Elo,
    tiros a puerta, córners y amarillas esperados, escenarios, totales y fiabilidad de la liga;
  - factores subjetivos o de contexto ya registrados: noticias revisadas (ajustes.json o la nota
    del partido), notas del analista del Cuaderno, opiniones de medios y analistas
    (registro_analistas_medios.csv), siguiente partido fuera de la liga, importancia del partido,
    clásico y equipos con pocos datos.
No inventa información: lo que no está registrado no aparece.

    python scripts/informe_md.py [--fecha AAAA-MM-DD] [--out CARPETA]
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import pandas as pd

from fd_common import DATA_DIR

OUT_DEF = Path(r"C:\Users\cesar\Documents\Pronosticos Futbol\informes")
ORDEN = ["LaLiga", "Premier League", "Serie A", "Bundesliga", "Ligue 1", "Eredivisie", "Primeira Liga",
         "Champions League", "Europa League", "Conference League", "Copa del Rey", "Carabao Cup",
         "Superliga de Turquía", "Bundesliga de Austria", "Primera División de Bélgica", "2. Bundesliga", "Eliteserien", "Segunda División", "Eerste Divisie",
         "Liga MX", "MLS", "Brasileirão", "Liga Profesional Argentina", "Saudi Pro League"]
GRUPOS = ["Resultado", "Doble oportunidad", "Empate no válido", "Hándicap", "Goles", "Goles por equipo", "Ambos marcan",
          "Marcador exacto", "1er tiempo", "2º tiempo", "Descanso/final", "Tiros a puerta", "Córners", "Amarillas", "Jugadores"]
MOTIVOS = {"forma_reciente": "forma reciente", "bajas_lesiones": "bajas", "alineacion_rotaciones": "rotaciones",
           "localia": "localía", "historial_h2h": "historial directo", "motivacion_tabla": "motivación por la tabla",
           "calendario_fatiga": "calendario y fatiga", "tactica_estilo": "táctica", "estadisticas_avanzadas": "estadísticas avanzadas",
           "entrenador": "entrenador", "calidad_plantilla": "calidad de plantilla", "contexto_externo": "contexto externo",
           "arbitro": "árbitro", "mercado_cuotas": "cuotas", "modelo_estadistico": "modelo estadístico", "intangibles": "intangibles"}


def pct(x) -> str:
    return "—" if x is None or x == "" or pd.isna(x) else f"{float(x):.0%}"


def num(x, d=1) -> str:
    return "—" if x is None or x == "" or pd.isna(x) else f"{float(x):.{d}f}"


def elegido(r, p) -> str:
    """Selección de un analista en palabras."""
    m, sel = r.mercado, r.seleccion if isinstance(r.seleccion, str) else ""
    if m == "marcador":
        return f"marcador {r.marcador}"
    if m == "resultado":
        return {"1": f"gana {p['local']}", "X": "empate", "2": f"gana {p['visitante']}"}.get(sel, sel)
    if m == "doble":
        return {"1X": f"{p['local']} o empate", "X2": f"{p['visitante']} o empate", "12": "no hay empate"}.get(sel, sel)
    if m == "btts":
        return "ambos marcan: " + ("sí" if sel.endswith("si") else "no")
    if m == "goles" and ":" in sel:
        lado, linea = sel.split(":")
        return f"{'más' if 'mas' in lado else 'menos'} de {linea} goles"
    return f"{m}: {sel}"


def nivel(v) -> str:
    v = float(v)
    return "mucho" if v >= 0.25 else "bastante" if v >= 0.1 else "poco" if v >= 0.02 else "casi nada"


def cargar(nombre, defecto):
    p = DATA_DIR / "dashboard" / nombre
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else defecto


def analistas(fecha: str) -> pd.DataFrame:
    p = DATA_DIR / "registro_analistas_medios.csv"
    if not p.exists():
        return pd.DataFrame()
    A = pd.read_csv(p)
    A = A[A.fecha.astype(str).str[:10] == fecha]
    return A[~A.get("derivado", pd.Series(False, index=A.index)).fillna(False).astype(bool)] if "derivado" in A else A


def bloque_partido(p, M, A, ajustes, fiab) -> list[str]:
    L = []
    code, fd_h, fd_a = (p.get("clave") or "||").split("|")
    titulo = f"### {p['local']} – {p['visitante']}"
    L += [titulo, "", f"{p['liga']} · {p.get('jornada', '')} · {p['fecha']} {p.get('hora') or ''} (hora local)", ""]
    sels = [m for m in M if m["id"] == p["id"]]
    rec = next((m for m in sels if m.get("recomendada") in (True, "true")), None)

    # --- probabilidades principales
    fuente = {"mercado": "90% cuotas (Shin) + 10% modelo" + (" (50/50 en Saudi)" if p["liga"] == "Saudi Pro League" else ""),
              "modelo+noticias": "modelo ajustado por noticias", "modelo": "modelo (sin cuotas)"}.get(p.get("fuente"), p.get("fuente"))
    L += ["| | Local | Empate | Visita |", "|---|---:|---:|---:|",
          f"| **Final** ({fuente}) | **{pct(p['p_local_aj'])}** | **{pct(p['p_empate_aj'])}** | **{pct(p['p_visita_aj'])}** |",
          f"| Modelo | {pct(p['p_local'])} | {pct(p['p_empate'])} | {pct(p['p_visita'])} |"]
    if p.get("p_mercado_local") is not None:
        L.append(f"| Mercado (sin margen) | {pct(p['p_mercado_local'])} | {pct(p['p_mercado_empate'])} | {pct(p['p_mercado_visita'])} |")
        L.append(f"| Cuota | {num(p['cuota_local'], 2)} | {num(p['cuota_empate'], 2)} | {num(p['cuota_visita'], 2)} |")
    L.append("")

    # --- recomendación
    if rec:
        dif = (float(rec["prob"]) - float(rec["base"])) * 100 if rec.get("base") is not None else None
        L += [f"**Recomendación del partido:** {rec['mercado']} — {pct(rec['prob'])}"
              + (f" (típico en la liga {pct(rec['base'])}, {dif:+.0f} puntos)" if dif is not None else "")
              + f" · cuota justa {num(rec['cuota_justa'], 2)}" + (f" · cuota mercado {num(rec['cuota'], 2)}" if rec.get("cuota") else ""),
              "", "_Criterio: entre las selecciones de 55% a 85%, la que más se aparta de lo típico en su liga._", ""]

    # --- justificación estadística
    L += ["**Justificación estadística**", ""]
    xg_h, xg_a = p.get("goles_local"), p.get("goles_visita")
    L.append(f"- Goles esperados: {p['local']} {num(xg_h, 2)} · {p['visitante']} {num(xg_a, 2)} (total {num(p.get('goles_total'), 2)}), "
             "con Dixon-Coles (goles) y tiros a puerta.")
    if p.get("elo_local") is not None:
        de = float(p["elo_local"]) - float(p["elo_visita"])
        L.append(f"- Elo: {num(p['elo_local'], 0)} vs {num(p['elo_visita'], 0)} (diferencia de {abs(de):.0f} a favor de "
                 f"{p['local'] if de >= 0 else p['visitante']}, sin contar la localía).")
    L.append(f"- Tiros a puerta esperados {num(p.get('tap_local'))} – {num(p.get('tap_visita'))}; córners {num(p.get('cor_local'))} – "
             f"{num(p.get('cor_visita'))}; amarillas {num(p.get('ama_local'))} – {num(p.get('ama_visita'))}.")
    L.append(f"- Más de 2.5 goles {pct(p.get('over_2_5'))} · ambos marcan {pct(p.get('ambos_marcan'))} · al descanso "
             f"{pct(p.get('ht_local'))}/{pct(p.get('ht_empate'))}/{pct(p.get('ht_visita'))}.")
    esc = [(p.get(f"esc{k}_resultado"), p.get(f"esc{k}_marcador"), p.get(f"esc{k}_prob_marcador")) for k in (3, 2, 1)]
    L.append("- Marcador más probable por resultado: " + "; ".join(f"{r} {m} ({pct(q)})" for r, m, q in esc if r) + ".")
    if p.get("p_mercado_local") is not None:
        gap = max((((float(p[a]) - float(p[b])) * 100, lab) for a, b, lab in
                   (("p_local", "p_mercado_local", "local"), ("p_empate", "p_mercado_empate", "empate"),
                    ("p_visita", "p_mercado_visita", "visita"))), key=lambda t: abs(t[0]))
        L.append(f"- Modelo frente al mercado: la mayor diferencia es en {gap[1]} ({gap[0]:+.0f} puntos). "
                 "En los backtests las cuotas fueron más precisas, por eso pesan 80%.")
    f = next((x for x in fiab if x["liga"] == p["liga"]), None)
    if f:
        mejora = 1 - float(f["rps_modelo"]) / float(f["rps_base"])
        L.append(f"- Fiabilidad del modelo en {p['liga']}: {mejora:.0%} mejor que la línea base"
                 + (f", {float(f['rps_modelo']) / float(f['rps_mercado']) - 1:+.1%} frente al mercado" if f.get("rps_mercado") else "")
                 + f" ({f['partidos']} partidos de backtest).")
    L.append("")

    # --- factores subjetivos y de contexto
    sub = []
    nota = p.get("nota") or next((a["nota"] for a in ajustes if a.get("liga") == code and a.get("local") == fd_h
                                  and a.get("visitante") == fd_a and a.get("nota")), "")
    if nota:
        sub.append(f"Noticias revisadas: {nota}" + (" (las cuotas ya las reflejan; no se ajustó la probabilidad)" if p.get("fuente") == "mercado" else ""))
    if p.get("hum_texto"):
        sub.append(f"Nota del analista (Cuaderno): {p['hum_texto']}")
    for lado, eq in (("local", p["local"]), ("visita", p["visitante"])):
        if p.get(f"sig_{lado}"):
            sub.append(f"{eq} juega después {p[f'sig_{lado}']} (en {p[f'sig_{lado}_dias']} días): posible rotación. "
                       "En 2023–2026 las cuotas ya descontaban este efecto.")
        if p.get(f"imp_{lado}") not in (None, ""):
            sub.append(f"{eq} se juega {nivel(p[f'imp_{lado}'])} en la tabla ({float(p[f'imp_{lado}']):.2f}; informativo).")
    if p.get("clasico") in (True, "true"):
        sub.append("Clásico o derbi: más amarillas esperadas.")
    if p.get("ascendido"):
        sub.append(f"Pocos partidos en los datos para {p['ascendido']}: más incertidumbre.")
    if p.get("cuotas_hora"):
        sub.append(f"Probabilidad recalculada con cuotas de último momento ({p['cuotas_hora']}).")
    if not A.empty and "local_m" in A:
        a = A[(A.local_m == fd_h) & (A.visitante_m == fd_a)]
        vistos = set()
        for r in a.itertuples():
            if (r.fuente, r.mercado, r.seleccion if isinstance(r.seleccion, str) else r.marcador) in vistos:
                continue
            vistos.add((r.fuente, r.mercado, r.seleccion if isinstance(r.seleccion, str) else r.marcador))
            motivos = sorted(((getattr(r, f"w_{k}", 0) or 0, v) for k, v in MOTIVOS.items()), reverse=True)
            top = ", ".join(v for w, v in motivos[:2] if w and w > 0)
            txt = f"{r.fuente}" + (f" ({r.analista})" if isinstance(r.analista, str) and r.analista else "")
            txt += f": {elegido(r, p)}" + (f" ({pct(r.p_analista)})" if pd.notna(r.p_analista) else "")
            if top:
                txt += f"; motivos principales: {top}"
            if isinstance(r.conclusion, str) and r.conclusion:
                txt += f". {r.conclusion}"
            sub.append(txt)
    L += ["**Factores subjetivos y de contexto**", ""]
    L += [f"- {s}" for s in sub] if sub else ["- Sin noticias, notas ni opiniones registradas para este partido."]
    L.append("")

    # --- listado completo
    L += ["<details><summary>Listado completo de selecciones</summary>", "",
          "| Grupo | Selección | Prob. | Típico | Cuota justa | Cuota mercado |", "|---|---|---:|---:|---:|---:|"]
    for g in GRUPOS:
        for m in (x for x in sels if x["grupo"] == g):
            marca = " ⭐" if m is rec else ""
            L.append(f"| {g} | {m['mercado']}{marca} | {pct(m['prob'])} | {pct(m.get('base'))} | {num(m.get('cuota_justa'), 2)} | "
                     f"{num(m.get('cuota'), 2) if m.get('cuota') else '—'} |")
    L += ["", "</details>", ""]
    return L


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fecha", default=date.today().isoformat())
    ap.add_argument("--out", default=str(OUT_DEF))
    a = ap.parse_args()
    P = [p for p in cargar("partidos.json", []) if str(p["fecha"])[:10] == a.fecha]
    M = cargar("mercados.json", [])
    fiab = cargar("fiabilidad.json", [])
    aj = DATA_DIR / "ajustes.json"
    ajustes = json.loads(aj.read_text(encoding="utf-8-sig")) if aj.exists() else []
    A = analistas(a.fecha)
    rank = lambda l: ORDEN.index(l) if l in ORDEN else 99
    P.sort(key=lambda p: (rank(p["liga"]), p.get("hora") or "", p["id"]))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    L = [f"# Pronósticos del {a.fecha}", "",
         "> Probabilidades, no certezas: un favorito de 60% no gana 4 de cada 10 veces. Las probabilidades del modelo no le "
         "ganan al mercado en los backtests; esto es una referencia, no una invitación a apostar. Si apuestas, hazlo solo con "
         "montos que puedas perder.", ""]
    if not P:
        L.append("No hay partidos pronosticados para este día.")
    else:
        L += [f"{len(P)} partidos en {len({p['liga'] for p in P})} competiciones.", "",
              "## Recomendación por partido", "",
              "| Hora | Competición | Partido | Selección | Prob. | Típico | Cuota justa | Cuota mercado |",
              "|---|---|---|---|---:|---:|---:|---:|"]
        for p in sorted(P, key=lambda p: (p.get("hora") or "", rank(p["liga"]))):
            r = next((m for m in M if m["id"] == p["id"] and m.get("recomendada") in (True, "true")), None)
            L.append(f"| {p.get('hora') or ''} | {p['liga']} | {p['local']} – {p['visitante']} | "
                     + (f"{r['mercado']} | {pct(r['prob'])} | {pct(r.get('base'))} | {num(r.get('cuota_justa'), 2)} | "
                        f"{num(r.get('cuota'), 2) if r.get('cuota') else '—'} |" if r else "sin selección entre 55% y 85% | | | | |"))
        L += ["", "## Detalle por partido", ""]
        liga = None
        for p in P:
            if p["liga"] != liga:
                liga = p["liga"]
                L += [f"## {liga}", ""]
            L += bloque_partido(p, M, A, ajustes, fiab)
    dest = out / f"pronosticos_{a.fecha}.md"
    dest.write_text("\n".join(L), encoding="utf-8")
    print(f"{len(P)} partidos -> {dest}")


if __name__ == "__main__":
    main()
