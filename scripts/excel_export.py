#!/usr/bin/env python3
"""Reconstrucción del dashboard de pronósticos en un libro de Excel.

Lee los JSON de futbol_data/dashboard (los mismos que alimentan el dashboard) y escribe un
.xlsx con una pestaña por menú: Resumen, Partidos, Recomendaciones, Mercados (constructor
"Mi lista"), Mi lista, Marcadores, Jugadores, Semana anterior, Evaluación y Fiabilidad.
Los totales, favoritos, cuotas justas, aciertos y la probabilidad combinada de "Mi lista"
son fórmulas: se recalculan al cambiar los datos o la selección.

    python scripts/excel_export.py                       # -> futbol_data/dashboard/Pronosticos.xlsx
    python scripts/excel_export.py --out C:/ruta/Pronosticos.xlsx
"""
import argparse
import json
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from fd_common import DATA_DIR

FONT = "Arial"
AZUL_OSC = "1F3864"
F_TIT = Font(name=FONT, size=14, bold=True, color=AZUL_OSC)
F_SUB = Font(name=FONT, size=9, italic=True, color="595959")
F_HDR = Font(name=FONT, size=10, bold=True, color="FFFFFF")
F_TXT = Font(name=FONT, size=10)
F_IN = Font(name=FONT, size=10, color="0000FF")
F_VERDE = Font(name=FONT, size=10, color="008000")
FILL_HDR = PatternFill("solid", fgColor=AZUL_OSC)
FILL_IN = PatternFill("solid", fgColor="FFFF00")
FILL_BAND = PatternFill("solid", fgColor="F2F2F2")
BORDE = Border(bottom=Side(style="thin", color="BFBFBF"))
PCT, DEC1, DEC2, ENT = "0.0%", "0.0", "0.00", "0"
N_MI_LISTA = 40          # filas de la pestaña "Mi lista"
AVISO = ("Probabilidades estimadas por un modelo estadístico; no son recomendaciones de apuesta. "
         "Juega con responsabilidad.")


def load(name):
    p = DATA_DIR / "dashboard" / f"{name}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def encabezado(ws, titulo, sub, fila=1):
    ws.cell(fila, 1, titulo).font = F_TIT
    ws.cell(fila + 1, 1, sub).font = F_SUB


def tabla(ws, fila, cols, rows, ancho=None):
    """cols: [(encabezado, clave | callable(fila_excel, dict) -> valor/fórmula, formato)].
    Escribe encabezados en `fila` y los datos debajo; devuelve (primera, última) fila de datos."""
    for j, (h, _, _) in enumerate(cols, 1):
        c = ws.cell(fila, j, h)
        c.font, c.fill = F_HDR, FILL_HDR
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[fila].height = 30
    for i, r in enumerate(rows):
        f = fila + 1 + i
        for j, (_, k, fmt) in enumerate(cols, 1):
            v = k(f, r) if callable(k) else r.get(k)
            if isinstance(v, bool):
                v = "Sí" if v else "No"
            c = ws.cell(f, j, v)
            c.font = F_TXT
            if fmt:
                c.number_format = fmt
            if i % 2:
                c.fill = FILL_BAND
    ultima = fila + max(len(rows), 1)
    ws.auto_filter.ref = f"A{fila}:{get_column_letter(len(cols))}{ultima}"
    ws.freeze_panes = ws.cell(fila + 1, 1)
    for j, (h, _, _) in enumerate(cols, 1):
        w = (ancho or {}).get(h) or max(9, min(28, len(h) + 2))
        ws.column_dimensions[get_column_letter(j)].width = w
    return fila + 1, ultima


