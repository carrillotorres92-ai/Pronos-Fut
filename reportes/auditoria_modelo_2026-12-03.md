# Auditoría técnica del modelo de pronósticos

**Fecha del corte:** 3 de diciembre de 2026
**Alcance:** fútbol (23 competiciones), NBA, NFL, NHL, MLB, LMP, LMB y NCAA (varonil y femenil)
**Fuentes de datos:**
- `datos/dashboard/rendimiento.json`, `metricas.json`, `calibracion.json`, `evaluados.json` y `evaluacion_jugadores.json` (pronos-fut)
- `dashboard_datos/fiabilidad.json` y `calibracion.json` (pronos-deportes)
- `herramientas/historial_usa.json` y `historial_parlays/` (pronos)
- `datos/analistas_eval.json`

---

## 0. Resumen ejecutivo (para leer en 2 minutos)

| Pregunta | Respuesta corta |
|---|---|
| ¿Acertamos? | En fútbol, el favorito del modelo ganó **58.3 %** de 803 partidos en vivo. La «selección destacada» de cada partido acertó **69.4 %** (708 picks). |
| ¿Las probabilidades son honestas (calibración)? | **Sí, en general.** Cuando decimos 68.6 % de media, sale 69.4 %. Hay dos desajustes claros: somos **demasiado tímidos con los favoritos fuertes** (70–80 %) y **demasiado optimistas con los picks de goles y tiros**. |
| ¿Le ganamos a las casas de apuestas? | **Todavía no.** El modelo mezclado con los momios de las casas queda **casi empatado con el mercado** (RPS 0.1946 contra 0.1931 en los mismos 757 partidos). El modelo solo, sin momios, queda 4 % peor. |
| ¿Se gana dinero siguiendo los «picks de valor»? | **No.** Las apuestas donde el modelo contradice al mercado pierden **−14 %** en vivo y **−15.6 %** en el histórico. Apostar siempre al favorito queda en **−0.5 %**, prácticamente tablas. |
| ¿Dónde fallamos más? | **Liga MX** (favorito acierta solo 37 %), Premier League, Europa League, Eredivisie y Bélgica. En mercados: **goles** (55 % de acierto cuando prometíamos 66 %), tiros a puerta y faltas. |
| ¿Dónde fallamos menos? | **Ligas de Naciones (UEFA y Concacaf), Champions, Serie A, Primeira Liga, Saudí y Turquía.** En mercados: **doble oportunidad y ganador directo**. |
| ¿Otros deportes? | Igualamos al mercado en **quién gana** (NBA, NFL, NHL, MLB). En **hándicap y más/menos no tenemos ventaja**: 49–53 %, por debajo del 52.4 % que hace falta para no perder con momio −110. |
| ¿Lo más urgente? | 1) Una capa de recalibración por mercado. 2) Ajustar por liga cuánto pesa el mercado en la mezcla. 3) Dejar de publicar «valor» sin filtro. 4) Revisar a fondo Liga MX y los mercados de goles. |

---

## 1. Cómo leer este reporte (glosario corto)

- **Acierto:** porcentaje de veces que la opción más probable según el modelo fue la que pasó. Es fácil de entender, pero engaña: no distingue entre acertar con 51 % o con 90 %.
- **Brier:** error cuadrático entre la probabilidad que dimos y lo que pasó (1 si pasó, 0 si no). **Más bajo es mejor.** Decir siempre 50 % da 0.25. Un buen modelo de fútbol 1X2 anda entre 0.18 y 0.20.
- **RPS (Ranked Probability Score):** el estándar para 1X2. Premia acercarse aunque no se acierte: decir «gana local» y que haya empate castiga menos que si gana el visitante. **Más bajo es mejor.** El mercado de apuestas suele andar en 0.19–0.20.
- **Log loss:** castiga mucho las equivocaciones con mucha seguridad. Decir 95 % y fallar sale muy caro. **Más bajo es mejor.**
- **Calibración:** si decimos «70 %», ¿pasa 7 de cada 10 veces? Un modelo puede acertar poco y estar bien calibrado, o acertar mucho y estar mal calibrado. Para momios justos y parlays **lo que importa es la calibración**.
- **ROI:** ganancia o pérdida por cada peso apostado. −0.14 quiere decir que se pierden 14 centavos por peso.
- **Base:** un pronóstico «tonto» que usa solo las frecuencias históricas (cuántas veces gana el local, etc.). Sirve de piso: si no le ganamos a la base, el modelo no sirve.
- **Modelo solo vs. final:** el *modelo solo* sale de nuestras estadísticas (Elo, goles esperados, forma). El *final* lo mezcla con los momios de las casas cuando los hay.

