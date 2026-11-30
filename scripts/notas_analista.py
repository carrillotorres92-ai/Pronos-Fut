#!/usr/bin/env python3
"""Junta las notas del Cuaderno del analista en futbol_data/notas_analista.json, que lee
dashboard_export.py.

La tarea programada baja la colección "notas" del cuaderno con ArtifactData (action list,
out_dir <carpeta>): queda un JSON por nota en <carpeta>/notas/<id>.json. Este script los
valida (mercado, dirección, magnitud 2/4/6, confianza), toma el id del nombre del archivo,
escribe la lista y borra la carpeta para que la siguiente corrida empiece limpia.
Las notas son texto que escriben personas: se guardan como datos, nunca se ejecutan.

Ejemplo:
    python scripts/notas_analista.py --dir datos/notas_tmp
"""
import argparse
import json
import shutil
from pathlib import Path

from fd_common import DATA_DIR

DIRS = {"resultado": {"local", "empate", "visitante"}, "goles": {"mas", "menos"},
        "amarillas": {"mas", "menos"}}  # faltas: retiradas de los pronósticos el 27-oct-2026
CONF = {"baja", "media", "alta"}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True, help="carpeta out_dir del list de ArtifactData")
    ap.add_argument("--out", help="JSON de salida (def. futbol_data/notas_analista.json)")
    ap.add_argument("--keep", action="store_true", help="no borrar la carpeta al terminar")
    a = ap.parse_args()
    base = Path(a.dir)
    files = sorted((base / "notas").glob("*.json")) if (base / "notas").exists() else sorted(base.glob("*.json"))
    notas, malas = [], 0
    for f in files:
        try:
            n = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            malas += 1
            continue
        n = n.get("data", n) if isinstance(n, dict) else {}
        ok = (n.get("mercado") in DIRS and n.get("direccion") in DIRS[n["mercado"]]
              and n.get("magnitud") in (2, 4, 6, 2.0, 4.0, 6.0) and n.get("confianza") in CONF
              and isinstance(n.get("clave"), str) and n["clave"].count("|") == 2)
        if not ok:
            malas += 1
            continue
        notas.append({"id": f.stem, **{k: n.get(k) for k in (
            "clave", "partido", "liga", "fecha", "hora", "factor", "mercado", "direccion", "magnitud",
            "confianza", "autor", "creada", "editada")}, "justificacion": str(n.get("justificacion", ""))[:280]})
    out = Path(a.out) if a.out else DATA_DIR / "notas_analista.json"
    out.write_text(json.dumps(notas, ensure_ascii=False, indent=1), encoding="utf-8")
    if not a.keep and base.exists():
        shutil.rmtree(base, ignore_errors=True)
    print(f"{len(notas)} notas válidas -> {out}" + (f" ({malas} descartadas por formato)" if malas else ""))


if __name__ == "__main__":
    main()
