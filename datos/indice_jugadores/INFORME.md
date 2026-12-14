# Índice y calificación por jugador (14-dic-2026)

Scripts:
- `scripts/espn_jugador_stats.py`: descarga.
- `scripts/indice_jugadores.py`: índice, nota y pruebas.
- `scripts/indice_jugadores_comparar.py`: comparación con el modelo y la cuota, ranking, y resultados con y sin cada jugador.

Resultados en este directorio:
- `resumen.json`, `comparacion.json`
- `ranking_actual.csv`, `con_sin.csv`
- `equipos_*.csv.gz`

## 1. Fuentes para los datos que faltaban

| Fuente | Qué da | Acceso desde aquí | Uso |
|---|---|---|---|
| ESPN API core (`sports.core.api.espn.com`, estadísticas de cada jugador en cada partido) | Minutos, pases y precisión, pases que acaban en tiro, centros, balones largos, entradas ganadas, intercepciones, despejes, bloqueos, faltas, tarjetas, toques y datos de portero | Sí (host permitido, sin clave) | **Usada.** 6,843 partidos descargados (de jul-2025 a dic-2026) |
| ESPN resumen (`site.api.espn.com`) | Goles, asistencias, tiros, tiros a puerta y atajadas | Sí, ya en caché, de 2023 a 2026 y en 23 ligas | Usada en la versión básica |
| Understat | xG y xA por jugador, solo en las 5 grandes ligas | No (host no permitido) | No usada |
| FBref | Perdió las estadísticas avanzadas de Opta el 20-ene-2026; solo quedan las básicas | No | No usada |
| SofaScore, FotMob, WhoScored | Calificaciones propias y xG | No; tienen API no oficial y antibots | No usadas |
| Sportmonks, Statscore, API-Football, Football Charts | xG, calificaciones, importancia del jugador | De pago, o la clave se negó | No usadas |

Cobertura detallada de ESPN:
- Desde 2025-26 en 12 ligas: Premier, Championship, LaLiga, Serie A, Bundesliga, Ligue 1, Liga MX, Eredivisie, Portugal, Brasil, Argentina y MLS.
- Turquía, Bélgica, Grecia y Arabia solo traen minutos, sin pases ni entradas.
- Antes de 2025, casi ninguna liga trae el detalle.

## 2. Índice y nota

- **Tasas por 90 minutos.** Se calculan solo con los partidos anteriores, con decaimiento (vida media de unos 280 días).
- **Encogimiento.** Cada tasa se encoge hacia la media de su puesto con una previa de 6 partidos completos.
- **Componentes.** Cada tasa se pasa a z dentro de (liga, puesto) y se suman con pesos por puesto:
  - Delanteros: sobre todo goles, tiros a puerta y pases que acaban en tiro.
  - Medios: creación, pases, recuperaciones.
  - Defensas: entradas, intercepciones, despejes, y la diferencia de goles del equipo con el jugador en cancha (+/−).
  - Porteros: porcentaje de atajadas y goles recibidos.
- **Nota** = 6.5 + z del índice dentro de (liga, puesto, semestre), limitada entre 3 y 10. Con pocos minutos se acerca a 6.0, la nota de un suplente típico.
- **Escala.** 6.5 es un titular típico, 7.5 uno muy bueno, 8.5 o más una figura de la liga.
- **Versión básica** (23 ligas, 2023-2026): solo goles, asistencias, tiros, tiros a puerta, atajadas y +/−.

Ranking actual (`ranking_actual.csv`): 3,399 jugadores con 900 minutos o más, de 12 ligas. Arriba están Messi (9.6), Olise (9.5), Lamine Yamal (9.5), Paredes (9.4), Samuel Lino (9.4) y Kane (9.3). La media por puesto es de 6.3 a 6.4.

Limitación: el +/− pesa, y los jugadores de equipos que ganan mucho suben. Es una calificación de producción, no de talento aislado.