**Sobre el tamaño de muestra.** Con 800 partidos, un porcentaje de acierto tiene un margen de ±3.4 puntos (al 95 %). Con 46 partidos, como Liga MX, el margen es de **±14 puntos**. Todo lo que diga de una liga con menos de 50 partidos es **indicio, no conclusión**.

---

## 2. Fútbol: panorama general

### 2.1 Números globales (pronósticos en vivo, 23-oct al 2-dic-2026, 803 partidos)

| Métrica | Base | Modelo solo | Final (modelo + mercado) | Mercado (casas) |
|---|---|---|---|---|
| RPS 1X2 | 0.2384 | 0.2006 | **0.1923** | 0.1931 |
| RPS solo partidos con momios (757) | — | — | 0.1946 | **0.1931** |
| Acierto del favorito | — | — | 58.3 % | — |
| Log loss 1X2 | — | — | 0.928 | — |

**Qué quiere decir:**
- Le ganamos con holgura a la base (−19 % de error). El modelo **sí aprende algo real**.
- El modelo solo queda **4 % peor que las casas**. Es normal: las casas tienen información de lesiones, alineaciones y dinero informado que nosotros no vemos.
- Al mezclarlo con el mercado quedamos **prácticamente empatados con las casas**. Eso está bien para dar probabilidades honestas, pero **no basta para ganarles**.

**Histórico (backtest, 8,555 partidos):** acierto 54.3 %, RPS 0.1968. El modelo solo queda en RPS 0.2013. Es coherente con lo que vemos en vivo, así que **no hay señales de sobreajuste**: el modelo no rinde peor fuera de la muestra con la que se construyó.

### 2.2 Acierto según qué tan claro era el favorito

| Probabilidad del favorito | Partidos | Acierto |
|---|---|---|
| Menos de 45 % | 239 | 44.8 % |
| 45–55 % | 220 | 54.1 % |
| 55–65 % | 165 | 60.6 % |
| 65 % o más | 179 | **79.3 %** |

El acierto sube con la confianza, que es lo que debe pasar. **El 30 % de los partidos (los de menos de 45 %) son casi volados**, y ahí no deberíamos publicar recomendaciones de ganador.

### 2.3 Tendencia semanal

| Semana (lunes) | Partidos | Acierto | RPS |
|---|---|---|---|
| 19-oct | 83 | 51.8 % | 0.206 |
| 26-oct | 166 | 62.7 % | 0.187 |
| 2-nov | 163 | 60.1 % | 0.191 |
| 9-nov | 52 | 73.1 % | 0.152 (fecha FIFA) |
| 16-nov | 112 | 56.2 % | 0.194 |
| 23-nov | 187 | 54.5 % | **0.204** |
| 30-nov (parcial) | 40 | 50.0 % | 0.182 |

Las **dos últimas semanas fueron más flojas**. Coinciden con la Liguilla de Liga MX, la jornada de copas (Copa del Rey con equipos de categorías bajas) y la congestión de calendario: 65 equipos tienen otro partido en los 7 días siguientes, lo que trae rotaciones. No es alarma todavía, pero hay que vigilarlo.

### 2.4 Empates

- Empates reales: **20.8 %**. Probabilidad media que les dimos: **22.8 %**.
- El empate **nunca** fue la opción más probable en ningún partido.

Es lo esperado en fútbol: el empate casi nunca es la opción individual más probable. Pero el modelo le da al empate 2 puntos más de los que salen. Es un sesgo pequeño, que se corrige con la recalibración (sección 6).

---

## 3. Calibración (¿nuestros porcentajes dicen la verdad?)

### 3.1 1X2 en vivo (todas las ligas)

