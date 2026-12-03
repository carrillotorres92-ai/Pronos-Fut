# Cómo se juega cada liga y cada equipo (3-dic-2026)

**Objetivo:** antes de crear el nivel «Alta confianza», entender qué hace distinta a cada liga que pronosticamos (ritmo, goles, pases, juego directo, centros, córners, faltas, tarjetas) y a cada equipo dentro de su liga, medidos todos con la misma vara.

**Archivos:**
- Este reporte.
- `perfil_equipos_2026-12-03.md`: una tabla por liga con los 448 equipos vigentes.
- `datos/estilo/perfil_ligas.csv` y `datos/estilo/perfil_equipos.csv`: los números completos.
- Scripts que se pueden volver a correr:
  - `scripts/estilo_descarga.py`: baja de ESPN posesión, pases, centros, balones largos, entradas e intercepciones de cada partido.
  - `scripts/estilo_ligas.py`: arma los perfiles.

## Resumen

1. **Las ligas sí son muy distintas, pero el modelo ya lo sabe.**
   - Cada liga tiene sus propias tasas de goles, córners, tiros y tarjetas, y el modelo pronostica con las de cada liga y cada equipo.
   - En el walk-forward, las opciones con 75 % o más están **calibradas en todas las ligas**: la diferencia entre lo prometido y lo real va de −1.8 a +4.5 puntos.
2. **Analizar a cada equipo por separado no mejoró los pronósticos.**
   - El sesgo del modelo con un equipo en una mitad del periodo casi no se repite en la otra (correlación de −0.09 a +0.13).
   - Corregir por equipo mejora amarillas apenas 0.08 % y empeora goles, córners y ambos marcan.
   - La razón: el modelo ya usa los promedios propios de cada equipo, y lo que sobra es azar.
3. **Hay ligas mucho más predecibles que otras**, y no son las que uno pensaría.
   - Las más predecibles: Portugal, Champions, Serie A, LaLiga y Bundesliga.
   - Las menos: Liga MX, Austria, MLS, Bélgica y Premier League.
   - En la Premier, tener el balón **no** garantiza ganar.
   - Esto sí importa para «Alta confianza» (sección 5).
4. **El perfil sirve más para elegir y explicar que para cambiar probabilidades:**
   - en qué ligas mostrar picks destacados;
   - qué mercados tienen sentido en cada una (unders en Argentina, overs en Bundesliga, Eredivisie y MLS, tarjetas en Brasil y Portugal);
   - y para dar a los suscriptores un texto de contexto del partido.

**Datos:**
- Resultados, tiros, córners, faltas y tarjetas desde jul-2023 (football-data y ESPN): de 319 partidos (Liga de Naciones de la Concacaf) a 1,884 (Argentina) por competición.
- Posesión, pases, centros y balones largos: los últimos 12 meses (dic-2025 a dic-2026), unos 6,000 partidos.
- Límites:
  - En Bélgica, Turquía, Austria y Arabia Saudita, ESPN no da centros, balones largos ni intercepciones, y los pases solo vienen en parte de los partidos.
  - En las copas (Copa del Rey, Carabao), los equipos juegan muy pocos partidos para tener perfil propio.

---

## 1. Ritmo y resultados por liga (jul-2023 a dic-2026)

Totales por partido (los dos equipos juntos).

