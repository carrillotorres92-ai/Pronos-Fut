# Impacto de la alineación en el resultado (9-dic-2026)

Script: `scripts/alineacion_impacto.py`. Datos: 25,212 partidos (49,168 equipo-partido) de 23 ligas, 2023-2026, con alineación de ESPN, cuota de apertura y cierre; modelo walk-forward en 12,023.
Ranking de jugadores con solo partidos anteriores: valor ofensivo (goles, asistencias, tiros a puerta, con decaimiento) y regularidad (titularidades en los últimos 10).

## Tamaño del efecto (probabilidad de ganar del equipo)

| Situación | n | Gana real | Mercado cierre | Modelo | Real − mercado | Real − modelo |
|---|---|---|---|---|---|---|
| Top 3 completos | 12,870 | 39.0% | 38.7% | 38.1% | +0.3 | +0.9 |
| Faltan 2 del top 3 | 11,454 | 35.3% | 36.1% | 36.4% | −0.8 | −1.1 |
| Faltan los 3 | 2,080 | 32.5% | 34.3% | 36.1% | −1.8 | −3.6 |
| 2+ del top 3 fuera de la lista (lesión o sanción) | 3,967 | 33.0% | 34.7% | 36.1% | −1.7 | −3.1 |
| 2+ del top 3 en la banca (rotación) | 4,458 | 36.3% | 36.6% | 36.4% | −0.3 | −0.1 |
| 6+ ausentes del XI habitual | 6,625 | 34.6% | 35.2% | 36.8% | −0.6 | −2.2 |
| 3+ titulares fuera de posición | 1,606 | 31.9% | 33.0% | 32.5% | −1.1 | −0.6 |
| Portero suplente | 9,769 | 35.9% | 36.2% | 37.0% | −0.3 | −1.1 |

Goles a favor: 1.44 con el top 3 completo, 1.23 sin los 3 (−15%). Goles en contra con 3+ fuera de posición: 1.50 frente a 1.36.

## ¿Agrega información? (logística con offset, z)
- Frente al modelo: diferencia de ausencias del XI habitual (propias − rival) z = −5.8, −1.1 pp por jugador; fuera de muestra mejora la log-loss 2.0/1000. Top 3 ausentes: −1.2 pp por jugador (z −2.3).
- Frente al cierre: top 3 ausentes −0.6 pp por jugador (z −2.4; fuera de muestra +0.08 a +0.28/1000). El resto (fuera de posición, defensa improvisada, portero suplente, rotación) ya está en la cuota.
- Frente a la apertura: el efecto es mayor (−0.8 pp por jugador del top 3, XI z −3.8): la línea se mueve cuando se conoce la alineación.

## Conclusión
1. Lo que pesa es la ausencia por lesión o sanción de los jugadores más productivos, no la rotación: cuando el técnico los deja en la banca, el equipo rinde lo esperado.
2. Jugar fuera de posición baja el rendimiento de verdad (de 38.5% a 31.9% de victorias), pero el mercado ya lo cobra completo.
3. El modelo no ve la alineación: pierde entre 1 y 3.6 pp en los casos con más bajas. El mercado lo corrige casi todo; solo subestima un poco (≈0.6 pp por jugador del top 3) las bajas del núcleo ofensivo.
4. Las posiciones salen de los puestos de la formación de ESPN: el cambio de sistema (laterales que juegan de carrileros) mete ruido en "fuera de posición".
