#!/usr/bin/env python3
"""Qué archivos subir a cada dashboard de claude.ai y cómo dejar registro (tarea diaria en la nube, nube/TAREA.md).

  pendientes --datasets DIR --origen DIR --registro JSON --clave PREFIJO NOMBRE...
      DIR de --datasets es la carpeta que escribió ArtifactData list (out_dir) con datasets/<id>.json.
      Imprime JSON [{dataset, archivo, version, url_anterior}] solo con los archivos que cambiaron
      (sha256 distinto al registrado para la url que usa hoy el dataset). Omite los que no existen o
      pesan más de 1 MB (claude.ai no los revisa y deja de poder compartirse el dashboard).
  lote --subidas JSON --quien TEXTO
      --subidas: {dataset: {"archivo": ruta, "version": n, "url_anterior": "/_blob/..", "url": "/_blob/.."}}
      Imprime el arreglo `writes` para un solo ArtifactData batch.
  registrar --subidas JSON --origen DIR --registro JSON --clave PREFIJO --sin-uso TXT --artefacto NOMBRE --slug SLUG
      Después de un batch exitoso: guarda sha256 y url nueva y anota la url anterior en TXT (para borrarla).
"""
import argparse, hashlib, json, os, sys
from datetime import datetime, timezone

LIMITE = 1_000_000


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def leer(p, defecto):
    try:
        return json.load(open(p, encoding="utf-8-sig"))
    except FileNotFoundError:
        return defecto


def pendientes(a):
    reg = leer(a.registro, {})
    out = []
    for n in a.nombres:
        f = os.path.join(a.origen, f"{n}.json")
        dsf = os.path.join(a.datasets, "datasets", f"{n}.json")
        if not os.path.exists(f) or not os.path.exists(dsf):
            print(f"(omitido {n}: falta el archivo o el dataset)", file=sys.stderr); continue
        if os.path.getsize(f) > LIMITE:
            print(f"(omitido {n}: pesa más de 1 MB)", file=sys.stderr); continue
        ds = json.load(open(dsf, encoding="utf-8"))
        url = ds.get("source", {}).get("url")
        r = reg.get(f"{a.clave}/{n}.json", {})
        if r.get("url") == url and r.get("sha256") == sha(f):
            continue
        # la version no viene en el archivo: tómala de la respuesta de ArtifactData list
        out.append({"dataset": n, "archivo": os.path.abspath(f), "version": None, "url_anterior": url})
    print(json.dumps(out, ensure_ascii=False, indent=1))


def lote(a):
    sub = leer(a.subidas, {})
    ahora = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    w = [{"op": "update", "collection": "datasets", "doc_id": d, "if_version": v["version"],
          "data": {"source": {"kind": "file", "url": v["url"], "name": os.path.basename(v["archivo"])},
                   "updated": {"at": ahora, "by": a.quien}}} for d, v in sub.items()]
    print(json.dumps(w, ensure_ascii=False))


def registrar(a):
    sub = leer(a.subidas, {})
    reg = leer(a.registro, {})
    ahora = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lineas = []
    for d, v in sub.items():
        reg[f"{a.clave}/{d}.json"] = {"sha256": sha(v["archivo"]), "url": v["url"]}
        viejo = (v.get("url_anterior") or "").rsplit("/", 1)[-1]
        if viejo and viejo != v["url"].rsplit("/", 1)[-1]:
            lineas.append(f"{ahora}\t{a.artefacto}\t{a.slug}\t{viejo}\t{d}.json\n")
    json.dump(reg, open(a.registro, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    with open(a.sin_uso, "a", encoding="utf-8") as fh:
        fh.writelines(lineas)
    print(f"{len(sub)} registrados, {len(lineas)} anteriores anotados en {a.sin_uso}")


ap = argparse.ArgumentParser()
sp = ap.add_subparsers(dest="cmd", required=True)
p = sp.add_parser("pendientes"); p.add_argument("--datasets", required=True); p.add_argument("--origen", required=True)
p.add_argument("--registro", required=True); p.add_argument("--clave", required=True); p.add_argument("nombres", nargs="+")
p = sp.add_parser("lote"); p.add_argument("--subidas", required=True); p.add_argument("--quien", default="Claude (tarea en la nube)")
p = sp.add_parser("registrar")
for x in ("--subidas", "--origen", "--registro", "--clave", "--sin-uso", "--artefacto", "--slug"):
    p.add_argument(x, required=x != "--origen")
a = ap.parse_args()
{"pendientes": pendientes, "lote": lote, "registrar": registrar}[a.cmd](a)