| Liga | Partidos | Goles | +2.5 | Ambos | Local | Empate | 0-0 | Tiros | A puerta | Goles por tiro a puerta | Córners | Faltas | Amarillas |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Premier League | 1269 | 2.97 | 58 % | 58 % | 43 % | 25 % | 4.9 % | 26.3 | 9.1 | 0.33 | **10.3** | 22.1 | 4.0 |
| LaLiga | 1281 | 2.69 | 49 % | 54 % | 45 % | 26 % | 6.2 % | 24.7 | 8.6 | 0.31 | 9.6 | 25.2 | 4.6 |
| Serie A | 1270 | 2.59 | 49 % | 50 % | 41 % | 27 % | 7.7 % | 25.2 | 8.3 | 0.31 | 9.3 | 24.5 | 3.9 |
| Bundesliga | 1017 | **3.22** | **63 %** | 60 % | 43 % | 25 % | 5.4 % | 26.9 | 9.7 | 0.33 | 9.8 | 21.6 | 3.9 |
| Ligue 1 | 1026 | 2.85 | 54 % | 55 % | 44 % | 24 % | 6.9 % | 25.2 | 9.1 | 0.31 | 9.4 | 24.4 | 3.8 |
| Eredivisie | 1044 | **3.22** | 62 % | 60 % | 43 % | 26 % | 3.6 % | **27.8** | **10.0** | 0.32 | **10.3** | **20.7** | **3.0** |
| Primeira Liga | 1025 | 2.70 | 53 % | 50 % | 42 % | 25 % | 6.2 % | 23.8 | 8.3 | 0.32 | 9.6 | **27.3** | **4.9** |
| Bélgica | 1052 | 2.79 | 53 % | 54 % | 44 % | 26 % | 6.9 % | 26.6 | 9.2 | 0.30 | 10.1 | 22.3 | 3.8 |
| Turquía | 1145 | 2.82 | 54 % | 55 % | 46 % | 25 % | 7.5 % | 25.4 | 8.9 | 0.32 | 9.5 | 25.6 | 4.5 |
| Austria | 663 | 2.74 | 52 % | 53 % | 41 % | 27 % | 7.7 % | 23.1 | 7.7 | **0.36** | 9.0 | 21.0 | 4.3 |
| Liga MX | 1177 | 2.85 | 54 % | 57 % | 46 % | 25 % | 6.2 % | 25.7 | 8.7 | 0.33 | 9.5 | 22.7 | 4.5 |
| MLS | 1832 | 3.09 | 61 % | **61 %** | 46 % | 26 % | 5.9 % | 25.9 | 9.4 | 0.33 | 9.9 | 23.7 | 4.2 |
| Brasileirão | 1390 | 2.53 | 47 % | 52 % | **48 %** | 26 % | 7.1 % | 25.7 | 8.6 | 0.29 | 9.8 | 25.7 | **5.1** |
| Argentina | 1884 | **2.06** | **34 %** | **42 %** | 42 % | **32 %** | **14.2 %** | 24.0 | 7.7 | **0.27** | 8.9 | 24.3 | **5.1** |
| Saudi Pro League | 1032 | 2.97 | 56 % | 57 % | 43 % | 22 % | 6.0 % | 24.7 | 9.0 | 0.33 | 9.8 | 23.9 | 4.0 |
| Champions | 593 | 3.34 | 64 % | 57 % | 50 % | 17 % | 4.2 % | 27.1 | 10.1 | 0.33 | 9.7 | 21.8 | 3.8 |
| Europa League | 609 | 2.89 | 57 % | 54 % | 49 % | 20 % | 4.4 % | 26.0 | 9.3 | 0.31 | 9.4 | 24.2 | 4.3 |
| Conference | 519 | 2.75 | 52 % | 51 % | 49 % | 21 % | 5.8 % | 25.5 | 9.0 | 0.31 | 9.2 | 24.7 | 4.5 |
| Copa del Rey | 481 | 2.96 | 54 % | 46 % | 22 % | 24 % | 8.5 % | 20.7 | 8.3 | 0.40 | **7.5** | 19.4 | 3.8 |
| Carabao Cup | 363 | 3.01 | 55 % | 56 % | 42 % | 21 % | 2.8 % | 25.6 | 8.9 | 0.36 | 10.2 | 21.6 | 3.4 |
| Liga de Naciones UEFA | 346 | 2.65 | 52 % | 47 % | 43 % | 24 % | 9.8 % | 25.5 | 8.7 | 0.31 | 9.0 | 24.2 | 4.4 |
| Liga de Naciones Concacaf | 319 | 3.38 | 65 % | 49 % | 47 % | 14 % | 5.3 % | 25.9 | 9.7 | 0.35 | 9.2 | 26.8 | 3.9 |

