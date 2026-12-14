# Metodología

## Datos
football-data.co.uk publica gratis resultados y cuotas de más de 35 ligas, actualizados
1–2 veces por semana. Las ligas principales europeas tienen un CSV por temporada; las
"extra" (Liga MX, MLS, Brasil, etc.) un CSV único con todas las temporadas. Para las
cuotas se toma, partido por partido, la primera fuente disponible en este orden: cierre
Pinnacle, promedio de cierre, Pinnacle, promedio, Bet365. En el 1X2 el margen se elimina con el
método de Shin (desde el 2-nov-2026; antes, normalización proporcional). También se guardan las
cuotas previas al cierre (`open_*`) y, desde el 9-nov-2026, las de más/menos 2.5 goles (`ou_o`,
`ou_u`: cierre si existe, si no previas; `ou_open_*`: previas), solo en las ligas principales.

Estadísticas de partido (tiros, tiros a puerta, córners, goles al descanso):
- Ligas principales: columnas HS/AS, HST/AST, HC/AC, HTHG/HTAG de football-data.
- Ligas extra: marcador diario de ESPN (`scripts/espn.py`). Se cruza con football-data por
  fecha (±1 día, porque ESPN agrupa por fecha de EE. UU. y football-data usa UTC), marcador
  y parecido de nombres. Luego se construye un mapa de nombres por mayoría para
  una segunda pasada. Los goles al descanso salen de los minutos de gol (≤45+ = 1T) y se
  validan contra el marcador final.
- Resultados recientes: football-data publica la jornada con 1–4 días de retraso. Para las
  ligas que ESPN cubre, `fetch_data.py` añade los resultados que ESPN ya tiene y
  football-data todavía no (`espn.recent_results`, sin cuotas). En la descarga siguiente a
  su publicación, football-data los reemplaza. Sin esto, el lunes el modelo se entrenaba
  sin la jornada del fin de semana (oct-2026: 75 partidos de 8 ligas).

## Dixon-Coles (1997)
Goles del local ~ Poisson(λ), del visitante ~ Poisson(μ):

    log λ = c + ataque_local + defensa_visitante + ventaja_local
    log μ = c + ataque_visitante + defensa_local

(ataque y defensa centrados en 0; c = nivel de la liga, sin penalizar).

con un factor τ(ρ) que corrige la dependencia en los marcadores 0-0, 1-0, 0-1 y 1-1
(los empates a pocos goles son más frecuentes de lo que predice Poisson independiente).

- **Decaimiento temporal** `xi` (por día): peso = exp(−xi · días). Por defecto 0.0019
  (vida media ≈ 1 año, equivalente al ξ = 0.0065 por media semana del artículo original).
  Subirlo (0.003–0.004) si la liga cambia mucho entre torneos (p. ej. Liga MX); bajarlo
  si hay pocos datos.
- **Ridge** 0.5: penalización L2 que acerca a la media a equipos con pocos partidos.
  Corrección oct-2026: antes la defensa no estaba centrada y no había intercepto, así que
  el ridge la empujaba hacia log 1 = 1 gol por partido. Eso subestimaba los goles
  (≈ −0.1 por partido en Liga MX) y, en conteos mayores, aún más (córners: −0.5 a −0.9).
- Se ajusta por máxima verosimilitud con gradiente analítico (L-BFGS-B).

De la matriz de marcadores (0–10 goles) salen todos los mercados: 1X2, doble
oportunidad, más/menos, ambos marcan y marcador exacto.

## Elo
- K = 20, multiplicador por diferencia de goles (1, 1.5, (11+dg)/8), ventaja local 65 pts.
- Entre temporadas cada rating regresa 25% hacia la media. Equipos nuevos (ascendidos)
  empiezan en 1450.
- La diferencia de Elo se convierte en 1X2 con un **logit ordenado** ajustado a los datos
  de la propia liga, así la tasa de empates refleja esa liga.

## Modelos con estadísticas de partido (`scripts/stat_models.py`)
- **CountStrength**: misma estructura (c + ataque + defensa + ventaja local, ridge,
  decaimiento) para cualquier conteo por lado: tiros a puerta, córners, goles del 1T y
  del 2T. Estima la sobredispersión φ = varianza/media (Pearson) y, si φ > 1.05, usa
  binomial negativa para las líneas de más/menos (los córners suelen tener φ > 1).
