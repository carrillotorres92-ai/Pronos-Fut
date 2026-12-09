# Impacto de la alineación en el resultado (9-dic-2026, corregido el mismo día)

Script: `scripts/alineacion_impacto.py`. Datos: 25,803 partidos (50,200 equipo-partido) de 23 ligas, 2023-2026, con
alineación de ESPN, cuota de apertura y cierre; modelo walk-forward en 12,802 equipo-partido.
Ranking de jugadores con solo partidos anteriores: valor ofensivo (goles, asistencias, tiros a puerta, con decaimiento)
y regularidad (titularidades en los últimos 10).

**Corrección:** la primera versión ordenaba los partidos por hora de inicio, que falta en las cachés de 2023-2025: los
partidos de 2026 quedaban antes que los anteriores y el «historial» de un partido viejo incluía partidos futuros. Con el
orden por fecha los efectos frente al mercado se achican; las cifras de abajo son las corregidas.

## Tamaño del efecto (probabilidad de ganar del equipo)

| Situación | n | Gana real | Mercado cierre | Modelo | Real − mercado | Real − modelo |
|---|---|---|---|---|---|---|
| Top 3 completos | 13,270 | 38.9% | 38.9% | 38.1% | 0.0 | +0.8 |
| Faltan 2 del top 3 | 11,537 | 35.5% | 35.9% | 36.5% | −0.5 | −1.0 |
| Faltan los 3 | 2,118 | 33.3% | 33.9% | 34.6% | −0.6 | −1.3 |
| 2+ del top 3 fuera de la lista (lesión o sanción) | 4,498 | 33.7% | 35.0% | 35.6% | −1.2 | −1.9 |
| 2+ del top 3 en la banca (rotación) | 4,008 | 36.0% | 35.8% | 35.8% | +0.2 | +0.2 |
| 6+ ausentes del XI habitual | 6,494 | 34.8% | 35.3% | 36.4% | −0.4 | −1.6 |
| 3+ titulares fuera de posición | 1,643 | 32.5% | 32.9% | 32.6% | −0.4 | −0.1 |
| Portero suplente | 9,788 | 36.0% | 36.3% | 36.7% | −0.3 | −0.7 |

Goles a favor: 1.45 con el top 3 completo, 1.27 sin los 3 (−12%). Goles en contra con 3+ fuera de posición: 1.50
frente a 1.36. Fuera de posición baja las victorias de 38.6% a 32.5%, pero la cuota ya lo cobra completo.

## ¿Agrega información? (logística con offset)
- Frente al modelo: diferencia de ausencias del XI habitual (propias − rival) z = −3.7, log-loss fuera de muestra
  −2.07/1000; junto con el top 3 fuera de la lista, RPS fuera de muestra −1.07/1000 (ee 0.35). Se integra.
- Frente a la cuota de cierre: top 3 fuera de la lista −0.16/1000 de RPS fuera de muestra (ee 0.10). No alcanza: la
  cuota no se toca (el ajuste se registra en sombra para medirlo).
- En las 7 ligas con ajuste de goles por alineación, ese ajuste (d_ataque) deja de aportar al 1X2 una vez que entran las
  bajas (z 0.4): el 1X2 del modelo se mueve solo con las bajas y el de goles queda para los mercados de goles.

## Conclusión
1. Pesa la ausencia por lesión o sanción y la de muchos titulares habituales; la rotación (top 3 en la banca) no.
2. El mercado ya cobra casi todo: fuera de posición, defensa improvisada, portero suplente y bajas.
3. El modelo no veía la alineación: ahora, con la alineación confirmada, se corrige (cuotas_previas.py).
