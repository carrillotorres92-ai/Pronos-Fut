---
name: futbol-predictor
description: Analiza tendencias de ligas de fútbol internacionales (Premier, LaLiga, Serie A, Bundesliga, Ligue 1, Eredivisie, Champions League, Liga MX, MLS, Saudi Pro League, Brasileirão y 30+ más) y predice resultados con un ensamble Dixon-Coles + tiros a puerta + Elo; incluye un dashboard de pronósticos que se actualiza a diario. Úsala cuando el usuario pida tendencias, forma, estadísticas de liga o equipo, comparar ligas, pronósticos, probabilidades 1X2, más/menos goles, ambos marcan, marcadores probables, tiros a puerta, córners, resultado al descanso, goles por mitad o evaluar cuotas.
---

# Futbol Predictor

Analiza tendencias y predice partidos de fútbol con datos históricos gratuitos de
football-data.co.uk (resultados, cuotas y, en ligas principales, tiros, córners y
descanso) y ESPN (tiros, córners y minutos de gol para Liga MX, MLS, Brasil y demás
ligas "extra"), con modelos estadísticos validados. Todos los scripts están en
`scripts/` (relativos a esta carpeta) y requieren Python 3.10+ con `pandas`, `numpy`,
`scipy` (opcional `tabulate` para tablas Markdown). Instalar si faltan:
`pip install pandas numpy scipy tabulate`.

Los datos se guardan en `./futbol_data/` del directorio de trabajo (o en `FUTBOL_DATA_DIR`).

## Flujo de trabajo

1. **Identificar la(s) liga(s)** con el código correcto. `python scripts/fetch_data.py --list`
   o ver `references/ligas.md`. Ejemplos: Premier `E0`, LaLiga `SP1`, Serie A `I1`,
   Bundesliga `D1`, Ligue 1 `F1`, Eredivisie `N1`, Liga MX `MEX`, MLS `USA`, Brasil `BRA`,
   Argentina `ARG`, Saudi Pro League `SAU`, Champions League `UCL` (modelo conjunto
   europeo, ver `references/ligas.md`).

2. **Descargar o actualizar datos** (siempre antes de analizar si los datos tienen más de
   un par de días; los resultados se publican 1–2 veces por semana):
   ```bash
   python scripts/fetch_data.py --league E0 SP1 MEX --seasons 4 --fixtures
   ```
   3–4 temporadas es lo ideal: suficiente historial, con el decaimiento temporal dando más
   peso a lo reciente. Si la descarga falla (sin red), pedir al usuario el CSV y usar `--file`.
   En ligas extra, la primera descarga consulta ESPN día por día (~1 min para 4 temporadas;
   luego usa caché en `futbol_data/espn_cache/`). El resumen muestra la cobertura de cuotas,
   tiros a puerta, córners y descanso; si alguna es baja, esos mercados no se modelan.
   `--no-stats` omite ESPN.
   `--fixtures` descarta los partidos que ya tienen resultado (football-data a veces deja la
   jornada anterior en su lista de próximos) y completa el calendario con ESPN para los
   próximos 10 días (todas las ligas; en las principales aprende antes los nombres ESPN de
   los equipos cruzando los últimos resultados); esos partidos vienen sin cuotas. Antes de pronosticar,
   revisar que las fechas del archivo de próximos partidos sean posteriores al último
   resultado.

3. **Tendencias** (`scripts/trends.py`):
   - Una liga: evolución por temporada (goles/partido, % local/empate/visitante, over 2.5,
     BTTS, 0-0 y, con estadísticas, tiros, tiros a puerta, conversión, córners, % de goles
     en el 1T) + tabla con PPG local/visitante, forma, "momento" (PPG reciente − PPG de
     temporada), rachas + tabla de estadísticas de juego por equipo (tiros a puerta y
     córners a favor/en contra, conversión, % de paradas, goles por mitad).
   - Varias ligas: `--league E0 SP1 I1 D1 F1 MEX` agrega una comparativa entre ligas.
   - Un equipo: `--league SP1 --team "Real Madrid" --vs Barcelona` (ficha, splits, tiros y
     córners, goles por mitad, tendencia en bloques de 5 partidos, H2H). Los nombres admiten
     errores y abreviaturas.
   - Diferencia de tiros a puerta alta con pocos puntos (o al revés) suele anticipar un
     cambio de rumbo: la conversión y el % de paradas regresan a la media.