- **Goles con tiros a puerta**: λ = α·λ_DC + (1−α)·conversión·E[tiros a puerta], con la
  conversión (goles/tiros a puerta) de la liga ponderada por recencia. Los tiros a puerta
  son más estables que los goles (un proxy barato de xG). α = 0.3 por defecto: óptimo por
  RPS en backtests de oct-2026 (Liga MX 0.3, Premier 0.1). Con λ mezclado se arma la
  matriz Dixon-Coles con el mismo ρ.
- **Mitades**: dos CountStrength (goles 1T y 2T) dan qué fracción de sus goles esperados
  marca y recibe cada equipo en cada mitad. Esa fracción se aplica a λ y μ del partido,
  así que la suma de las mitades coincide con el total. Las mitades se tratan como
  Poisson independientes: 1X2 al descanso, más/menos por mitad, mitad con más goles y
  descanso/final.
- **Faltas y amarillas**: CountStrength sobre faltas cometidas (HF/AF de football-data;
  `foulsCommitted` de ESPN) y amarillas (HY/AY; en ESPN se cuentan los eventos "Yellow
  Card" de cada equipo). "Ataque" = lo que comete el equipo, "defensa" = lo que provoca
  en el rival. Backtest oct-2026 (log loss vs frecuencia de la liga): faltas +0.4% MEX,
  +6.4% LaLiga, +2.7% Premier; amarillas +0.8% / +1.3% / +1.3%.
- **Escenarios**: para cada resultado (1, X, 2) su probabilidad final y el marcador más
  probable dentro de él según la matriz de goles; se listan de menos a más probable.
- **Totales mezclados con la liga**: probabilidad final = 0.4·modelo + 0.6·frecuencia
  histórica de la liga (`--w-tot`), en más/menos de goles, ambos marcan, córners, tiros y
  mitades. En los backtests, el modelo puro perdía contra esa frecuencia (las diferencias
  entre equipos en totales son sobre todo ruido); la mezcla queda igual o mejor. No se
  aplica al 1X2, donde el modelo sí le gana claramente a la base.
- **Goles con las cuotas de más/menos** (9-nov-2026, `W_MARKET_OU = 0.9`): cuando el partido
  tiene cuotas de más/menos 2.5, P(más 2.5) = 0.9·mercado sin margen + 0.1·lo anterior; los
  goles esperados (λ, μ) se escalan con un mismo factor hasta que la matriz Dixon-Coles dé esa
  probabilidad, y de la matriz escalada, sin mezclar con la frecuencia de la liga, salen más
  1.5/3.5, ambos marcan, marcadores, escenarios, goles esperados y mitades. El 1X2 no cambia.
  Walk-forward de 2,967 partidos de 7 ligas europeas, peso elegido en la 1ª mitad y Brier en la
  2ª: más 2.5 −1.8% (IC −2.9% a −0.7%), más 1.5 −0.8% (−1.7% a +0.1%), más 3.5 −1.9% (−3.2% a
  −0.6%), ambos marcan −0.4% (−1.2% a +0.4%). Factor típico 1.03 (90% entre 0.91 y 1.17). Liga
  MX, MLS, Saudi y copas no tienen cuotas de goles: siguen como antes.
- **Peso de los efectos de equipo en las estadísticas** (`TEAM_WEIGHT`): el promedio
  publicado = k·modelo + (1−k)·media ponderada de la liga (como local y como visitante).
  Walk-forward de 12 meses en 9 ligas (oct-2026), error absoluto del total frente a la
  media de la liga: faltas −5.7% (k = 1), tiros a puerta −0.1%, córners +0.2% y amarillas
  +0.6% con k = 1. Con k = 0.5 los tres últimos pasan a −1.4%, −1.1% y −0.6% sin sesgo.
  Solo afecta a lo que se publica, no a los goles esperados ni al 1X2.

## Ensamble
Probabilidad final 1X2 = w·modelo de goles (DC + tiros) + (1−w)·Elo, con w = 0.65 por
defecto. `backtest.py` reporta el w, α y el peso de totales óptimos; cambiarlos con
`--w-dc`, `--alpha`, `--w-tot` solo si son estables en más de una temporada y liga.

## Resultados de referencia (backtest walk-forward, ~450 partidos, oct-2026)
| | Liga MX | Premier |
|---|---|---|
| RPS línea base / Elo / DC | 0.2287 / 0.2132 / 0.2123 | 0.2282 / 0.2079 / 0.2086 |
| RPS ensamble sin tiros → con tiros (α=0.5) | 0.2120 → 0.2112 | 0.2074 → 0.2058 |
| RPS mercado (cuotas de cierre) | 0.2039 | 0.2031 |
| 1X2 al descanso vs base (log loss) | +2.0% | +3.9% |
| Totales (goles, córners, tiros, mitades) vs base | −0.3% a +0.3% | +0.6% a +1.8% |

## Evaluación
- **RPS** (Ranked Probability Score): métrica estándar en fútbol porque respeta el orden
  local–empate–visitante. Referencias aproximadas: base ≈ 0.22–0.23; buenos modelos
  públicos ≈ 0.195–0.21; mercado de cierre ≈ 0.19–0.20 en ligas top.
- **Log loss** y **Brier**: complementarias. **Acierto** (% de favorito correcto) es la
  menos informativa; ~50–55% es normal en ligas europeas.
- **Calibración**: en cada rango de probabilidad, la frecuencia real debe parecerse a la
  probabilidad media. Desviaciones grandes indican sobre/subconfianza.

## Ideas evaluadas y descartadas (oct-2026)
- **Días de descanso / congestión de calendario**: Poisson con offset log λ del Dixon-Coles
  sobre ~10,300 partidos del conjunto europeo (ligas + copas europeas). Jugar con ≤3 días
  de descanso: +0.1% de goles (z = 0.1); rival con ≤3 días: +2.9% (z = 1.4); 4–5 días:
  −3.1% (z = −2.0), sin patrón coherente. No se incluye.
- **Más peso a la forma reciente** (ventanas de 3/5/10 partidos ≈ decaimiento más rápido):
  xi 0.0010 / 0.0019 / 0.0035 / 0.0060 en E0, SP1, I1, D1, MEX, USA. En las europeas y Liga
  MX, 0.0019 está en el óptimo o a ≤0.0004 de RPS; más recencia empeora. Excepción: MLS,
  óptimo 0.006 (RPS 0.2201 → 0.2189), que queda como valor por liga (`LEAGUE_XI`).
- **Mezcla con el mercado**: peso óptimo de las cuotas de cierre 0.7 (Premier) a 1.0 (resto).
  Se usó 0.8 hasta el 2-nov-2026; desde entonces 0.9 con cuotas previas y desmarginado de Shin
  (`W_MARKET`; 0.5 en la Saudi Pro League, `W_MARKET_LIGA`). Sin cuotas se publica el modelo
  recalibrado (p^1.2, `CALIB_SIN_CUOTAS`). Las apuestas de «valor del modelo» (≥5% sobre la
  cuota) pierden −16% en el histórico y −15% en vivo: cuando el modelo discrepa del mercado,
  suele tener razón el mercado.
- **Ajuste por alineaciones** (oct-2026, `scripts/alineaciones.py`, planteles de ESPN):
  4,208 partidos de Premier, LaLiga y Liga MX (2023–2026), todos con titulares, posiciones y
  goles, asistencias y tiros a puerta por jugador. Índices por equipo y partido, solo con
  partidos anteriores: peso ofensivo de los titulares (parte de la producción del equipo),
  regularidad de los titulares, continuidad de la defensa y portero habitual o no.
  Coeficientes estimados hasta jul-2025 (1,658 partidos), prueba ago-2025 a oct-2026
  (1,321 partidos):
  - Con los titulares reales (se conocen ~60 min antes): ningún índice significativo
    (z ≤ 1.6). RPS 0.2051 → 0.2046 (+0.23%, IC95% incluye 0). Con 80% mercado de cierre,
    0.2002 → 0.2001.
  - Con disponibilidad previa (habituales que no jugaron el partido anterior = bajas): el
    efecto existe en entrenamiento (perder el 10% de la producción ofensiva habitual ≈ −6%
    de goles, z = 2.8), pero en la prueba RPS +0.05% (IC95% incluye 0), goles por equipo
    −0.1% de log loss y más/menos 2.5 −0.2% de Brier.
  No se incluye. El modelo de equipos, con decaimiento y tiros a puerta, ya absorbe buena
  parte de las bajas largas; las cortas, y las rotaciones sin aviso, no se anticipan con el
  partido anterior. Las cuotas ya incorporan las alineaciones. Repetir la prueba cuando haya
  más temporadas: `alineaciones.py` guarda los planteles en `datos/espn_cache/<liga>/lineups`.

- **Pi-ratings** (Constantinou y Fenton, 2013; 14-dic-2026, a pedido del usuario). Calificación en línea por diferencia
  de goles, con rating de local y de visitante por equipo (c = 3), y logit ordenado ajustado con los partidos previos a
  la prueba. Unidos a los `bt_<LIGA>.csv` de las 38 competiciones (11,798 partidos de prueba; en copas con equipos de
  categoría inferior, el mismo «Categoría inferior» que el backtest). Pesos y potencia de calibración elegidos en la 1ª
  mitad de fechas, medidos en la 2ª, IC por bootstrap de semanas:
  - Solos: RPS 0.2085 con λ = 0.05–0.07 y γ = 0.9 (0.2107 con los valores del artículo, 0.035 y 0.7), contra Elo 0.2091
    y el modelo actual 0.2044. Mezclados con el modelo actual en las ligas: el peso óptimo es 0 (en ligas, +0.15% a
    +0.18% de RPS si reemplazan al Elo).
  - Copas y selecciones sin cuotas (1,421 partidos de prueba), con la calibración real (p^1.2; Champions p^1.4) y la
    potencia reelegida en la 1ª mitad: 95% goles + 5% pi, sin Elo, RPS 0.19220 → 0.19155 (−0.34%, IC −1.45% a +0.78%).
    El aporte propio de pi frente al mejor repesado sin pi es −0.29% (IC −0.46% a −0.12%): real pero chico.
  No se incluye: la mejora de lo publicado no es significativa. Repetir cuando haya más partidos de copa.
  Scripts de la prueba: scratchpad pi/pi_wf.py y pi/evalua.py de la sesión del 14-dic-2026.

## Rendimiento real: fin de semana 23–25 oct 2026 (80 partidos publicados)
- 1X2: favorito acertado 51%; RPS publicado 0.2034, mercado 0.2038 y modelo solo 0.2088
  (base 0.2333). Lo publicado iguala al mercado porque es 80% mercado.
- Sesgo local: probabilidad media publicada de victoria local 44%, real 39%. Empates 24%
  publicados, 27.5% reales. Muestra chica: vigilar en el registro antes de corregir.
- Calibración por rango del favorito: 45–55% → 37% de acierto; 55–65% → 65%; > 65% → 86%.
- Goles: 2.99 esperados, 2.84 reales (Premier 2.8 esperados, 1.9 reales). Tiros a puerta y
  faltas: correlación de 0.3 con lo real. Córners 0.05 y amarillas 0.13, peores que la media de la
  liga; el walk-forward de 12 meses lo confirmó y motivó `TEAM_WEIGHT`.
- Goles del 1T: 1.32 esperados, 1.01 reales. En 12 meses no hay sesgo (+0.02): es azar.

## Variables cualitativas de contexto (oct-2026, `scripts/contexto.py`)
Revisadas a partir de una propuesta externa de variables cualitativas. Método: pronósticos
walk-forward de 9 ligas (7,698 partidos, refit cada 28 días), efecto de cada variable con
Poisson con offset (log del esperado del modelo); coeficientes con los partidos antes de
ago-2025 y prueba en los 3,944 siguientes.

| Variable | Definición | Goles / 1X2 | Amarillas | Faltas | Decisión |
|---|---|---|---|---|---|
| Clásico o derbi | Lista fija por liga (`CLASICOS`) | −2% goles (z −0.6), RPS igual | +9.0% (z 3.6); prueba en clásicos: log loss 2.131 → 2.119 | +4.7% (z 4.4); 2.991 → 2.961 | Se usa en amarillas y faltas |
| Nada en juego | Tramo final (≤ 8 por jugar) sin ninguna frontera de la tabla alcanzable | n.s., RPS −0.02% | −14.8% (z −5.8); prueba: 2.064 → 2.037 | −6.9% (z −6.6); 3.105 → 3.037 | Se usa en amarillas y faltas |
| Decisivo | Tramo final a ≤ 3 puntos de una frontera | n.s. | n.s. | n.s. | No |
| Localía por equipo (altitud, viaje) | Residuos de local y visitante por equipo, encogidos | RPS −0.25% (solo mejora en la Bundesliga) | — | — | No |
| Eliminatoria europea (ida/vuelta, global) | Pares de partidos de copa a 5–35 días | Vuelta +13% (z 1.5), el que va arriba −18% (z −1.7); prueba +0.9% en 264 casos | — | — | No por ahora: pocos datos (190 eliminatorias); repetir al acumular más |

El efecto de "nada en juego" por liga en amarillas: SP1 −25%, D1 −20%, I1 −19%, SAU −15%,
N1 −14%, E0 −8%, F1 +2%; en faltas negativo en las 7. Ya evaluadas antes y descartadas:
bajas, titulares ausentes, rotación y continuidad (alineaciones); días de descanso y
partidos en 7 días; árbitro en amarillas. `CTX_EFFECT` (stat_models.py) aplica los
multiplicadores al total esperado de amarillas y faltas y su efecto entra completo en las
probabilidades de más/menos.

## Pronósticos por jugador (oct-2026, `scripts/jugadores.py`)
Alineaciones de ESPN de las 10 competiciones (2023–2026, `alineaciones.py`, caché
`espn_cache/<liga>/lineups2`): titulares, posición, tiros, tiros a puerta, goles,
asistencias y atajadas por jugador. El historial de cada jugador junta liga y copa europea
(los ids de ESPN son globales).

Método: los esperados del equipo (goles, tiros a puerta y tiros del modelo del partido) se
reparten según la parte de cada jugador cuando es titular, con decaimiento (vida media ≈ 230
días) y previa hacia la media de su posición (A = 30 tiros, 12 tiros a puerta, 20 goles del
equipo). P(anota) = 1 − e^(−λ), P(≥1 tiro a puerta) = 1 − e^(−E). Las atajadas esperadas del
portero = tasa de atajada de la liga × tiros a puerta esperados del rival. Principales: los
4 delanteros o medios titulares habituales (≥ 50% de los últimos 8) con más tiros a puerta
esperados; "duda" = no jugó el partido anterior del equipo.

Backtest ago-2025 a oct-2026 (Premier, LaLiga, Liga MX), condicionado a ser titular, frente
a la media de la posición con los mismos esperados del equipo:

| | Casos | Log loss | Calibración |
|---|---|---|---|
| Anota | 16,131 | +3.5% (delanteros +2.3%, medios +4.2%) | 35% previsto → 35% real; 51% → 47% |
| Tiros a puerta | 16,131 | +4.5% (Poisson) | ≥1: 35.5% previsto, 36.9% real |
| Tiros | 16,131 | +5.8% | media 1.43 vs 1.44 |
| Atajadas | 2,657 | la tasa de cada portero −0.1% frente a la de la liga: se usa la de la liga | más de 2.5: 54% vs 55% |

Titularidad: de los principales previstos fue titular el 65% (73% sin duda, 19% con duda).
`P_TITULAR` guarda esas frecuencias por regularidad y se publica como "Titular". Los mercados
por jugador entran en "Arma tu lista", no en la recomendación del día, y se evalúan con
`registro_jugadores.csv` → `evaluacion_jugadores.json`.

### Ajuste 30-nov-2026 (registro en vivo oct–nov 2026)
- **Tiros totales**: el modelo esperaba 1.75 por titular y hubo 1.89, con más dispersión que Poisson. Escala ×1.08
  (`ESCALA_TIROS`) y binomial negativa con r = 13 (`R_TIROS`), validación cruzada por semanas en 4,844 titulares:
  4+ tiros 15.5% previsto y real (antes 12.4%); log loss +1.0% (3+), +1.5% (4+), +2.3% (5+), −0.3% en 1+.
  Se publican «2 o más tiros» y «3 o más tiros» (si es titular) en Arma tu lista; el sitio los liquida con `sh`.
- **Tiros a puerta**: binomial negativa y escala no mejoran (±0.2%): siguen con Poisson.
- **Titularidad** (delanteros y medios; los porteros conservan su tabla, 80% previsto y 82% real): 62/76/85% → 53/67.5/81.5%
  por regularidad. Factores de copa sobre la nueva base: Copa del Rey 0.15, Carabao 0.55, Champions 0.89, Europa League
  0.80, Conference 0.92 (antes sin factor).
- Comparación con BookieBreaker (30-nov): ellos publican frecuencias de los últimos 10 partidos frente a la cuota de la
  casa, no un modelo; sirvió para detectar que las líneas altas de tiros salían bajas.

## Árbitro (oct-2026)
Fuente: columna `Referee` de football-data, solo en Inglaterra y Escocia, también en
`fixtures.csv` (designación 2–3 días antes). ESPN no publica árbitros, ni en el marcador
ni en el resumen. Las otras ligas no tienen fuente gratuita.

Componente de varianza de (real − esperado por el modelo de equipos), 8 temporadas:

| | DE real entre árbitros | Correlación temporada a temporada |
|---|---|---|
| Premier amarillas | 0.21 (6% del total) | 0.03 |
| Premier faltas | 0.95 (4.4%) | 0.44 |
| Escocia amarillas | 0.29 (8.2%) | 0.34 |
| Escocia faltas | 1.21 (5.2%) | 0.43 |

Walk-forward de 2 años (760 partidos de la Premier y 466 de Escocia). Factor
empírico-bayesiano (`RefereeEffect`, previa m partidos), MAE y log loss del total frente al
modelo sin árbitro:
- Faltas, m = 20: Premier +0.4% / +0.12%; Escocia +1.6% / +0.80%. **Se usa**
  (`REF_PRIOR = 20`): factores de 0.94 a 1.03 en la Premier, ±1.3 faltas por partido.
- Amarillas: entre −1.1% y +0.7% según la liga, el decaimiento (0.0019/0.006/0.015) y m.
  **No se usa.** En la Premier lo tarjetero de un árbitro no se repite de una temporada a
  otra, probablemente porque las directrices del colegio arbitral uniformizan el criterio.

## Variables que faltan, por impacto esperado
1. **Árbitro en otras ligas**: no hay fuente gratuita; su aporte esperado en faltas es
   pequeño (+0.4% a +1.6%).
2. **Alineaciones y bajas cuantificadas**: probado con planteles de ESPN en oct-2026 y
   descartado (ver "Ideas evaluadas y descartadas"). Lo que queda por probar es un valor por
   jugador más fino (xG/xA de Understat en ligas top) y bajas confirmadas por noticias en
   lugar de inferidas del partido anterior.
3. **xG real** (Understat/FBref en ligas top) en lugar del proxy de tiros a puerta.
4. **Cuotas de más/menos y ambos marcan** (football-data trae over/under 2.5): permitirían
   mezclar con el mercado también los goles, como ya se hace en el 1X2.
5. **Contexto del partido**: clásicos y derbis, eliminatorias, partidos sin nada en juego,
   y clima. Requiere etiquetado manual o una fuente nueva.

## Ideas para extender
- Añadir xG real (p. ej. Understat para ligas top) en lugar del proxy de tiros a puerta.
- Ventaja local que cambie más rápido que la fuerza de los equipos. En Liga MX 2026/27 los
  locales ganan el 38% (antes 45–49%), y el modelo sobrestima a los locales favoritos
  (57% previsto vs 50% real en el rango 50–65%).
- Ajustar `xi`, `k` y `hfa` por liga con una búsqueda en rejilla usando `backtest.py`.
- Modelo de Poisson bivariado o Skellam para hándicap asiático.
- Simulación Monte Carlo del resto de la temporada (probabilidad de título, descenso,
  clasificación a liguilla) usando la matriz de marcadores de cada partido pendiente.