def col(cols, h):
    return get_column_letter([c[0] for c in cols].index(h) + 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", help="ruta del .xlsx (def. futbol_data/dashboard/Pronosticos.xlsx)")
    a = ap.parse_args()
    out = Path(a.out) if a.out else DATA_DIR / "dashboard" / "Pronosticos.xlsx"

    P = load("partidos")
    M = load("mercados")
    MK = load("marcadores")
    JG = load("jugadores")
    SM = load("semana")
    EV = load("evaluados")
    FI = load("fiabilidad")
    act = datetime.fromtimestamp((DATA_DIR / "dashboard" / "partidos.json").stat().st_mtime)
    sub = f"Datos del {act:%d-%m-%Y %H:%M} (hora local). {AVISO}"
    ligas = sorted({p["liga"] for p in P})

    wb = Workbook()
    wr = wb.active
    wr.title = "Resumen"

    # ---------------- Partidos ----------------
    wp = wb.create_sheet("Partidos")
    encabezado(wp, "Pronósticos por partido", sub)
    cp = [
        ("ID", "id", None), ("Liga", "liga", None), ("Jornada", "jornada", None),
        ("Fecha", "fecha", None), ("Hora", "hora", None),
        ("Local", "local", None), ("Visitante", "visitante", None), ("Fuente", "fuente", None),
        ("P Local", "p_local_aj", PCT), ("P Empate", "p_empate_aj", PCT), ("P Visita", "p_visita_aj", PCT),
    ]
    L = lambda h: col(cp, h)
    cp += [
        ("Favorito", lambda f, r: f'=INDEX({{"Local","Empate","Visita"}},MATCH(MAX(I{f}:K{f}),I{f}:K{f},0))', None),
        ("P favorito", lambda f, r: f"=MAX(I{f}:K{f})", PCT),
        ("Cuota justa favorito", lambda f, r: f"=IFERROR(1/M{f},\"\")", DEC2),
        ("Cuota Local", "cuota_local", DEC2), ("Cuota Empate", "cuota_empate", DEC2), ("Cuota Visita", "cuota_visita", DEC2),
        ("Goles Local", "goles_local", DEC2), ("Goles Visita", "goles_visita", DEC2),
    ]
    cp += [
        ("Goles total", lambda f, r: f"={L('Goles Local')}{f}+{L('Goles Visita')}{f}", DEC2),
        ("Más de 1.5", "over_1_5", PCT), ("Más de 2.5", "over_2_5", PCT), ("Más de 3.5", "over_3_5", PCT),
        ("Ambos marcan", "ambos_marcan", PCT),
        ("1T Local", "ht_local", PCT), ("1T Empate", "ht_empate", PCT), ("1T Visita", "ht_visita", PCT),
    ]
    for nom, k in (("Tiros puerta", "tap"), ("Córners", "cor"), ("Amarillas", "ama"), ("Faltas", "fal")):
        cp += [(f"{nom} Local", f"{k}_local", DEC1), (f"{nom} Visita", f"{k}_visita", DEC1)]
        cp += [(f"{nom} total", (lambda n: lambda f, r: f"={L(n + ' Local')}{f}+{L(n + ' Visita')}{f}")(nom), DEC1)]
    cp += [
        ("Línea amarillas", "ama_linea", DEC1), ("P más amarillas", "ama_mas", PCT),
        ("Línea faltas", "fal_linea", DEC1), ("P más faltas", "fal_mas", PCT),
        ("Marcador más probable", "esc1_marcador", None), ("P marcador", "esc1_prob_marcador", PCT),
        ("Árbitro", "arbitro", None), ("Clásico", "clasico", None),
        ("Elo Local", "elo_local", ENT), ("Elo Visita", "elo_visita", ENT),
        ("Ajuste por noticias", "ajustado", None), ("Nota", "nota", None),
    ]
    p0, p1 = tabla(wp, 4, cp, P, {"Local": 20, "Visitante": 20, "Liga": 16, "Nota": 40, "Árbitro": 18})
    rng = f"I{p0}:K{p1}"
    wp.conditional_formatting.add(rng, ColorScaleRule(start_type="num", start_value=0, start_color="FFFFFF",
                                                      end_type="num", end_value=0.8, end_color="63BE7B"))
    wp.cell(2, 1).comment = Comment("P Local/Empate/Visita = probabilidad publicada (80 % mercado cuando hay cuotas, "
                                    "más ajustes por noticias). Fuente 'modelo' = sin cuotas.", "Claude")

    # ---------------- Recomendaciones ----------------
    wc = wb.create_sheet("Recomendaciones")
    encabezado(wc, "Recomendación por partido (el pronóstico más sólido de cada encuentro)", sub)
    rec = sorted([m for m in M if m.get("recomendada")], key=lambda m: (m["fecha"], m.get("hora") or "", m["partido"]))
    cc = [("Fecha", "fecha", None), ("Hora", "hora", None), ("Liga", "liga", None), ("Partido", "partido", None),
          ("Grupo", "grupo", None), ("Pronóstico", "mercado", None), ("Probabilidad", "prob", PCT),
          ("Cuota justa", lambda f, r: f"=IFERROR(1/G{f},\"\")", DEC2), ("Cuota mercado", "cuota", DEC2),
          ("Frecuencia base liga", "base", PCT)]
    tabla(wc, 4, cc, rec, {"Partido": 38, "Pronóstico": 34, "Liga": 16})

    # ---------------- Mercados (constructor) ----------------
    wm = wb.create_sheet("Mercados")
    encabezado(wm, "Todos los pronósticos — escribe «Sí» en la columna amarilla para armar tu lista", sub)
    Ms = sorted(M, key=lambda m: (m["fecha"], m.get("hora") or "", m["partido"], m["grupo"]))
    cm = [("Fecha", "fecha", None), ("Hora", "hora", None), ("Liga", "liga", None), ("Partido", "partido", None),
          ("Grupo", "grupo", None), ("Pronóstico", "mercado", None), ("Probabilidad", "prob", PCT),
          ("Cuota justa", lambda f, r: f"=IFERROR(1/G{f},\"\")", DEC2), ("Cuota mercado", "cuota", DEC2),
          ("Recomendada", "recomendada", None), ("Mi lista", lambda f, r: None, None),
          ("ln P (aux)", lambda f, r: f'=IF(K{f}="Sí",LN(G{f}),0)', "0.000"),
          ("N° en lista (aux)", lambda f, r: f'=IF(K{f}="Sí",COUNTIF(K$5:K{f},"Sí"),"")', ENT),
          ("ID partido", "id", None)]
    m0, m1 = tabla(wm, 4, cm, Ms, {"Partido": 38, "Pronóstico": 36, "Liga": 16})
    for f in range(m0, m1 + 1):
        c = wm.cell(f, 11)
        c.fill, c.font = FILL_IN, F_IN
    dv = DataValidation(type="list", formula1='"Sí,No"', allow_blank=True)
    wm.add_data_validation(dv)
    dv.add(f"K{m0}:K{m1}")
    wm.column_dimensions["L"].hidden = True
    wm.column_dimensions["M"].hidden = True

    # ---------------- Mi lista ----------------
    wl = wb.create_sheet("Mi lista")
    encabezado(wl, "Mi lista personalizada", sub)
    wl["A4"], wl["B4"] = "Selecciones", f'=COUNTIF(Mercados!K{m0}:K{m1},"Sí")'
    wl["A5"], wl["B5"] = "Probabilidad combinada", f"=IF(B4=0,\"\",EXP(SUM(Mercados!L{m0}:L{m1})))"
    wl["A6"], wl["B6"] = "Cuota justa combinada", '=IFERROR(1/B5,"")'
    wl["A7"] = ("Supone selecciones independientes: dos pronósticos del mismo partido están correlacionados "
                "y la probabilidad real puede diferir.")
    for c in ("A4", "A5", "A6"):
        wl[c].font = Font(name=FONT, size=10, bold=True)
    wl["B4"].font = wl["B5"].font = wl["B6"].font = F_TXT
    wl["B5"].number_format, wl["B6"].number_format = PCT, DEC2
    wl["A7"].font = F_SUB
    cl = [("N°", lambda f, r: r, ENT)]
    for h, letra, fmt in (("Fecha", "A", None), ("Hora", "B", None), ("Liga", "C", None), ("Partido", "D", None),
                          ("Pronóstico", "F", None), ("Probabilidad", "G", PCT), ("Cuota justa", "H", DEC2)):
        cl.append((h, (lambda le: lambda f, r: f'=IFERROR(INDEX(Mercados!{le}${m0}:{le}${m1},'
                                               f'MATCH(A{f},Mercados!M${m0}:M${m1},0)),"")')(letra), fmt))
    tabla(wl, 9, cl, list(range(1, N_MI_LISTA + 1)), {"Partido": 38, "Pronóstico": 36, "Liga": 16, "N°": 6})
    wl.auto_filter.ref = None
    wl.column_dimensions["A"].width = 24

    # ---------------- Marcadores ----------------
    wk = wb.create_sheet("Marcadores")
    encabezado(wk, "Marcadores más probables por partido", sub)
    ck = [("ID", "partido", None),
          ("Partido", lambda f, r: f'=IFERROR(INDEX(Partidos!F${p0}:F${p1},MATCH(A{f},Partidos!A${p0}:A${p1},0))'
                                   f'&" – "&INDEX(Partidos!G${p0}:G${p1},MATCH(A{f},Partidos!A${p0}:A${p1},0)),"")', None),
          ("Orden", "orden", ENT), ("Marcador", "marcador", None), ("Probabilidad", "prob", PCT)]
    tabla(wk, 4, ck, MK, {"Partido": 40})

    # ---------------- Jugadores ----------------
    wj = wb.create_sheet("Jugadores")
    encabezado(wj, "Pronósticos por jugador (principales de cada equipo)", sub)
    cj = [("Fecha", "fecha", None), ("Hora", "hora", None), ("Liga", "liga", None), ("Partido", "partido", None),
          ("Equipo", "equipo", None), ("Jugador", "jugador", None), ("Posición", "posicion", None),
          ("Duda", "duda", None), ("P titular", "p_titular", PCT), ("Tiros esperados", "tiros", DEC2),
          ("Tiros a puerta esp.", "tiros_puerta", DEC2), ("P 1+ tiro a puerta", "p_tiro_puerta", PCT),
          ("P 2+ tiros a puerta", "p_2_tiros_puerta", PCT), ("P anota", "p_anota", PCT),
          ("Atajadas esp.", "atajadas", DEC2), ("P más de 2.5 atajadas", "p_atajadas_mas_2_5", PCT),
          ("P más de 3.5 atajadas", "p_atajadas_mas_3_5", PCT)]
    tabla(wj, 4, cj, sorted(JG, key=lambda j: (j["fecha"], j.get("hora") or "", j["partido"], -(j.get("p_anota") or 0))),
          {"Partido": 38, "Jugador": 24, "Equipo": 20, "Liga": 16})

    # ---------------- Semana anterior ----------------
    ws = wb.create_sheet("Semana anterior")
    sem = SM[0]["semana"] if SM else ""
    encabezado(ws, f"Semana anterior ({sem}): resultado real frente a lo pronosticado",
               "Ilustrativo. «Reconstruido» = pronóstico recalculado solo con datos previos al partido.")
    cs = [("Fecha", "fecha", None), ("Liga", "liga", None), ("Partido", "partido", None), ("Marcador", "marcador", None),
          ("Ganador previsto", "ganador_previsto", None), ("P previsto", "prob_ganador_previsto", PCT),
          ("Ganador real", "ganador_real", None),
          ("Acierto ganador", lambda f, r: f"=IF(E{f}=G{f},1,0)", ENT),
          ("Goles prev.", "goles_previstos", DEC1), ("Goles reales", "goles_reales", ENT),
          ("Error goles", lambda f, r: f'=IF(OR(I{f}="",J{f}=""),"",J{f}-I{f})', DEC1),
          ("Córners prev.", "corners_previstos", DEC1), ("Córners reales", "corners_reales", ENT),
          ("Error córners", lambda f, r: f'=IF(OR(L{f}="",M{f}=""),"",M{f}-L{f})', DEC1),
          ("Amarillas prev.", "amarillas_previstas", DEC1), ("Amarillas reales", "amarillas_reales", ENT),
          ("Error amarillas", lambda f, r: f'=IF(OR(O{f}="",P{f}=""),"",P{f}-O{f})', DEC1),
          ("Tiros puerta prev.", "tiros_puerta_previstos", DEC1), ("Tiros puerta reales", "tiros_puerta_reales", ENT),
          ("Error tiros puerta", lambda f, r: f'=IF(OR(R{f}="",S{f}=""),"",S{f}-R{f})', DEC1),
          ("Anotadores previstos (top 3)", "anotadores_previstos", None),
          ("Anotadores reales", "anotadores_reales", None), ("Previstos que anotaron", "anotadores_acertados", ENT),
          ("Reconstruido", "reconstruido", None)]
    s0, s1 = tabla(ws, 6, cs, SM, {"Partido": 38, "Ganador previsto": 22, "Ganador real": 22, "Liga": 16,
                                    "Anotadores previstos (top 3)": 46, "Anotadores reales": 50})
    ws["A4"], ws["B4"] = "Partidos", f"=COUNTA(C{s0}:C{s1})"
    ws["C4"], ws["D4"] = "Acierto del ganador", f"=IFERROR(AVERAGE(H{s0}:H{s1}),\"\")"
    ws["E4"], ws["F4"] = "Error medio absoluto goles", (f'=IFERROR(SUMPRODUCT((I{s0}:I{s1}<>"")*(J{s0}:J{s1}<>"")*ABS(J{s0}:J{s1}-I{s0}:I{s1}))'
                                                        f'/SUMPRODUCT((I{s0}:I{s1}<>"")*(J{s0}:J{s1}<>"")),"")')
    ws["G4"], ws["H4"] = "Previstos que anotaron", f"=SUM(W{s0}:W{s1})"
    ws["D4"].number_format, ws["F4"].number_format = PCT, DEC2
    for c in ("A4", "C4", "E4", "G4"):
        ws[c].font = Font(name=FONT, size=10, bold=True)
    for c in ("B4", "D4", "F4", "H4"):
        ws[c].font = F_TXT
    ws.conditional_formatting.add(f"H{s0}:H{s1}", CellIsRule(operator="equal", formula=["1"],
                                                             fill=PatternFill("solid", fgColor="C6EFCE")))

    # ---------------- Evaluación ----------------
    we = wb.create_sheet("Evaluación")
    encabezado(we, "Evaluación de pronósticos publicados (partidos ya jugados)",
               "RPS: 0 = perfecto; menor es mejor. RPS base = frecuencias históricas de la liga.")
    ce = [("Fecha", "fecha", None), ("Liga", "liga", None), ("Partido", "partido", None), ("Marcador", "marcador", None),
          ("Resultado", "resultado", None), ("Fuente", "fuente", None), ("P Local", "p_local", PCT),
          ("P Empate", "p_empate", PCT), ("P Visita", "p_visita", PCT), ("Favorito", "favorito", None),
          ("P favorito", "p_favorito", PCT),
          ("Acierto", lambda f, r: f"=IF(J{f}=E{f},1,0)", ENT),
          ("RPS publicado", "rps", "0.000"), ("RPS modelo", "rps_modelo", "0.000"),
          ("RPS mercado", "rps_mercado", "0.000"), ("RPS base", "rps_base", "0.000"),
          ("Goles", "goles", ENT), ("Goles esperados", "goles_esperados", DEC2),
          ("Recomendación", "recomendacion", None), ("P recomendación", "p_recomendacion", PCT),
          ("Recomendación acertada", "recomendacion_ok", ENT)]
    e0, e1 = tabla(we, 4, ce, sorted(EV, key=lambda e: (e["fecha"], e["liga"])), {"Partido": 34, "Liga": 16, "Recomendación": 30})

    # ---------------- Fiabilidad ----------------
    wf = wb.create_sheet("Fiabilidad")
    encabezado(wf, "Fiabilidad del modelo por liga (backtest walk-forward)",
               "RPS: menor es mejor. Mejora = cuánto reduce el modelo el error frente a la base histórica.")
    cf = [("Liga", "liga", None), ("Partidos", "partidos", ENT), ("RPS base", "rps_base", "0.0000"),
          ("RPS modelo", "rps_modelo", "0.0000"), ("RPS mercado", "rps_mercado", "0.0000"),
          ("Mejora vs base", lambda f, r: f'=IFERROR((C{f}-D{f})/C{f},"")', PCT),
          ("Brecha vs mercado", lambda f, r: f'=IFERROR(D{f}-E{f},"")', "0.0000"), ("Fecha backtest", "fecha", None)]
    tabla(wf, 4, cf, FI, {"Liga": 18})

    # ---------------- Resumen ----------------
    encabezado(wr, "Pronósticos de fútbol — resumen", sub)
    hdr = ["Liga", "Partidos próximos", "Con cuotas", "P favorito media", "Evaluados", "Acierto favorito",
           "RPS publicado", "RPS mercado", "Mejora backtest vs base"]
    for j, h in enumerate(hdr, 1):
        c = wr.cell(4, j, h)
        c.font, c.fill = F_HDR, FILL_HDR
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    wr.row_dimensions[4].height = 30
    PR = lambda c: f"Partidos!{c}${p0}:{c}${p1}"
    ER = lambda c: f"'Evaluación'!{c}${e0}:{c}${e1}"
    for i, lg in enumerate(ligas + ["Total"]):
        f = 5 + i
        tot = lg == "Total"
        wr.cell(f, 1, lg)
        crit = '"*"' if tot else f"A{f}"
        vals = [
            f"=COUNTIF({PR('B')},{crit})",
            f'=COUNTIFS({PR("B")},{crit},{PR("H")},"mercado*")',
            f'=IFERROR(AVERAGEIF({PR("B")},{crit},{PR("M")}),"")',
            f"=COUNTIF({ER('B')},{crit})",
            f'=IFERROR(AVERAGEIF({ER("B")},{crit},{ER("L")}),"")',
            f'=IFERROR(AVERAGEIF({ER("B")},{crit},{ER("M")}),"")',
            f'=IFERROR(AVERAGEIFS({ER("O")},{ER("B")},{crit},{ER("O")},"<>"),"")',
            '' if tot else f'=IFERROR(INDEX(Fiabilidad!F$5:F$30,MATCH(A{f},Fiabilidad!A$5:A$30,0)),"")',
        ]
        for j, (v, fmt) in enumerate(zip(vals, [ENT, ENT, PCT, ENT, PCT, "0.000", "0.000", PCT]), 2):
            c = wr.cell(f, j, v or None)
            c.number_format = fmt
            c.font = F_VERDE if v and "!" in v else F_TXT
        wr.cell(f, 1).font = Font(name=FONT, size=10, bold=tot)
        for j in range(1, 10):
            wr.cell(f, j).border = BORDE
    fin = 5 + len(ligas) + 2
    notas = [
        "Pestañas: Partidos (1X2, goles, estadísticas), Recomendaciones (lo más sólido de cada partido), "
        "Mercados + Mi lista (constructor personalizado), Marcadores, Jugadores, Semana anterior, Evaluación y Fiabilidad.",
        "Para armar tu lista: en Mercados escribe «Sí» en la columna amarilla «Mi lista»; la pestaña Mi lista muestra "
        f"las primeras {N_MI_LISTA} selecciones y su probabilidad combinada.",
        "Texto verde = fórmula que lee otra pestaña. Cuota justa = 1 / probabilidad (sin margen de la casa).",
        AVISO,
    ]
    for i, n in enumerate(notas):
        wr.cell(fin + i, 1, n).font = F_SUB
    wr.column_dimensions["A"].width = 20
    for j in range(2, 10):
        wr.column_dimensions[get_column_letter(j)].width = 15
    wr.freeze_panes = "B5"

    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    print(f"{len(P)} partidos, {len(M)} mercados, {len(JG)} jugadores, {len(SM)} de la semana anterior -> {out}")


if __name__ == "__main__":
    main()