4. **Predicción** (`scripts/predict.py`):
   ```bash
   python scripts/predict.py --league E0 --home Arsenal --away Chelsea
   python scripts/predict.py --league MEX --home America --away Guadalajara --odds 1.95 3.40 4.00
   python scripts/predict.py --league SP1 --fixtures        # todos los próximos partidos
   python scripts/predict.py --league I1 --ratings          # ranking de fuerza
   python scripts/predict.py --league MEX --fixtures --resumen   # solo la tabla resumen
   ```
   Devuelve 1X2 (modelo de goles, Elo y ensamble), goles esperados, cuotas justas, doble
   oportunidad, más/menos 1.5/2.5/3.5, ambos marcan, marcadores más probables y, con
   `--odds`, la ventaja frente al mercado. Si la liga tiene estadísticas, añade:
   tiros a puerta y córners esperados (con líneas de más/menos y quién tendrá más),
   1X2 al descanso, más/menos por mitad, mitad con más goles y descanso/final.
   Los goles esperados combinan Dixon-Coles con tiros a puerta (`--alpha`, 1 = ignorar
   tiros). Los mercados de totales (más/menos, ambos marcan, córners, tiros, por mitad) son
   40% modelo + 60% frecuencia de la liga (`--w-tot`), porque el modelo puro no le ganaba
   a esa frecuencia.

5. **Validar antes de confiar** (`scripts/backtest.py --league E0`): walk-forward sin fuga de
   información; compara contra línea base y contra el mercado (en el subconjunto con
   cuotas), muestra calibración, los pesos óptimos (`w_dc`, `α`, peso de totales) y una
   tabla de mercados de totales, córners, tiros y mitades contra su línea base. Ejecutarlo
   la primera vez que se use una liga y cuando el usuario pregunte qué tan fiable es el
   modelo. Si un mercado no mejora a la línea base en una liga, decirlo claramente y
   presentar ese mercado como "frecuencia de la liga", no como pronóstico del modelo.

6. **Ajustar con contexto** (paso de juicio, no automático): los modelos solo ven
   resultados y estadísticas de partido. Antes de dar un pronóstico final, buscar en la web noticias recientes del
   partido (lesiones/suspensiones de titulares, rotaciones por copa, cambio de entrenador,
   clima, motivación, partidos de ida/vuelta) y explicar si mueven la predicción y en qué
   dirección. Ajustes manuales: moderados (pocos puntos porcentuales) y siempre explicados,
   mostrando aparte la probabilidad del modelo puro.

## Dashboard de pronósticos (actualización 11:59 y 23:59)

Ligas del dashboard desde el 26-oct-2026: Liga MX, LaLiga, Premier, Serie A, Bundesliga,
Ligue 1, Eredivisie, Primeira Liga (P1), MLS y Champions League. La Saudi Pro League (SAU)
se retiró del dashboard; sigue disponible para análisis puntuales.

El usuario tiene un dashboard en claude.ai con la próxima jornada de cada liga:
https://claude.ai/artifact/AMYQjJcJk1K522x8DbeSjP (pestañas por liga, detalle por
partido). Lo alimentan cinco archivos que genera `scripts/dashboard_export.py`
(partidos, marcadores, fiabilidad, mercados) y `scripts/evaluar_registro.py` (rendimiento):

```bash
# datos persistentes de la tarea diaria
set FUTBOL_DATA_DIR=<esta carpeta>\datos
python scripts/fetch_data.py --league MEX SP1 E0 I1 D1 F1 N1 P1 USA UCL --seasons 4 --fixtures
python scripts/backtest.py --league SP1 --json        # semanal basta (fiabilidad por liga)
python scripts/dashboard_export.py --league MEX SP1 E0 I1 D1 F1 N1 P1 UCL USA \
    --ajustes datos/ajustes.json --out datos/dashboard
```

La última pestaña, **Pronósticos**, se arma con `mercados.json` (~40 selecciones por
partido: 1X2, doble oportunidad, más/menos 1.5/2.5/3.5, ambos marcan, 1er tiempo, y
más/menos en tres líneas de tiros a puerta, córners, faltas y amarillas, cada una con su
probabilidad final, la frecuencia típica de la liga y la cuota justa):
1. **Recomendación por partido** (filtros de liga y fecha, marca "Hoy"): una selección por
   partido, elegida en `market_rows()` de `dashboard_export.py`: entre las que tienen de
   55% a 85%, la que más se aparta de la frecuencia de la liga. Córners y amarillas no
   entran (sus modelos por partido casi no mejoran la media de la liga).