## 3. Prueba: ¿mejora los pronósticos tener o no a un jugador?

- **Método.** Logística con offset sobre la probabilidad de ganar de cada equipo: se ajusta en 2025-26 y se evalúa en 2026-27 (ago a dic). La mejora se mide en log-loss por cada 1,000 partidos, con IC 90% por bootstrap de partidos.
- **Variables.**
  - `dh`: calidad del XI habitual propio menos la del rival, según las notas.
  - `dd`: cuánto mueve esa diferencia la alineación del día (ausencias y quién entra, ponderados por nota).
  - Conteos que el modelo ya usa: XI habitual ausente y top 3 fuera de la lista.

| Base | Conteos actuales | Notas (dh+dd) | Conteos + notas |
|---|---|---|---|
| Modelo, completo (12 ligas, 3,804 equipo-partido) | +2.91 [1.00, 4.49] | +2.07 [0.61, 3.44] | **+4.03 [1.73, 6.33]** |
| Modelo, básico (23 ligas, 5,452) | +2.50 [1.26, 3.78] | +2.00 [1.32, 2.77] | **+3.68 [2.29, 5.16]** |
| Cuota de cierre, completo (3,868) | +0.31 [0.05, 0.57] | −0.33 [−0.87, 0.23] | −0.04 [−0.67, 0.60] |
| Cuota de cierre, básico (6,036) | +0.50 [0.08, 0.96] | +0.12 [−0.28, 0.55] | +0.46 [−0.12, 1.09] |

- **En conjunto (toda la alineación).** Las notas mejoran al modelo, y suman a los conteos que ya usa: de +2.9 a +4.0 por 1,000. La mayor parte viene de `dh`, es decir, de medir mejor la calidad de la plantilla. Frente a la cuota de cierre no aportan nada: el mercado ya cobra la alineación.
- **Individual (el mejor ausente).** Separamos al mejor titular habitual que falta en dos casos: fuera de la lista (lesión o sanción) o en la banca (rotación). Ninguno de los dos supera a la cuota ni al modelo (z ≤ 2, sin mejora fuera de muestra). Por tramos de nota del ausente, la diferencia entre el resultado real y la cuota queda entre −2 y +2 puntos.
- **Goles (más de 2.5).** Las notas del ataque y la defensa de ambos equipos no mejoran la cuota de goles.
- **Con y sin cada figura** (150 jugadores con nota ≥ 7.6, `con_sin.csv`). Con la figura de titular, su equipo gana 6.5 puntos más que sin ella. Frente a lo que esperaba la cuota, la diferencia baja a 4.5 puntos. Esta cifra está inflada: las notas altas salen en parte de los partidos que el equipo ganó con ese jugador en cancha (sesgo de selección). Y con 5 a 20 partidos sin él, cada caso individual es ruido. Ejemplos: Messi 54% con él vs 38% sin él (8 partidos sin él), Lamine Yamal 87% vs 75%, Kimmich y Arda Güler al revés.

## Conclusión
1. Con ESPN core ya hay una calificación por jugador, con estadísticas detalladas en 12 ligas desde 2025-26.
2. Para el **modelo propio** (partidos sin cuota, o la parte del modelo en la mezcla) la nota sí ayuda. Sumada a los conteos que ya usamos, la mejora pasa de +2.9 a +4.0 por 1,000 partidos.
3. Frente a la **cuota de cierre** no agrega nada, ni por jugador ni en conjunto. No hay ventaja de apuesta en "falta la estrella".
4. Por jugador, el efecto de una ausencia es demasiado ruidoso para pronosticar con él solo. Su valor está en sumarlo en toda la alineación.

No se integró a la producción. Integrarlo requiere descargar a diario las estadísticas detalladas de los partidos nuevos (unas 40 peticiones por partido) y aplicar `dh + dd` en `cuotas_previas.py` junto con los conteos.
