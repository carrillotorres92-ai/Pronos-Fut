# Jugadores a una amarilla de la suspensión (17-dic-2026)

Pregunta: un jugador a una amarilla de ser suspendido, ¿recibe más o menos amarillas que su ritmo normal?
Datos: calendarios de ESPN (quién vio amarilla) y alineaciones en caché, 2022-23 a 2026-27, 8 ligas. Solo titulares.

Reglas: **corte** (Inglaterra: 5 amarillas antes del partido 19 del equipo, o 10 antes del 32; pasado el corte el
umbral se borra) y **ciclo de 5** (España y Alemania: suspensión en la 5.ª, 10.ª, 15.ª…).

## 1. Contra su propio ritmo en la temporada (partidos sin riesgo)

| Liga | Regla | En riesgo (tit.) | Ratio | Control: una amarilla menos | Neto |
|---|---|---|---|---|---|
| Premier | corte | 1,128 | 0.60 | 0.85 | 0.71 |
| Championship | corte | 1,295 | 0.63 | 0.77 | 0.82 |
| League One | corte | 1,328 | 0.76 | 0.82 | 0.93 |
| League Two | corte | 1,271 | 0.67 | 0.78 | 0.87 |
| LaLiga | ciclo 5 | 2,781 | 0.74 | 0.86 | 0.86 |
| LaLiga 2 | ciclo 5 | 3,795 | 0.77 | 0.86 | 0.89 |
| Bundesliga | ciclo 5 | 1,870 | 0.66 | 0.82 | 0.80 |
| 2. Bundesliga | ciclo 5 | 1,698 | 0.59 | 0.82 | 0.71 |
| **Total corte** | | 5,022 | **0.67** (z = −12.5) | 0.80 | 0.83 |
| **Total ciclo 5** | | 10,144 | **0.71** (z = −15.3) | 0.85 | 0.83 |

Premier, partidos 16 a 19 con 4 amarillas (el caso de Boxing Day): ratio 0.67 (359 titularidades, z = −3.2).

## 2. Factor para nuestro modelo

Contra una tasa previa encogida a la liga (k = 10), como la del modelo: riesgo / resto = **0.69 con corte** y
**0.77 con ciclo de 5** (por liga: 0.63 a 0.82, todas por debajo de 1). Aplicado desde el 17-dic-2026 en
`scripts/primeros_jugadores.py` (mercado «Recibe tarjeta amarilla»), solo en partidos de la misma liga.

Implicación para apostar: «recibe tarjeta» de un jugador en riesgo suele estar sobrevalorado por las casas; la
historia de «la busca para descansar en fiestas» va al revés de los datos.

Script: `scripts/estudios/amarillas_riesgo.py`.
