#!/usr/bin/env python3
"""Alineación probable, lesionados y dudas de 365Scores para los partidos por jugar (25-nov-2026, a pedido del usuario).

Lee la API pública que usa la web de 365Scores (webws.365scores.com), un pedido por día y uno por partido, con pausa
entre pedidos. Cruza cada partido de datos/dashboard/partidos.json con el de 365Scores (misma fecha, nombres
parecidos) y cada jugador de jugadores.json con el suyo. Escribe datos/fuente365/AAAA-MM-DD_HHMM.json con, por
jugador nuestro: estado en 365Scores (Starting = XI probable o confirmado, Substitute, Missing, Doubtful), motivo de la
baja y nuestra p_titular de ese momento. Sirve para medir, cuando salgan las alineaciones confirmadas, si el XI probable
de 365Scores acierta más que nuestra p_titular (evaluar_365.py).

Con --aplicar (después de dashboard_export.py) corrige con lo seguro: un jugador que 365Scores da como baja
(«Missing»: lesión, sanción o descanso) queda con p_titular 0 y se quitan sus selecciones de jugador de los mercados
(así no entra en «Mejor pronóstico» ni en los parlays); uno «en duda» queda con p_titular de 50% como máximo.
El XI probable (titular/suplente) NO se aplica todavía: primero se mide con --evaluar contra las alineaciones
confirmadas si acierta más que nuestra p_titular.

Uso:  python scripts/fuente365.py [--dias 2] [--aplicar]
      python scripts/fuente365.py --evaluar      (compara las fotos guardadas con las alineaciones confirmadas)
"""
import argparse
import json
import re
import time
import unicodedata
import urllib.request
from datetime import date, datetime, timedelta
from difflib import SequenceMatcher

from fd_common import DATA_DIR

API = "https://webws.365scores.com/web/"
Q = "appTypeId=5&langId=29&timezoneName=America%2FMexico_City&userCountryId=31"
DASH = DATA_DIR / "dashboard"
OUT = DATA_DIR / "fuente365"
PAUSA = 0.6


def _get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (pronosticos personales)", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def _n(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(fc|cf|sc|ac|cd|sk|fk|club|de|the|afc|ssc|as|cp|kv|1\.)\b", " ", s)
    return re.sub(r"[^a-z0-9 ]", " ", s).split().__str__()


def _sim(a: str, b: str) -> float:
    na = unicodedata.normalize("NFKD", str(a)).encode("ascii", "ignore").decode().lower()
    nb = unicodedata.normalize("NFKD", str(b)).encode("ascii", "ignore").decode().lower()
    ta = set(re.findall(r"[a-z]{3,}", na)) - {"club", "the", "real"}
    tb = set(re.findall(r"[a-z]{3,}", nb)) - {"club", "the", "real"}
    jac = len(ta & tb) / max(1, min(len(ta), len(tb))) if ta and tb else 0
    return max(jac, SequenceMatcher(None, na, nb).ratio())


