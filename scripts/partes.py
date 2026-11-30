"""Divide archivos grandes del dashboard en partes pequeñas (19-nov-2026).

claude.ai no podía revisar los archivos grandes subidos al artefacto (mercados.json ~4.7 MB, logos.json ~1.4 MB)
y por eso no dejaba compartir el dashboard públicamente. Cada archivo se sube en N partes de menos de 1 MB y la
página las vuelve a unir con un dash.calc del mismo nombre ("mercados", "logos").

El archivo completo (mercados.json, logos.json) se sigue escribiendo para los scripts locales; las partes son
solo para subir. N es fijo porque la página declara las partes por nombre: si una parte pasa de 1 MB, se avisa.
"""
import json
from pathlib import Path

PARTES = {"mercados": 8, "logos": 3}
LIMITE = 1_000_000


def escribir_partes(nombre: str, filas: list, carpeta: Path, clave=None) -> list[Path]:
    """Escribe <nombre>_1.json … <nombre>_N.json. Con `clave`, todas las filas con la misma clave (p. ej. el
    id del partido) van a la misma parte, repartidas por orden de aparición para que queden parejas."""
    n = PARTES[nombre]
    grupos: list[list] = [[] for _ in range(n)]
    if clave is None:
        for i, r in enumerate(filas):
            grupos[i % n].append(r)
    else:
        orden: dict = {}
        for r in filas:
            k = r.get(clave)
            if k not in orden:
                orden[k] = len(orden) % n
            grupos[orden[k]].append(r)
    rutas = []
    for i, g in enumerate(grupos, 1):
        p = carpeta / f"{nombre}_{i}.json"
        txt = json.dumps(g, ensure_ascii=False, separators=(",", ":"))
        p.write_text(txt, encoding="utf-8")
        if len(txt.encode("utf-8")) > LIMITE:
            print(f"  AVISO: {p.name} pesa {len(txt.encode('utf-8')):,} bytes (> 1 MB); sube PARTES['{nombre}'] y la página")
        rutas.append(p)
    return rutas


def partir_archivo(nombre: str, carpeta: Path, clave=None) -> list[Path]:
    filas = json.loads((carpeta / f"{nombre}.json").read_text(encoding="utf-8"))
    return escribir_partes(nombre, filas, carpeta, clave)


if __name__ == "__main__":
    import sys
    from fd_common import DATA_DIR
    d = DATA_DIR / "dashboard"
    for nom, cl in (("mercados", "id"), ("logos", None)):
        if len(sys.argv) > 1 and nom not in sys.argv[1:]:
            continue
        for p in partir_archivo(nom, d, cl):
            print(p.name, p.stat().st_size)