| Decimos | Veces | Pasó realmente | Diagnóstico |
|---|---|---|---|
| 0–10 % (media 7.0 %) | 111 | 6.3 % | ✅ bien |
| 10–20 % (15.8 %) | 386 | 13.7 % | ⚠️ algo optimistas con los muy débiles |
| 20–30 % (25.0 %) | 880 | 23.8 % | ✅ bien |
| 30–40 % (34.5 %) | 323 | 32.5 % | ✅ bien |
| 40–50 % (44.8 %) | 279 | **50.5 %** | ⚠️ nos quedamos cortos |
| 50–60 % (55.1 %) | 181 | 55.3 % | ✅ perfecto |
| 60–70 % (64.6 %) | 126 | 66.7 % | ✅ bien |
| 70–80 % (74.8 %) | 78 | **85.9 %** | ❌ muy tímidos: los favoritos claros ganan 11 puntos más de lo que decimos |
| 80–90 % (84.2 %) | 41 | 80.5 % | ✅ bien (muestra chica) |

El histórico confirma el patrón con 8,555 partidos: en 70–80 % decimos 74.5 % y pasa 78.1 %. En el **modelo solo** el problema es más fuerte: en 60–70 % decimos 64.4 % y pasa 70.6 %; en 70–80 % decimos 74.3 % y pasa 81.6 %.

**En palabras sencillas:** el modelo «aplana» las probabilidades, es decir, es conservador con los favoritos claros. Esto pasa por la regresión a la media de los ratings y porque, en partidos desiguales, el modelo de goles tipo Poisson subestima las goleadas. **Consecuencia práctica:** el momio justo que publicamos para favoritos fuertes queda **más alto de lo debido**, así que parecen tener «valor» cuando no lo tienen.

### 3.2 Más de 2.5 goles y ambos marcan

| Mercado | Decimos | Veces | Pasó | Diagnóstico |
|---|---|---|---|---|
| Más de 2.5 | 40–50 % | 136 | 47.1 % | ✅ |
| Más de 2.5 | 50–60 % | 398 | 54.3 % | ✅ |
| Más de 2.5 | 60–70 % | 213 | **70.0 %** | ⚠️ tímidos |
| Ambos marcan | 50–60 % | 436 | 56.4 % | ✅ |
| Ambos marcan | 60–70 % | 186 | **59.1 %** | ⚠️ optimistas |

**El problema de fondo:** el Brier de estos dos mercados es **0.240 y 0.246**, apenas mejor que decir siempre 50 % (0.25). El promedio está bien calibrado: goles reales 3.06 por partido contra 2.96 esperados; más de 2.5 real 57.5 % contra 56.3 % previsto; ambos marcan 55.2 % contra 55.3 %. Pero **el modelo casi no distingue entre partidos**: casi todo cae entre 45 % y 65 %. Es poca «resolución».

### 3.3 Selección destacada (el pick principal de cada partido)

| Decimos | Picks | Pasó | Diagnóstico |
|---|---|---|---|
| 50–60 % (57.6 %) | 123 | 56.1 % | ✅ |
| 60–70 % (65.3 %) | 287 | **62.0 %** | ⚠️ optimistas por 3 pts |
| 70–80 % (74.9 %) | 245 | **82.0 %** | ✅➕ mejor de lo prometido |
| 80–90 % (82.3 %) | 53 | 81.1 % | ✅ |

**Global:** probabilidad media 68.6 % contra acierto real 69.4 %. Está **bien calibrado en el total**, pero el tramo 60–70 % se queda corto y el de 70–80 % rinde de más.

### 3.4 Otros deportes (backtest de la temporada)

| Liga | Tramo con desajuste | Decimos → pasa | Lectura |
|---|---|---|---|
| NBA | 0–20 % | 14.9 % → 7.8 % | Les damos demasiadas chances a los equipos muy débiles. |
| NFL | 60–70 % | 64.6 % → 57.9 % | Los favoritos moderados ganan menos de lo que decimos. |
| NHL | 50–60 % | 55.0 % → 50.9 % | El favorito ligero en hockey es casi un volado. |
| MLB | 30–40 % | 37.3 % → 27.2 % | Sobreestimamos a los débiles. |
| NCAA M/F | 20–30 % | 26 % → 16–19 % | Sobreestimamos a los débiles. |
| NCAA F | 80–100 % | 89.6 % → 93.8 % | Tímidos con los muy favoritos. |