def _sim_jug(a: str, b: str) -> float:
    """Jugadores: apellido igual pesa mucho; si no, parecido del nombre completo."""
    na = unicodedata.normalize("NFKD", a).encode("ascii", "ignore").decode().lower().split()
    nb = unicodedata.normalize("NFKD", b).encode("ascii", "ignore").decode().lower().split()
    if not na or not nb:
        return 0
    if na[-1] == nb[-1] and (na[0][0] == nb[0][0] or len(na) == 1 or len(nb) == 1):
        return 1.0
    return SequenceMatcher(None, " ".join(na), " ".join(nb)).ratio()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dias", type=int, default=2, help="días desde hoy (def. 2: hoy y mañana)")
    ap.add_argument("--aplicar", action="store_true", help="aplica bajas y dudas a jugadores.json y mercados")
    ap.add_argument("--evaluar", action="store_true", help="mide el XI probable contra las alineaciones confirmadas")
    a = ap.parse_args()
    if a.evaluar:
        return evaluar()
    P = json.loads((DASH / "partidos.json").read_text(encoding="utf-8"))
    J = json.loads((DASH / "jugadores.json").read_text(encoding="utf-8"))
    hoy = date.today()
    fechas = [(hoy + timedelta(days=k)).isoformat() for k in range(a.dias)]
    P = [p for p in P if p["fecha"] in fechas]
    juegos = []
    for f in fechas:
        d = datetime.fromisoformat(f).strftime("%d/%m/%Y")
        try:
            juegos += _get(f"{API}games/allscores/?{Q}&sports=1&startDate={d}&endDate={d}")["games"]
        except Exception as e:
            print(f"(sin calendario de 365Scores para {f}: {e})")
        time.sleep(PAUSA)
    por_id = {}
    for p in P:
        # misma fecha y, si la conocemos, misma hora; fuera juveniles, femeniles y reservas (mismos nombres de club)
        juvenil = re.compile(r"\b(u-?1\d|u-?2[0-3]|sub-?\d\d|youth|juvenil|women|femenil|fem\.?|reserv|ii|b)\b", re.I)
        cands = [g for g in juegos if str(g.get("startTime", ""))[:10] == p["fecha"]
                 and not juvenil.search(f"{g.get('competitionDisplayName', '')} {g['homeCompetitor']['name']} {g['awayCompetitor']['name']}")
                 and (not p.get("hora") or str(g.get("startTime", ""))[11:16] == p["hora"])]
        best = max(cands, key=lambda g: _sim(p["local"], g["homeCompetitor"]["name"]) + _sim(p["visitante"], g["awayCompetitor"]["name"]), default=None)
        if best and _sim(p["local"], best["homeCompetitor"]["name"]) + _sim(p["visitante"], best["awayCompetitor"]["name"]) >= 1.3:
            por_id[p["id"]] = best["id"]
            p["_comp365"] = best.get("competitionDisplayName")
    print(f"{len(por_id)} de {len(P)} partidos cruzados con 365Scores")
    filas, partidos = [], []
    for p in P:
        gid = por_id.get(p["id"])
        if not gid:
            continue
        try:
            g = _get(f"{API}game/?{Q}&gameId={gid}")["game"]
        except Exception as e:
            print(f"  ({p['local']} – {p['visitante']}: {e})")
            continue
        time.sleep(PAUSA)
        nombres = {m["id"]: m["name"] for m in g.get("members", [])}
        info = {"id": p["id"], "game365": gid, "liga": p["liga"], "local": p["local"], "visitante": p["visitante"], "lados": {}}
        for lado, comp, eq in (("Local", g["homeCompetitor"], p["local"]), ("Visitante", g["awayCompetitor"], p["visitante"])):
            L = comp.get("lineups") or {}
            mem = [{"nombre": nombres.get(m["id"], ""), "estado": m.get("statusText"), "dudoso": bool(m.get("isDoubtful")),
                    "motivo": (m.get("injury") or [{}])[0].get("reason") if isinstance(m.get("injury"), list) else None,
                    "regreso": (m.get("injury") or [{}])[0].get("expectedReturn") if isinstance(m.get("injury"), list) else None}
                   for m in L.get("members", []) if m.get("statusText") != "Management"]
            info["lados"][lado] = {"estado_xi": L.get("status"), "probable": L.get("isProbable"), "formacion": L.get("formation"), "n": len(mem)}
            nuestros = [j for j in J if j["id"] == p["id"] and j.get("lado") == lado]
            for j in nuestros:
                m = max(mem, key=lambda x: _sim_jug(j["jugador"], x["nombre"]), default=None)
                ok = m is not None and _sim_jug(j["jugador"], m["nombre"]) >= 0.82
                filas.append({"id": p["id"], "liga": p["liga"], "partido": f"{p['local']} – {p['visitante']}", "equipo": eq, "lado": lado,
                              "jid": j["jid"], "jugador": j["jugador"], "posicion": j.get("posicion"), "p_titular": j.get("p_titular"),
                              "estado365": m["estado"] if ok else "No aparece", "nombre365": m["nombre"] if ok else None,
                              "dudoso365": m["dudoso"] if ok else None, "motivo365": m["motivo"] if ok else None,
                              "regreso365": m["regreso"] if ok else None, "xi365": L.get("status")})
        partidos.append(info)
    OUT.mkdir(exist_ok=True)
    f = OUT / f"{datetime.now():%Y-%m-%d_%H%M}.json"
    f.write_text(json.dumps({"creado": datetime.now().isoformat(timespec="minutes"), "partidos": partidos, "jugadores": filas},
                            ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(filas)} jugadores nuestros con estado de 365Scores -> {f}")
    if a.aplicar:
        aplicar(filas)


def aplicar(filas):
    """Bajas: p_titular 0 y fuera sus mercados de jugador. Dudas: p_titular 50% como máximo.
    Alineación confirmada (25-nov-2026): titular → p_titular 100%; banca o fuera → 0% y sin sus mercados."""
    conf = {f["jid"]: f for f in filas if f.get("xi365") == "Confirmado" and f["estado365"] != "No aparece"}
    est = {f["jid"]: f for f in filas if f["estado365"] in ("Missing", "Doubtful") and f["jid"] not in conf}
    if not est and not conf:
        print("Sin bajas, dudas ni alineaciones confirmadas que aplicar.")
        return
    fj = DASH / "jugadores.json"
    J = json.loads(fj.read_text(encoding="utf-8"))
    bajas, n_tit = set(), 0
    for j in J:
        c = conf.get(j["jid"])
        if c:
            if c["estado365"] == "Starting":
                j["p_titular"], j["duda"] = 1.0, False
                j.pop("baja", None)
                n_tit += 1
            else:
                j["p_titular"], j["duda"] = 0.0, True
                j["baja"] = "Suplente en la alineación confirmada" if c["estado365"] == "Substitute" else \
                    f"Baja: {c.get('motivo365') or 'no está en la convocatoria'}"
                bajas.add(j["jid"])
            continue
        f = est.get(j["jid"])
        if not f:
            continue
        motivo = f.get("motivo365") or ("lesión, sanción o descanso" if f["estado365"] == "Missing" else "molestia")
        if f["estado365"] == "Missing":
            j["p_titular"], j["duda"], j["baja"] = 0.0, True, f"Baja: {motivo}"
            bajas.add(j["jid"])
        else:
            j["p_titular"] = min(float(j.get("p_titular") or 0), 0.5)
            j["duda"], j["baja"] = True, f"En duda: {motivo}"
    fj.write_text(json.dumps(J, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    fm = DASH / "mercados.json"
    M = json.loads(fm.read_text(encoding="utf-8"))
    def jid_de(m):
        if m.get("grupo") != "Jugadores" or "|j:" not in m["sel"]:
            return None
        return m["id"] + "|" + m["sel"].split("|j:")[1].split(":")[0]
    antes = len(M)
    M = [m for m in M if jid_de(m) not in bajas]
    fm.write_text(json.dumps(M, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    import partes  # partes < 1 MB que sube la tarea
    partes.escribir_partes("mercados", M, DASH, clave="id")
    n_dudas = sum(1 for f in est.values() if f["estado365"] == "Doubtful")
    print(f"Aplicado: {len(bajas)} bajas o suplentes (p_titular 0, {antes - len(M)} selecciones de jugador quitadas), "
          f"{n_dudas} dudas (p_titular ≤ 50%), {n_tit} titulares confirmados (p_titular 100%).")


def evaluar():
    """Brier de titularidad: nuestra p_titular contra el XI probable de 365Scores, con la alineación confirmada."""
    fotos = sorted(OUT.glob("20*.json"))
    if not fotos:
        print("No hay fotos guardadas.")
        return
    confirmados, filas = {}, []
    for f in fotos:
        d = json.loads(f.read_text(encoding="utf-8"))
        for p in d["partidos"]:
            gid = p["game365"]
            if gid not in confirmados:
                try:
                    g = _get(f"{API}game/?{Q}&gameId={gid}")["game"]
                    time.sleep(PAUSA)
                except Exception:
                    confirmados[gid] = None
                    continue
                nombres = {m["id"]: m["name"] for m in g.get("members", [])}
                tit = {}
                for comp in (g["homeCompetitor"], g["awayCompetitor"]):
                    L = comp.get("lineups") or {}
                    if L.get("isProbable") or str(L.get("status", "")).lower().startswith("sin"):
                        continue
                    for m in L.get("members", []):
                        tit[nombres.get(m["id"], "")] = m.get("statusText") == "Starting"
                confirmados[gid] = tit or None
        # la foto más reciente de cada jugador antes de la confirmación
        for j in d["jugadores"]:
            filas.append((f.name, j, next(p["game365"] for p in d["partidos"] if p["id"] == j["id"])))
    ult = {}
    for nombre, j, gid in filas:
        ult[(j["jid"], gid)] = (j, gid)
    pares = []
    for (jid, gid), (j, _) in ult.items():
        tit = confirmados.get(gid)
        if not tit or not j.get("nombre365"):
            continue
        real = tit.get(j["nombre365"])
        if real is None:
            real = False  # no estuvo ni en el banco
        p365 = {"Starting": 0.9, "Substitute": 0.15, "Missing": 0.0, "Doubtful": 0.35}.get(j["estado365"])
        if p365 is None or j.get("p_titular") is None:
            continue
        pares.append((float(j["p_titular"]), p365, int(real), j["estado365"]))
    if not pares:
        print("Todavía no hay alineaciones confirmadas para las fotos guardadas.")
        return
    import statistics as st
    b = lambda i: st.mean((x[i] - x[2]) ** 2 for x in pares)
    mezcla = st.mean(((0.5 * x[0] + 0.5 * x[1]) - x[2]) ** 2 for x in pares)
    acierto = st.mean(int((x[1] >= 0.5) == bool(x[2])) for x in pares)
    print(f"{len(pares)} jugadores con alineación confirmada")
    print(f"  Brier p_titular nuestra: {b(0):.4f} · XI probable 365Scores: {b(1):.4f} · mitad y mitad: {mezcla:.4f}")
    print(f"  El XI probable de 365Scores acertó titular/no titular en {acierto:.1%}")
    for e in ("Starting", "Substitute", "Missing", "Doubtful"):
        v = [x for x in pares if x[3] == e]
        if v:
            print(f"  {e:10s} {len(v):4d}  fueron titulares {st.mean(x[2] for x in v):.0%}  (nuestra p_titular media {st.mean(x[0] for x in v):.0%})")


if __name__ == "__main__":
    main()