Notas:
- **Copa del Rey:** el local suele ser el equipo chico, de ahí el 22 % de victorias locales.
- **Copas y Ligas de Naciones:** el bajo porcentaje de empates refleja en parte el formato (cruces desiguales en fases tempranas).

## 2. Estilo de juego por liga (últimos 12 meses)

Promedios **por equipo** y partido.

| Liga | Pases | Precisión | % balones largos | Centros | Entradas | Intercepciones | Pases por tiro | Rojas por partido | Con 55 %+ de posesión gana / pierde |
|---|---|---|---|---|---|---|---|---|---|
| Premier League | 439 | 81 % | 12.6 % | 17.8 | 16.4 | 8.6 | 38 | 0.14 | **34 % / 35 %** |
| LaLiga | 444 | 82 % | 12.9 % | 17.2 | 16.6 | 8.5 | 41 | 0.28 | 38 % / 39 % |
| Serie A | 446 | 83 % | 11.8 % | 17.1 | 15.5 | 8.2 | 40 | 0.17 | **49 % / 31 %** |
| Bundesliga | 455 | 81 % | 12.7 % | 17.8 | 15.9 | 9.3 | 37 | 0.15 | 43 % / 31 % |
| Ligue 1 | **467** | **84 %** | **11.0 %** | 17.5 | 16.6 | **9.6** | **43** | 0.19 | 43 % / 33 % |
| Eredivisie | 431 | 80 % | 14.4 % | 18.1 | 15.7 | 8.7 | **35** | 0.13 | 39 % / 32 % |
| Primeira Liga | 414 | 81 % | 13.0 % | 17.2 | 15.7 | 8.6 | 41 | 0.23 | **48 % / 28 %** |
| Bélgica* | 455 | 81 % | — | — | 17.8 | — | 35 | 0.30 | 45 % / 37 % |
| Turquía* | 425 | 82 % | — | — | 14.3 | — | 35 | 0.14 | 37 % / 46 % |
| Austria* | 430 | 80 % | — | — | 16.0 | — | 36 | 0.23 | 55 % / 20 % |
| Liga MX | 414 | 81 % | 14.0 % | 18.3 | 15.7 | 8.7 | **34** | **0.36** | 34 % / 36 % |
| MLS | 466 | **84 %** | 10.7 % | **16.3** | 14.9 | 9.2 | 41 | 0.17 | **30 % / 44 %** |
| Brasileirão | 430 | 83 % | 12.0 % | 19.2 | 15.1 | 8.8 | 36 | 0.25 | 35 % / 39 % |
| Argentina | **384** | **75 %** | **17.4 %** | **19.7** | **17.8** | **9.9** | 35 | 0.24 | 34 % / 35 % |
| Saudi Pro League* | 405 | 84 % | — | — | 15.2 | — | 36 | 0.14 | 54 % / 25 % |
| Champions | **483** | **84 %** | 10.4 % | **14.9** | 16.4 | 9.4 | 41 | 0.18 | **59 % / 31 %** |
| Europa League | 458 | 82 % | 11.7 % | 16.3 | 16.5 | 9.6 | 42 | 0.19 | 47 % / 40 % |
| Conference | 441 | 81 % | 13.0 % | 16.7 | 16.1 | 9.3 | 41 | 0.24 | 51 % / 29 % |
| Liga de Naciones UEFA | 468 | 83 % | 11.6 % | 16.3 | 14.4 | 8.8 | 43 | 0.21 | 50 % / 24 % |
| Liga de Naciones Concacaf | **376** | 79 % | 16.6 % | 15.3 | 14.6 | 8.3 | 35 | 0.27 | **66 % / 24 %** |

