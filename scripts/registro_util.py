"""Reglas comunes para usar el registro de pronósticos sin fuga de información.

Una publicación cuenta para evaluar un partido solo si se hizo ANTES de su hora de inicio. La hora
de inicio (local) se guarda en la columna `inicio` desde el 2-nov-2026; para las filas anteriores se
completó con el calendario de ESPN (`auditoria_temporal.py --rellenar`). Si una fila no tiene hora
de inicio se usa la regla anterior: publicada a más tardar el día del partido.
"""
from __future__ import annotations

import pandas as pd

from fd_common import DATA_DIR

INICIOS = DATA_DIR / "auditoria" / "inicios.csv"
CLAVE = ["liga", "local", "visitante", "fecha_partido"]


def con_inicio(R: pd.DataFrame) -> pd.DataFrame:
    """Añade/completa `inicio` desde el archivo de horas de inicio de la auditoría."""
    R = R.copy()
    if "inicio" not in R:
        R["inicio"] = pd.NA
    if INICIOS.exists():
        I = pd.read_csv(INICIOS)
        I["fecha_partido"] = I.fecha_partido.astype(str)
        idx = R.index
        R["fecha_partido_s"] = pd.to_datetime(R.fecha_partido).dt.strftime("%Y-%m-%d")
        R = R.merge(I.rename(columns={"inicio": "_ini", "fecha_partido": "fecha_partido_s"}),
                    on=["liga", "local", "visitante", "fecha_partido_s"], how="left")
        R.index = idx  # el merge conserva el orden: se recupera el índice original
        R["inicio"] = R["inicio"].where(R["inicio"].notna(), R.pop("_ini"))
        R = R.drop(columns="fecha_partido_s")
    return R


def previas(R: pd.DataFrame) -> pd.DataFrame:
    """Solo las filas publicadas antes del inicio del partido."""
    R = con_inicio(R)
    pred = pd.to_datetime(R.fecha_prediccion)
    ini = pd.to_datetime(R.inicio, errors="coerce")
    dia = pred.dt.normalize() <= pd.to_datetime(R.fecha_partido).dt.normalize()
    return R[(ini.notna() & (pred < ini)) | (ini.isna() & dia)]


def ultima_previa(R: pd.DataFrame) -> pd.DataFrame:
    """La última publicación anterior al inicio de cada partido."""
    return previas(R).sort_values("fecha_prediccion").groupby(CLAVE).tail(1)