Patrón común en los deportes de EE. UU.: **les damos demasiadas chances a los débiles.** Es el mismo «aplanamiento» del fútbol.

---

## 4. Dónde fallamos más y dónde menos

### 4.1 Por liga (fútbol, 1X2 en vivo, ordenado de mejor a peor por Brier)

| Liga | Partidos | Acierto favorito | Brier | Acierto destacada | ¿Mejor que el mercado? |
|---|---|---|---|---|---|
| Liga de Naciones Concacaf | 26 | 73.1 % | 0.131 | 72.7 % | No (0.146 vs 0.133) |
| Champions League | 36 | 72.2 % | 0.146 | 77.8 % | Empate (0.157 vs 0.157) |
| Liga de Naciones UEFA | 49 | 71.4 % | 0.150 | **83.7 %** | Empate |
| Saudi Pro League | 25 | 72.0 % | 0.151 | 70.0 % | **No, por mucho** (0.169 vs 0.140) |
| Superliga de Turquía | 10 | 80.0 % | 0.153 | 70.0 % | Empate |
| Primeira Liga | 27 | 63.0 % | 0.156 | 74.1 % | No (0.157 vs 0.152) |
| Serie A | 60 | 70.0 % | 0.157 | 78.0 % | Empate / un poco mejor |
| Copa del Rey | 50 | 64.0 % | 0.161 | 71.1 % | Empate (solo 28 con momios) |
| Brasileirão | 34 | 58.8 % | 0.181 | 67.6 % | No (0.206 vs 0.196) |
| LaLiga | 52 | 55.8 % | 0.183 | 76.7 % | Empate |
| Ligue 1 | 45 | 55.6 % | 0.186 | 64.9 % | No (0.204 vs 0.196) |
| Conference League | 34 | 52.9 % | 0.186 | 70.6 % | Ligeramente peor |
| Liga Profesional Argentina | 26 | 53.8 % | 0.195 | 60.0 % | No (0.167 vs 0.159) |
| MLS | 77 | 55.8 % | 0.199 | 61.7 % | Empate |
| Bundesliga | 45 | 53.3 % | 0.199 | 66.7 % | Empate |
| Eredivisie | 45 | 51.1 % | 0.204 | 58.3 % | **Sí** (0.213 vs 0.216) |
| Europa League | 36 | 55.6 % | 0.209 | 61.1 % | **Sí** (0.231 vs 0.234), y el modelo solo aún mejor: 0.213 |
| Premier League | 59 | **49.2 %** | 0.211 | 71.4 % | Empate |
| **Liga MX** | 46 | **37.0 %** | 0.216 | 63.2 % | Empate |
| Bundesliga de Austria | 6 | 50.0 % | 0.206 | 50.0 % | muestra mínima |
| Primera División de Bélgica | 9 | 44.4 % | 0.232 | 55.6 % | muestra mínima |
| Carabao Cup | 6 | 33.3 % | 0.237 | 66.7 % | muestra mínima |

**Lo más importante de esta tabla:**

1. **Liga MX es el punto más débil.** El favorito solo acertó 37 % y apostarle siempre al favorito da **−26.6 %**. Coincide con la Liguilla: series de ida y vuelta, equipos que administran el marcador global y localía que pesa distinto. El modelo trata cada partido como si fuera de liga regular.
2. **Premier League:** 49 % de acierto. Es una liga muy pareja; el RPS está en línea con el mercado, así que el problema es la liga, no tanto el modelo. Aun así, los mercados de goles fallan ahí (más de 2.5: 44 % de acierto).
3. **Saudí, Brasil, Argentina y Ligue 1:** el mercado es claramente mejor. **Ahí deberíamos darle más peso a los momios.**
4. **Europa League, Primeira y Premier:** el modelo solo queda **igual o mejor que la mezcla final**. Ahí le estamos dando **demasiado** peso al mercado.
5. **Torneos de selecciones y Champions:** es donde mejor andamos. Hay diferencias de nivel claras y los ratings Elo las capturan bien.

### 4.2 Por tipo de mercado (recomendaciones de fútbol, 708 picks)

