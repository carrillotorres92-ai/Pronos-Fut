# Jugadores a una amarilla de la suspensión (Premier League, 17-dic-2026)

Pregunta: un jugador con 4 amarillas antes del partido 19 de su equipo (con la 5.ª se pierde un partido),
¿recibe más o menos amarillas que su ritmo normal? Datos: calendario de ESPN (quién vio amarilla) y alineaciones
en caché, Premier 2022-23 a 2026-27, 1,506 partidos con alineación. Solo titulares; cada jugador se compara con su
propio ritmo en la misma temporada en partidos sin riesgo de suspensión.

| Situación | Titularidades | Amarillas | Esperadas | Ratio |
|---|---|---|---|---|
| 4 amarillas, partido 19 o antes | 982 | 184 | 282 | **0.65** (z = −5.9) |
| 4 amarillas, partidos 16 a 19 | 359 | 67 | 99 | **0.67** (z = −3.2) |
| 4 o 9 amarillas con riesgo (umbrales 19 y 32) | 1,128 | 204 | 339 | **0.60** (z = −7.3) |
| Control: 4 amarillas después del partido 19 | 1,547 | 264 | 304 | 0.87 |
| Control: 3 amarillas, partido 19 o antes | 1,750 | 344 | 387 | 0.89 |

Los controles salen en ~0.88 porque la base incluye las amarillas que los llevaron ahí (sesgo de selección).
Descontando eso, el efecto neto es de ~25% menos amarillas cuando hay suspensión en juego. Los jugadores se
cuidan: pasado el partido 19 el umbral de 5 deja de aplicar, así que evitar la tarjeta 2 o 3 partidos más les
sale gratis. Implicación: las apuestas «recibe tarjeta» de jugadores en riesgo suelen estar sobrevaloradas; el
modelo de tarjetas debería multiplicar su probabilidad por ~0.7 en esos casos.

Script: `scripts/estudios/amarillas_riesgo.py`.