2. **Arma tu lista**: el usuario elige un partido y toca cualquier selección.
3. **Mi lista**: probabilidad de acertar todas (producto; avisa si hay dos del mismo
   partido), cuota justa y, si todas son 1X2 con cuota, cuota del mercado y valor
   esperado. Se guarda en el parámetro `mi_lista` del dashboard mientras siga abierto.
Al hablar de ellas: probabilidades, no recomendaciones de apuesta; nunca sugerir montos.

**Semana anterior** (menú del dashboard, `scripts/semana_export.py` → `semana.json`): cada
partido jugado de lunes a domingo de la semana previa con el último pronóstico publicado
antes del partido frente al resultado real (ganador, goles, córners, amarillas, tiros a
puerta y anotadores; los tres más probables para anotar con ✓ si marcaron). Ilustrativo. La
tarea "Semana anterior: pronóstico vs resultado" lo actualiza cada lunes a las 00:00. Si una
semana es anterior a que el registro guardara estadísticas o jugadores, los reconstruye con
el modelo y solo datos previos al partido, y lo marca como "reconstruido".

**Día anterior** (menú del dashboard, `scripts/semana_export.py --dia` → `dia.json`, dataset
"dia"): la misma comparación solo con los partidos de ayer (fecha local de la hora de inicio
en ESPN). La tarea "dia-anterior-futbol" lo actualiza cada día cerca de la 1:00.

**Contexto del partido** (`scripts/contexto.py`): clásicos y derbis (lista fija por liga) y
"nada en juego" (tramo final sin ninguna frontera de la tabla alcanzable) ajustan amarillas
y faltas esperadas; el dashboard los muestra como etiquetas en el detalle del partido. En
goles y 1X2 ninguna variable de contexto mejoró el backtest; tabla completa en
`references/metodologia.md`.

**Jugadores** (`scripts/jugadores.py`, `jugadores.json`): en cada partido, los 4 principales
delanteros o medios de cada equipo con tiros esperados, tiros a puerta esperados,
P(1+ y 2+ tiros a puerta) y P(anota), y el portero habitual con atajadas esperadas y
P(más de 2.5 / 3.5). Todo "si es titular", con la probabilidad estimada de que lo sea y la
marca "duda" si no jugó el partido anterior. Al presentarlos, decir siempre "si es titular".
Validación y fórmulas en `references/metodologia.md`.