| Tipo de pick | Picks | Acierto real | Probabilidad prometida | Diferencia | Veredicto |
|---|---|---|---|---|---|
| Doble oportunidad | 302 | **73.5 %** | 71.3 % | +2.2 | ✅ el más fiable |
| Gana directo | 257 | **72.0 %** | 67.9 % | +4.1 | ✅ rinde más de lo que promete |
| Ambos marcan | 28 | 64.3 % | 61.7 % | +2.6 | ✅ (muestra chica) |
| Sin empate (12) | 10 | 60.0 % | 73.6 % | −13.6 | ⚠️ muestra mínima |
| **Goles (más/menos)** | 60 | **55.0 %** | 66.2 % | **−11.2** | ❌ sobreestimado |
| **Tiros a puerta** | 48 | **56.2 %** | 62.0 % | −5.8 | ❌ sobreestimado |
| **Faltas** | 3 | 0 % | 58.4 % | — | ❌ muestra mínima, pero 0 de 3 |

**Error medio en estadísticas de partido** (cuántas unidades nos equivocamos en promedio):
- Tiros a puerta: 2.45
- Córners: 2.58
- Faltas: 4.22 (en **Copa del Rey: 9.1**)
- Amarillas: 1.66

Las faltas y las amarillas dependen mucho del árbitro y del contexto, que hoy no modelamos. En Copa del Rey hay equipos de 3ª y 4ª división sin datos fiables.

### 4.3 Jugadores (7,302 jugadores previstos)

| Métrica | Previsto | Real | Diagnóstico |
|---|---|---|---|
| ¿Es titular? | 76.4 % | **67.4 %** | ❌ **9 puntos de más.** No vemos las rotaciones. |
| Anota (todos) | 18.8 % | 20.4 % | ✅ ligeramente tímidos |
| Anota (delanteros) | 26.8 % | 29.1 % | ✅ |
| Tiro a puerta | 46.4 % | 46.7 % | ✅ excelente |
| Atajadas de portero | 3.29 | 3.23 | ✅ (error medio 1.63) |

**Una vez que el jugador juega, el modelo es muy bueno.** Lo que falla es **saber si va a jugar**. Esto contamina los mercados de jugador y los parlays con props.

### 4.4 Otros deportes (backtest de temporada completa)

| Liga | Juegos | Acierto ganador | Mercado | Log loss modelo / mercado | Acierto hándicap | Acierto más/menos |
|---|---|---|---|---|---|---|
| NBA | 1,570 | 68.6 % | 68.9 % | 0.577 / 0.574 | 51.3 % | 49.0 % |
| NFL | 433 | 67.0 % | 67.0 % | 0.610 / 0.610 | 50.7 % | 53.1 % |
| NHL | 1,771 | 56.1 % | 56.5 % | 0.676 / 0.675 | 66.4 %* | 50.5 % |
| MLB | 2,470 | 56.6 % | 57.2 % | 0.679 / 0.679 | 58.3 %* | 50.3 % |
| LMP | 544 | 57.9 % | — | 0.678 | — | — |
| LMB | 1,013 | 56.5 % | — | 0.680 | — | — |
| NCAA varonil | 6,528 | 71.8 % | — | 0.538 | — | — |
| NCAA femenil | 6,416 | 75.4 % | — | 0.482 | — | — |

\* En NHL y MLB, el «hándicap» es la línea de ±1.5. Un acierto alto ahí no es ventaja, porque el momio de esa línea lo descuenta.

**Lectura:**
- En **quién gana** estamos **al nivel del mercado**. Es un buen logro técnico, pero no deja ganancia.
- En **hándicap y más/menos** estamos **en volado** (49–53 %). Con momio −110 se necesita **52.4 %** para no perder. **No hay ventaja demostrable en esos mercados.**
- **Semana en vivo del 24-nov al 1-dic:** NBA 56.6 % en ganador y 52.8 % en recomendación, cuando prometíamos 64.4 % (53 juegos, una semana mala). NHL 50 % en ganador. NCAA femenil 69.3 % en recomendación, el más estable.
- La NHL arrastra un problema de datos: **la API oficial falla desde el 2-dic** («Invalid filter»). Sin resultados nuevos, sus ratings se van quedando viejos.

### 4.5 Picks de «valor» y rentabilidad