\* Pases y precisión en solo una parte de los partidos. ESPN no da centros, balones largos ni intercepciones en esa liga.

**Cómo leer «pases por tiro»:** pocos pases por tiro es una liga vertical, que llega rápido al arco (Liga MX, Eredivisie, Argentina, Bélgica). Muchos pases por tiro es una liga de elaboración (Ligue 1, Liga de Naciones UEFA, LaLiga, MLS).

## 3. Ficha de cada liga

Rasgos donde cada liga se separa del promedio de las ligas domésticas, con evidencia externa cuando la hay.

- **Premier League.**
  - Es la liga con más córners (10.3) y alto volumen de tiros.
  - Tener el balón no paga: con 55 %+ de posesión se gana 34 % y se pierde 35 %.
  - Es la liga grande **menos predecible** (RPS del mercado 0.206): mucha paridad y transiciones.
  - Coincide con lo que describe The Analyst: estilos parecidos entre Premier y Serie A en posesión, pero con más ida y vuelta ([The Analyst](https://theanalyst.com/articles/playing-styles-top-five-european-leagues-stats)).
- **LaLiga.**
  - Más faltas (25.2) y fueras de lugar que el promedio, y muchas rojas (0.28).
  - Juego elaborado (41 pases por tiro).
  - Muy predecible (0.194).
- **Serie A.**
  - La localía más débil de Europa (41 %) y la más clara recompensa a la posesión: 49 % de victorias con el balón.
  - Pocos goles (2.59) y muchos 0-0 (7.7 %).
  - Muy predecible (0.192).
  - Para amarillas, el modelo tiende a pasarse (ver sección 4).
- **Bundesliga.**
  - La de más goles (3.22) y más +2.5 (63 %), con muchos tiros y pocas faltas: juego abierto y de presión.
  - Coincide con la Bundesliga: más de 3 goles por partido ocho temporadas seguidas ([Bundesliga.com](https://www.bundesliga.com/en/bundesliga/news/how-germany-compares-to-europe-s-other-top-leagues-2024-25-goals-attendance-32632)).
- **Ligue 1.**
  - La que más pases da (467) y con más precisión (84 %), con la menor proporción de balones largos (11 %) y más intercepciones.
  - Pocos empates (23.5 %).
- **Eredivisie.**
  - La liga de ataque: 3.22 goles, el máximo de tiros (27.8) y de tiros a puerta (10.0), y muchos córners.
  - La que **menos tarjetas y faltas** tiene (3.0 amarillas, 20.7 faltas).
  - Vertical (35 pases por tiro).
- **Primeira Liga.**
  - La de **más faltas** (27.3), con muchas tarjetas (4.9) y pocos tiros.
  - Muy desigual (los grandes contra el resto), por eso es la liga doméstica **más predecible** (RPS 0.175).
  - El que tiene el balón gana 48 % y pierde solo 28 %.
- **Bélgica.**
  - Muchas rojas (0.30 por partido) y entradas.
  - La más pareja de Europa (desviación de puntos 0.41) y por eso poco predecible (0.203).
- **Turquía.**
  - Muchas faltas y fueras de lugar.
  - Es de las pocas ligas donde el que domina la posesión pierde más de lo que gana (37 % contra 46 %).
- **Austria.**
  - Pocos tiros (23.1) y córners, pero la mejor eficacia: 0.36 goles por tiro a puerta.
  - Poco predecible (0.215). Muestra chica en vivo.
- **Liga MX.**
  - **La de más rojas** (0.36 por partido), vertical (34 pases por tiro) y de muchos centros.
  - Muy pareja (desviación 0.38). Tener el balón no asegura ganar (34 % / 36 %).
  - Es la **menos predecible** de todas (RPS del mercado 0.221; nuestro acierto en vivo 37 %).
  - La CIES también ubica a México entre las ligas con más faltas del continente ([CIES](https://www.cies.ch/cies/news/news-detail/article/fouls-and-penalty-cards-global-analysis)).
- **MLS.**
  - Muchos pases (466) y precisión alta (84 %), pocos centros y juego poco directo.
  - Aun así, **la posesión pierde**: con 55 %+ de posesión se gana 30 % y se pierde 44 %. Domina la transición rápida.
  - La liga más pareja (0.35), con muchos goles (3.09) y «ambos anotan» (61 %).
  - Fuerte efecto de localía por viajes y altura: Colorado y Real Salt Lake hacen 1.8–1.9 puntos en casa y 0.6–0.7 fuera.
- **Brasileirão.**
  - **La mayor localía** (48 % de victorias locales), muchas tarjetas (5.1), muchos centros y la segunda peor eficacia (0.29).
  - Ejemplos de localía: Vitória hace 1.90 en casa y 0.45 fuera; São Paulo, 2.00 y 0.60.
- **Argentina.**
  - Es la más distinta de todas:
    - menos goles (2.06), solo 34 % de +2.5, 42 % de ambos anotan;
    - **32 % de empates**, 14 % de 0-0;
    - la peor precisión de pase (75 %) y la más directa (17 % de balones largos);
    - muchos centros, entradas e intercepciones, y muchas tarjetas.
  - El favorito del mercado acierta solo 43 %.
- **Saudi Pro League.**
  - Pocos empates (22 %), muy desigual (0.57) y muchos fueras de lugar.
  - La posesión gana (54 % / 25 %).
- **Champions.**
  - Máximo de pases (483) y precisión (84 %), pocos centros, muchos goles (3.34).
  - La posesión manda: 59 % de victorias con el balón.
  - Predecible (RPS del modelo 0.196); en vivo acertamos 72 %.
- **Europa League y Conference.**
  - Fuerte localía (49 %) y pocos empates.
  - La Europa League es menos predecible (0.211).
- **Liga de Naciones UEFA.**
  - Juego lento y elaborado (43 pases por tiro), pocos córners (9.0) y muchos 0-0 (9.8 %).
  - Predecible (0.178); en vivo acertamos 84 % de las recomendaciones.
- **Liga de Naciones Concacaf.**
  - Diferencias de nivel enormes: 14 % de empates, 3.38 goles y la posesión gana 66 %.
  - Pocos pases (376) y mucho balón largo.
- **Copas (Copa del Rey, Carabao).** El equipo chico casi siempre es local; hay pocos córners en la Copa del Rey y buena eficacia del favorito.

## 4. Qué tan predecible es cada liga y dónde se equivoca el modelo

| Liga | RPS del mercado (histórico) | Acierto del favorito del mercado | RPS del modelo (walk-forward) | Desigualdad | En vivo: acierto 1X2 | En vivo: recomendaciones |
|---|---|---|---|---|---|---|
| Primeira Liga | **0.175** | 56 % | 0.179 | 0.56 | 63 % (27) | 74 % |
| Serie A | 0.192 | 56 % | 0.197 | 0.49 | 70 % (60) | 78 % |
| Bundesliga | 0.192 | 55 % | 0.198 | 0.51 | 53 % (45) | 67 % |
| LaLiga | 0.194 | 55 % | 0.199 | 0.48 | 56 % (52) | 77 % |
| Brasileirão | 0.193 | 52 % | 0.203 | 0.37 | 59 % (34) | 68 % |
| Turquía | 0.188 | 58 % | 0.199 | 0.49 | 80 % (10) | 70 % |
| Eredivisie | 0.199 | 55 % | 0.198 | 0.51 | 51 % (45) | 58 % |
| Ligue 1 | 0.200 | 54 % | 0.205 | 0.45 | 56 % (45) | 65 % |
| Bélgica | 0.203 | 52 % | 0.209 | **0.41** | 44 % (9) | 56 % |
| Argentina | 0.204 | **43 %** | 0.210 | **0.31** | 54 % (26) | 60 % |
| Premier League | **0.206** | 54 % | 0.208 | 0.48 | 49 % (59) | 71 % |
| MLS | 0.212 | 49 % | 0.220 | **0.35** | 56 % (77) | 62 % |
| Austria | 0.215 | 48 % | 0.226 | 0.38 | 50 % (6) | 50 % |
| Liga MX | **0.221** | 52 % | 0.232 | **0.38** | **37 %** (46) | 63 % |
| Saudi Pro League | — | — | 0.174 | 0.57 | 72 % (25) | 70 % |
| Champions | — | — | 0.196 | — | 72 % (36) | 78 % |
| Liga de Naciones UEFA | — | — | 0.178 | — | 71 % (49) | **84 %** |
| Copa del Rey | — | — | 0.180 | — | 64 % (50) | 71 % |

«Desigualdad» es la desviación de puntos por partido entre los equipos de la liga: alto quiere decir que hay grandes muy por encima del resto.

**Patrón claro: mientras más desigual es una liga, más predecible.** Portugal, Arabia Saudita y las Ligas de Naciones tienen gigantes contra chicos. Liga MX, MLS, Argentina y Bélgica son muy parejas y ahí nadie (ni el mercado) acierta mucho. Esto es justo lo que hay que usar para «Alta confianza».

### Sesgos del modelo en mercados por liga (walk-forward sep-2024 a dic-2026)

Diferencia media entre lo real y lo previsto, en puntos de probabilidad. Positivo quiere decir que el modelo se queda corto. Solo se muestran los casos con |z| ≥ 2.

| Liga | Amarillas | Tiros a puerta | Córners | Goles |
|---|---|---|---|---|
| Serie A | **−6.3** (se pasa) | +3.9 | | |
| Austria | **−9.1** (se pasa) | | | |
| Brasileirão | −4.8 (se pasa) | | | +3.2 |
| Bundesliga | −4.6 (se pasa) | | | |
| Champions | −5.5 (se pasa) | **+6.9** | | +4.9 |
| Premier League | | **−6.2** (se pasa) | | |
| Argentina | | +6.0 | | |
| LaLiga | | +5.3 | | |
| MLS | | +4.9 | +3.9 | +4.1 |
| Liga MX | | +4.2 | | |

Estos sesgos de liga en tiros a puerta y amarillas son justo lo que corrige `recalibracion.py` desde el 15-nov, con desplazamiento global y por liga. En la Serie A, por ejemplo, ya baja las amarillas. En córners y goles las diferencias son menores y la prueba de noviembre no encontró mejora al corregirlas. En vivo se ve lo mismo: amarillas de la Serie A 0.7 por debajo de lo esperado y córners de Argentina 1.6 por encima, con muestras chicas.

## 5. Equipos: el mismo análisis para cada uno

Para cada equipo (tabla completa en `perfil_equipos_2026-12-03.md`):
- posesión, pases, precisión, balones largos y centros;
- tiros y córners a favor y en contra;
- faltas, tarjetas y goles;
- % de partidos con +2.5 y con ambos anotando;
- puntos en casa y fuera;
- una etiqueta de estilo **relativa a su propia liga**: posesión, juego directo, centros, volumen de tiro, muchos córners, físico/faltas, muchas tarjetas, recuperación, concede poco o concede mucho.

**«Bajo las mismas condiciones»** se trató de dos formas:
1. **Ajuste por rival:** se descuenta cuánto permite normalmente cada rival.
   - En ligas con calendario completo el ajuste cambia poco: 0.14 tiros por partido en promedio, 0.6 como máximo. Todos juegan contra todos.
   - Donde más pesa es en Champions, Europa League y Ligas de Naciones, con calendarios desiguales.
2. **Casa y fuera por separado.** Aquí sí hay diferencias grandes.

| Equipo | Liga | En casa | Fuera | Diferencia (puntos por partido) |
|---|---|---|---|---|
| Vitória | Brasil | 1.90 | 0.45 | +1.45 |
| São Paulo | Brasil | 2.00 | 0.60 | +1.40 |
| Colorado Rapids | MLS | 1.94 | 0.59 | +1.35 |
| Real Salt Lake | MLS | 1.83 | 0.68 | +1.15 |
| Tigres | Liga MX | 1.84 | 0.76 | +1.08 |
| Bologna | Serie A | 0.75 | 1.89 | **−1.14** (mejor fuera) |
| NEC Nijmegen | Eredivisie | 1.11 | 1.81 | −0.70 |

Ejemplos de estilo que muestran por qué la etiqueta ayuda a explicar un partido:
- **Premier:**
  - Manchester City: 62 % de posesión, 604 pases, 88 % de precisión.
  - Hull City: 33 % de posesión y 24 % de balones largos. Es el extremo directo.
  - Liverpool y Brighton: muchos centros.
  - Bournemouth: físico y de recuperación.
- **Liga MX:**
  - Guadalajara y Toluca: 59 % de posesión.
  - Querétaro: 39 % de posesión y 22.7 centros.
  - Pachuca: 45 % de posesión, muchas faltas y aun así tercero en puntos.
  - Pumas: concede 16 tiros, pero tiene la mejor eficacia (0.43 goles por tiro a puerta).
- **Posesión sin resultados:** San Diego FC (60 %, 25º en puntos en la MLS), Colorado, Elche y Strasbourg.
- **Resultados sin posesión:** Pachuca y FC Dallas.

### ¿Sirve corregir el pronóstico equipo por equipo?

Se midió el sesgo del modelo con cada equipo (lo real menos lo previsto) en goles, ambos marcan, córners, tiros a puerta y amarillas, y si se repite entre la primera y la segunda mitad del periodo (246 equipos con 15+ partidos en cada mitad).

| Mercado | Correlación entre mitades | Corregir por equipo, fuera de muestra (log loss) |
|---|---|---|
| Amarillas | +0.13 | −0.08 % (mejora mínima) |
| Tiros a puerta | +0.10 | −0.06 % |
| Córners | +0.04 | +0.01 % a +0.26 % (empeora) |
| Goles +/− | −0.09 | +0.03 % a +0.35 % (empeora) |
| Ambos marcan | −0.04 | 0 % a +0.21 % (empeora) |

**Conclusión:** casi todo lo que distingue a un equipo ya está en el modelo, porque usa los promedios de goles, córners, tiros y amarillas de cada equipo, en casa y fuera. Los sesgos extremos de un equipo son en su mayoría racha y no se repiten. Algunos ejemplos:
- en amarillas, el modelo se pasa con PSG, Atalanta, Napoli, Inter y Leipzig;
- en tiros a puerta se queda corto con Barcelona y Bayern;
- en goles se queda corto con Inter Miami.

La única señal pequeña está en amarillas y tiros a puerta. No justifica una corrección por equipo: la ganancia es del orden de 0.1 % y se arriesga sobreajuste.

## 6. Qué significa para «Alta confianza»

1. **Priorizar ligas desiguales y predecibles:** Portugal, Serie A, LaLiga, Bundesliga, Champions, Liga de Naciones UEFA y Saudí.
   - Es donde los favoritos ganan más y las probabilidades altas se cumplen.
   - En el walk-forward, las opciones con 75 %+ rinden lo prometido o más: Champions +4.5, Liga de Naciones +3.6, Serie A +3.4, LaLiga +2.2 puntos.
2. **Ser más estrictos en ligas parejas:** Liga MX, MLS, Argentina, Bélgica, Austria y Premier.
   - No significa no publicar, sino pedir más probabilidad mínima o no destacar 1X2.
   - En estas ligas conviene destacar mercados de **doble oportunidad o totales**, no ganador.
3. **Mercados que encajan con cada perfil.** Ya están en las probabilidades del modelo; sirven para elegir cuál destacar y para explicarlo:
   - **Argentina:** menos de 2.5, no anotan ambos, empate o doble oportunidad.
   - **Bundesliga, Eredivisie, MLS y Champions:** más de 1.5 y 2.5, ambos anotan.
   - **Eredivisie:** menos tarjetas. **Brasil, Portugal, Argentina y Liga MX:** más tarjetas.
   - **Premier y Eredivisie:** más córners. **Copa del Rey y Liga de Naciones UEFA:** menos córners.
4. **No cambiar probabilidades por estilo de equipo.** La prueba dice que no mejora. El estilo se usa como **texto de contexto**, por ejemplo: «Duelo posesión contra juego directo: City 62 % contra Hull 33 %».
5. **Mostrar localía extrema** en la ficha del partido: Brasil, MLS (altura y viajes) y casos como Bologna.

**Siguiente paso propuesto** (el que quedó pendiente):
- Calcular los mínimos de probabilidad por mercado y por **grupo de liga** (desiguales y parejas) con la simulación walk-forward.
- Crear el nivel «Alta confianza».
- Agregar al dashboard una tarjeta «Perfil del partido» con el estilo de ambos equipos, sacada de `perfil_equipos.csv`.

---

## Fuentes externas consultadas

- [The Analyst (Opta): estilos de juego de las cinco grandes ligas](https://theanalyst.com/articles/playing-styles-top-five-european-leagues-stats)
- [The Analyst (2024)](https://theanalyst.com/2024/10/playing-styles-top-five-european-leagues-stats)
- [The Analyst: goles, tarjetas y tiempo perdido en las cinco grandes](https://theanalyst.com/articles/top-five-league-stats-goals-cards-time-wasting)
- [Frontiers in Psychology (2019): diferencias técnicas entre las cinco grandes ligas](https://www.frontiersin.org/articles/10.3389/fpsyg.2019.02738/full)
- [PMC: versión abierta del mismo estudio](https://pmc.ncbi.nlm.nih.gov/articles/PMC6908525)
- [CIES Football Observatory: informe mensual de estilos](https://football-observatory.com/IMG/sites/mr/mr28/en/)
- [CIES: faltas y tarjetas, análisis global](https://www.cies.ch/cies/news/news-detail/article/fouls-and-penalty-cards-global-analysis)
- [CIES: tarjetas, faltas y tiempo añadido en el mundo](https://www.cies.ch/cies/news/news-detail/article/penalty-cards-fouls-and-injury-time-across-the-world)
- [CIES: qué tan agresivo es el fútbol de cada país](https://www.cies.ch/en/cies/news/news/article/how-aggressive-is-your-football-from-bolivia-to-japan/)
- [MLSsoccer.com: diferencias de estilo entre MLS y Liga MX](https://mlssoccer.com/news/how-much-different-are-mlss-and-liga-mxs-styles-play)
- [FutMexNation: Liga MX contra las cinco grandes](https://futmexnation.com/2018/08/30/how-does-liga-mx-compare-to-europes-big-5-leagues-revisiting-an-old-study/)
- [ESPN: qué liga va con tu personalidad](https://global.espn.com/football/story/_/id/37580098/premier-league-bundesliga-liga-mx-how-find-best-league-your-personality)
- [Bundesliga.com: comparación con las otras grandes ligas, 2024-25](https://www.bundesliga.com/en/bundesliga/news/how-germany-compares-to-europe-s-other-top-leagues-2024-25-goals-attendance-32632)
- [The Analyst: resumen estadístico de la Eredivisie 2022-23](https://theanalyst.com/na/2023/01/dutch-eredivisie-stats-recap-2022-23-opta/)
- [StatsBomb: informe de la Bundesliga (presión)](https://blogarchive.statsbomb.com/uploads/2022/05/StatsBomb-Bundesliga-Report-1.pdf)

Las fuentes externas usan otras temporadas y métodos. Los números de las tablas son nuestros (football-data y ESPN) y se pueden volver a generar con los scripts.