**Evaluación de pronósticos** (https://claude.ai/artifact/5TFD5t8atYi4emBi2Z1Bq9): dashboard
aparte sobre `evaluados.json` (lo escribe `evaluar_registro.py`: un renglón por partido ya
jugado con su último pronóstico publicado antes del partido). Muestra, con filtro por liga:
- RPS publicado frente al mercado y la línea base;
- error por día y por liga;
- calibración del favorito por rango de probabilidad;
- dónde aumenta el error (por resultado real, fuente con o sin cuotas y favorito);
- error por mercado (1X2, más/menos 2.5, ambos marcan, recomendación, estadísticas);
- los pronósticos más fallados.
La tarea programada sube el archivo en cada corrida.

**Cuaderno del analista** (https://claude.ai/artifact/T6y2G6ghdQH4sc1TDf9DoB): página aparte
donde el usuario deja notas de contexto por partido:
- campos: factor (motivación, rotación prevista, cambio de entrenador, clásico o derbi,
  condiciones, vestidor y entorno, alineación confirmada u otro), mercado (resultado, goles
  2.5, amarillas o faltas en la línea central), dirección, magnitud (+2/+4/+6 puntos),
  confianza y razón;
- se pueden escribir o corregir hasta la hora de inicio;
- flujo: la tarea programada baja las notas (`scripts/notas_analista.py`) y
  `dashboard_export.py` calcula la probabilidad "con criterio humano" (campos `hum_*` de
  partidos.json; suma por mercado con tope ±6). El dashboard la muestra aparte, en la
  tarjeta "Análisis del analista": nunca reemplaza la probabilidad publicada ni se mezcla
  con las cuotas;
- registro y evaluación: cada versión de nota se guarda en `registro_analista.csv`.
  `evaluar_registro.py` la liquida con el resultado (Brier del evento señalado,
  estadístico contra analista, por factor, confianza y mercado) y escribe `analista.json`,
  que el cuaderno muestra como historial;
- criterio: a las ~100 notas, el factor que mejore de forma estable puede volverse variable
  del modelo, y el que empeore se deja de usar.

Árbitro: en la Premier (única de las 10 ligas con árbitro en los datos) las faltas
esperadas se multiplican por el factor del árbitro designado cuando football-data ya lo
publicó (`MatchModel.predict(..., referee=)`; el detalle del partido lo muestra). Las
amarillas no se ajustan: en el backtest el efecto del árbitro no se sostenía
(`references/metodologia.md`, sección Árbitro).

`dashboard_export.py` toma de cada liga, dentro de los próximos 14 días, el próximo partido
de cada equipo (entra si es el siguiente para los dos). Fecha y hora son las de ESPN en la
zona horaria local del equipo donde corre: football-data fecha con el día del Reino Unido,
y un partido nocturno de América aparecía un día después. Los partidos que ESPN ya da
como empezados se retiran (`espn.apply_kickoffs`). Además, guarda en `registro_pronosticos.csv` el 1X2,
la recomendación y los totales esperados de cada partido; `evaluar_registro.py` los
liquida con el resultado (rendimiento real, acierto de las recomendaciones y error medio
de tiros, córners, faltas y amarillas). `datos/ajustes.json` guarda los ajustes por
noticias (formato en el docstring del script). La página del dashboard está en
`dashboard/index.html`; la tarea programada "Pronósticos de fútbol (11:59 y 23:59)" sube
los archivos nuevos dos veces al día.

## Cómo presentar resultados

- Empezar con la conclusión: favorito, probabilidad, marcador más probable, y mercado de
  goles más claro. Luego la tabla de probabilidades y 2–4 tendencias que la respaldan.
- **Todo pronóstico incluye siempre, para cada partido:**
  1. **Tres escenarios de marcador, de menos a más probable**: uno por resultado (gana
     local / empate / gana visitante), con la probabilidad del resultado y el marcador más
     probable dentro de él (p. ej. "Visita 1-2 (22%) → Empate 1-1 (23%) → Local 2-1 (56%)").
  2. **Goles totales estimados**: total esperado y probabilidad de 0–1, 2–3 y 4+ goles.
  3. **Para cada equipo (local–visitante, y el total)**: goles esperados, goles en el 1er
     y el 2º tiempo, tiros a puerta, córners, faltas cometidas y tarjetas amarillas.
  `predict.py` imprime primero un "Resumen" con dos tablas (Resultado y Estadísticas
  esperadas) con exactamente esos datos: reproducirlas (o equivalentes) en la respuesta,
  también al pronosticar una jornada completa. Usar un decimal (p. ej. "Faltas 10.8–8.9
  (19.7)"). Si la liga no tiene alguna estadística en los datos, decirlo explícitamente en
  vez de omitir la columna en silencio.
- Aclarar que son cantidades esperadas (promedios), no una predicción exacta: un partido
  con 9.5 córners esperados termina con frecuencia entre 6 y 13. Para líneas concretas
  (más de 9.5 córners, etc.) usar las probabilidades del detalle de cada partido.
- Hablar en probabilidades, nunca en certezas. Un 60% de victoria pierde 4 de cada 10 veces.
- El marcador exacto más probable rara vez supera el 12–13%; decirlo si lo piden.
- Si `--odds` muestra "posible valor", explicar que el mercado de cierre suele ser mejor que
  cualquier modelo público y que la diferencia probablemente refleja información que el
  modelo no tiene. No animar a apostar ni sugerir montos; si el usuario apuesta, recordar
  juego responsable.
- Equipos ascendidos o con <10 partidos en los datos: advertir mayor incertidumbre.
- Córners, tiros, faltas, amarillas y mercados por mitad: el modelo aporta poco sobre la
  frecuencia de la liga (en backtests, entre −0.3% y +4% de log loss; las faltas son la
  excepción: +6% en LaLiga, +3% en Premier, por el estilo de cada equipo). Presentarlos como "ligeramente
  ajustados por equipo", nunca como señales fuertes. El 1X2 al descanso es el que más mejora.

## Modelo y mercado: cómo se combina (decisión basada en backtests, oct-2026)

- **Cuando hay cuotas, el mercado es más preciso que el modelo.** En 5 de 6 ligas
  probadas, el RPS mejora al darle más peso a las cuotas (óptimo 0.7–1.0), y una
  simulación sin dinero apostando 1 unidad cuando el modelo ve valor esperado ≥ 5% pierde
  entre 7% y 35% por unidad. Por eso `dashboard_export.py` publica como probabilidad final
  **80% mercado + 20% modelo** cuando el partido tiene cuotas, y no suma ajustes por
  noticias encima (las cuotas ya las incorporan).
- **Sin cuotas** (Champions, partidos sin línea publicada) la final es
  el modelo, con los ajustes por noticias.
- Las **estadísticas** (goles esperados por mitad, tiros, córners, faltas, amarillas) y los
  escenarios de marcador siguen saliendo del modelo: ahí no hay mercado y es donde aporta.
- Al hablar de "valor" frente a cuotas: los backtests muestran que la gran mayoría de las
  diferencias modelo-mercado son error del modelo. Nunca presentar esas diferencias como
  oportunidades.

## Registro de pronósticos y rendimiento real

`dashboard_export.py` añade cada pronóstico publicado a `datos/registro_pronosticos.csv`
(fecha, versión del modelo, probabilidades del modelo y finales, cuotas si las hay). Con
`python scripts/evaluar_registro.py` se evalúan contra los resultados: solo cuentan
pronósticos guardados antes del partido, así que es el rendimiento real (más honesto que
el backtest). Escribe `datos/dashboard/rendimiento.json`, que el dashboard muestra.

## Qué considera el modelo y qué no (responder así si lo preguntan)

- **Rivales**: la fuerza de cada equipo sale de *todos* sus partidos contra todos los
  rivales (últimas 3–4 temporadas, con más peso a lo reciente: vida media ≈ 1 año), y el
  pronóstico X vs Y cruza el ataque de X con la defensa de Y (y viceversa). El historial
  directo X vs Y **no** entra al modelo: son pocos partidos, con plantillas distintas, y
  añade ruido. `trends.py --team X --vs Y` lo muestra solo como contexto.
- **Alineaciones**: no hay datos por jugador. El modelo ve al equipo como un todo; las
  bajas y rotaciones se incorporan en el paso 6 (noticias), con ajustes manuales moderados.
- **Director técnico / estrategia**: no es una variable explícita. Su estilo aparece de
  forma indirecta en las estadísticas recientes (tiros, córners, faltas, reparto de goles
  por mitad). Un cambio de entrenador reciente no se detecta solo: buscarlo en noticias y
  advertir que los partidos anteriores al cambio pesan menos de lo que el modelo supone.
- **Faltas y tarjetas**: sí, a nivel equipo (faltas cometidas y recibidas, amarillas). No
  por jugador ni por árbitro (el árbitro designado casi nunca está en los datos antes del
  partido; si se conoce y es muy tarjetero o permisivo, mencionarlo como ajuste manual).
- **Cambios de plantilla entre temporadas**: no se modelan fichajes. Se amortiguan con el
  decaimiento temporal, la regresión del 25% del Elo hacia la media al cambiar de
  temporada y el arranque más bajo de los ascendidos. Tras un mercado de fichajes grande
  (o con <10 partidos de la temporada actual), advertir mayor incertidumbre.

## Limitaciones a tener presentes

- Liga MX (y otras ligas de calendario Apertura/Clausura) vienen como una "temporada" por
  año; la liguilla está incluida como partidos normales. Para liguilla y partidos de
  eliminación directa, el modelo predice 90 minutos (sin prórroga ni penales) y no
  considera el marcador global.
- Las estadísticas de ligas extra vienen de una API no oficial de ESPN: puede cambiar o
  dejar de responder (los datos en caché siguen funcionando). Sus definiciones de tiros y
  córners pueden variar entre temporadas: en Liga MX los tiros por partido suben de 24
  (2023/24) a 29 (2026/27) y los córners de 8.9 a 11.2. Puede ser real o un cambio de
  registro; el decaimiento temporal lo amortigua.
- Champions League sí (modelo conjunto europeo, `UCL`); otras copas internacionales
  (Libertadores, Concachampions, Europa League como competición a pronosticar) no: para
  esos cruces, comparar con cautela el ranking de fuerza dentro de cada liga.
- Detalles de los modelos, parámetros y cómo ajustarlos: `references/metodologia.md`.