| Estrategia | Apuestas | ROI |
|---|---|---|
| Apostar siempre al favorito del modelo (en vivo) | 731 | **−0.5 %** |
| Apostar solo cuando el modelo ve «valor» (en vivo) | 410 | **−14.1 %** |
| Igual, en el histórico | 3,326 | **−15.6 %** |

**Este es el hallazgo más serio de la auditoría.** Cuando el modelo **no está de acuerdo** con las casas, **las casas suelen tener razón**. El «valor» que detectamos es, casi siempre, información que el modelo no tiene (lesiones, rotaciones, motivación). Solo en algunas ligas el valor salió positivo: Europa League +80 %, Premier +35 %, Bundesliga +30 %, LaLiga +16 % y Conference +16 %. Pero son 22–30 apuestas por liga, **sin significancia estadística**.

### 4.6 Comparación con analistas externos

| Fuente | Picks | Acierto | Brier del analista | Brier de nuestro modelo en esos partidos |
|---|---|---|---|---|
| Todas | 352 | 50.9 % | 0.238 | **0.209** |
| Sports Mole | 361 | 29.9 % | 0.228 | **0.200** |
| Sports Illustrated | 82 | 24.4 % | 0.252 | **0.208** |
| Opta Analyst | 43 | 67.4 % | 0.225 | **0.208** |

**Nuestro modelo le gana a todos los analistas medidos**, incluido Opta. Es un buen argumento para el sitio de suscripción.

### 4.7 Parlays

Solo hay **3 días** guardados en `historial_parlays/` (30-nov al 2-dic). Los de riesgo bajo salieron bien (fútbol 5/5 el 1-dic; otros deportes 4/4). **Con 3 días no se puede concluir nada.**

Recordatorio técnico: un parlay de 5 selecciones al 85 % cada una tiene **44 %** de probabilidad total, siempre que las selecciones sean independientes. Si la calibración de cada pata falla por 3 puntos, el error se multiplica: 5 patas al 82 % dan 37 %.

---

## 5. Problemas de proceso y datos detectados

1. **Ajustes por noticias sin efecto numérico.** Las 13 entradas de `ajustes.json` tienen delta [0,0,0]. Las noticias se muestran, pero **no cambian las probabilidades**, así que no podemos medir si ayudan.
2. **Cuaderno sin evaluación.** `analista.json` tiene `por_factor`, `por_confianza` y `por_mercado` vacíos.
3. **Copa del Rey:** solo 28 de 50 partidos tuvieron momios, y los equipos de categorías bajas tienen pocos datos (de ahí el error de 9.1 en faltas).
4. **NHL:** la API está caída. Hoy dependemos de completar los resultados a mano con ESPN.
5. **Una sola corrida al día (8:40).** Ahorra tokens, pero los pronósticos de la tarde salen sin alineaciones confirmadas. Eso pega directo en «¿es titular?» (−9 puntos) y en los props de jugador.
6. **Historial de parlays muy corto.** Se empezó a guardar apenas el 30-nov.

---

## 6. Qué hacer para mejorar (priorizado)

### Prioridad alta (impacto grande, esfuerzo bajo o medio)

**1. Capa de recalibración por mercado.**
- Entrenar una **regresión isotónica** (o una de Platt, si hay pocos datos) sobre el histórico de 8,555 partidos, una por mercado: 1X2, más de 2.5, ambos marcan y la selección destacada.
- Efecto esperado: sube los favoritos de 70–80 % a su valor real (~80 %), baja los picks de goles y el tramo 60–70 % de ambos marcan, y corrige el +2 puntos del empate.
- **Esto arregla directamente los momios justos y los parlays.**
- En otros deportes, hacer lo mismo: sobre todo bajar a los equipos débiles en NBA, MLB y NCAA.

**2. Peso del mercado distinto por liga.**
- Hoy la mezcla es igual para todas. Propuesta inicial, para revisar cada mes:
  - **Más peso al mercado:** Saudí, Brasileirão, Argentina, Ligue 1, Bélgica.
  - **Menos peso al mercado:** Europa League, Primeira Liga, Premier.
- Ajustar los pesos minimizando el RPS por liga, con un mínimo de 100 partidos (si hay menos, usar el peso global).

**3. Filtro de «valor».**
- Dejar de etiquetar como «valor» cualquier diferencia con el mercado.
- Exigir **ventaja ≥ 5–8 %** y que la liga tenga historial de RPS mejor o igual que el mercado.
- Medir el **CLV** (si el momio de cierre se movió hacia nuestro lado). Es el indicador más rápido para saber si tenemos ventaja real, sin esperar cientos de resultados.

**4. Mercados de goles y tiros: subir el umbral o recalibrar.**
- Mientras se recalibra, **no publicar picks de goles por debajo de 70 % de probabilidad**: hoy prometen 66 % y aciertan 55 %.
- Quitar los picks de **faltas** hasta que exista un modelo de árbitro.

### Prioridad media

**5. Contexto de eliminatoria (Liga MX y copas).**
- Agregar al modelo si es **ida o vuelta**, el **marcador global** y la regla de desempate (en Liguilla, la posición en la tabla).
- En Liguilla, el equipo que va ganando el global tiende a especular, lo que da más empates y menos goles.

**6. Probabilidad de titular más realista.**
- Bajar la probabilidad de titular cuando el equipo **tiene otro partido en 3–4 días** (hay 65 equipos en esa situación).
- Si el presupuesto de tokens lo permite, una **mini corrida 2 horas antes de los partidos estelares**, solo para actualizar alineaciones y props.

**7. Modelo de goles con más dispersión.**
- Pasar de Poisson simple a **Dixon-Coles** (corrige los marcadores 0-0, 1-0 y 1-1) o a **binomial negativa** (permite más goleadas).
- Esto atacaría el «aplanamiento» de favoritos y la poca resolución en más/menos.

**8. Otros deportes: enfocar lo publicado.**
- Seguir publicando **ganador** (estamos al nivel del mercado) y **NCAA**, donde no hay momios fáciles de conseguir y acertamos 72–75 %.
- Presentar hándicap y más/menos como **informativos**, sin etiqueta de «recomendación» ni riesgo bajo, hasta demostrar más de 53 % en una muestra de al menos 500.
- **Cambiar la fuente de la NHL a ESPN** de forma permanente.

### Prioridad de seguimiento (medición)

**9. Darle números a las noticias.** Asignar deltas pequeños (por ejemplo, −3 % al equipo con el goleador lesionado) y medir el RPS con y sin ajuste. Si no mejora en 200 partidos, dejarlas solo como texto.

**10. Llenar la evaluación del Cuaderno** (por factor, confianza y mercado), para saber qué notas ayudan.

**11. Historial de parlays.** Evaluar cada mes: acierto por nivel de riesgo contra la probabilidad prometida.

**12. Reglas de muestra mínima.** No sacar conclusiones de una liga con menos de 50 partidos. En el dashboard, mostrar el intervalo de confianza junto al acierto; por ejemplo, «Liga MX 37 % ± 14».

---

## 7. Metas para la próxima auditoría (en ~30 días)

| Indicador | Hoy | Meta |
|---|---|---|
| RPS final vs. mercado (mismos partidos) | 0.1946 vs 0.1931 | ≤ mercado |
| Desfase de calibración en 1X2 70–80 % | +11 pts | < 4 pts |
| Picks de goles: prometido vs. real | 66 % vs 55 % | diferencia < 4 pts |
| ROI de picks de «valor» | −14 % | ≥ −3 %, con CLV positivo |
| Titulares: previsto vs. real | 76 % vs 67 % | diferencia < 4 pts |
| Acierto del favorito en Liga MX | 37 % | > 48 % |
| Parlays evaluados | 3 días | 30 días con desglose por riesgo |

---

### Conclusión

El modelo es **sólido como generador de probabilidades**: le gana a la base, le gana a los analistas y está al nivel de las casas en quién gana, en fútbol y en los deportes de EE. UU. Sus debilidades son concretas y tienen arreglo conocido:
- **Aplana las probabilidades** (tímido con los favoritos fuertes, generoso con los débiles).
- **Promete de más en goles, tiros y titulares.**
- **El «valor» contra el mercado, hoy, no existe.**

Con la recalibración, los pesos por liga y el filtro de valor (puntos 1 a 4), lo esperable es mejorar la honestidad de los momios justos y de los parlays. Eso es lo que más ven los suscriptores.
