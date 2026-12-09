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
   dirección. Busca en el idioma de cada club con `references/fuentes_noticias.md` (medios y
   términos por idioma, y cómo clasificar el `estado`). Ajustes manuales: moderados (pocos puntos porcentuales) y siempre explicados,
   mostrando aparte la probabilidad del modelo puro.

## Dashboard de pronósticos (actualización 00:00, 06:00, 12:00 y 18:00)

> **Auditoría temporal P0 (2-nov-2026, `scripts/auditoria_temporal.py`; reporte en
> `C:\Users\cesar\Documents\Pronosticos Futbol\Auditoria_P0.md`).** (1) 57/435 partidos evaluados usaban una
> publicación posterior al inicio: corregido con `registro_util.previas` (evaluar solo filas con
> `fecha_prediccion < inicio`), columnas nuevas del registro `inicio`, `horizonte_min` y `datos_hasta`; el
> exportador ya no registra partidos empezados; horas históricas en `datos/auditoria/inicios.csv`. (2) El backtest
> con cuotas de cierre es 0.44% más optimista que con cuotas previas. (3) Bootstrap por semanas: las cuotas de último
> momento son robustas; la recalibración 1.2 y Saudi 50/50 no se replican → «en observación». (4) Con cuotas previas,
> el peso 1.0 del mercado supera a 0.8 en las 7 ligas europeas (−0.22%, IC −0.34%/−0.09%): pendiente de aprobación.
> (5) ajustes.json: campos `fuente`, `publicado` y `estado`; solo «confirmada» mueve la probabilidad (la tarea
> programada ya los escribe).
>
> **Shin y peso 0.9 (2-nov-2026).** `models.implied_probs` quita el margen con el método de Shin en lugar de la
> normalización proporcional: RPS −0.08% con cuotas previas (IC −0.14%/−0.02%) y menos sobreestimación de los
> resultados de <10% (potencia rindió igual). Con Shin, el peso del mercado sube de 0.8 a 0.9 (`W_MARKET`): frente a
> lo anterior, Europa −0.20% (IC −0.31%/−0.10%) y MEX+USA −0.18% (IC −0.34%/−0.03%), en la misma dirección en ambas
> mitades. El peso 1.0 rindió algo mejor en promedio (−0.29%) pero menos estable; Saudi sigue en 0.5 (en observación).

> **5-nov-2026: el Cuaderno del analista volvió** (el original se eliminó el 2-nov y no se puede restaurar; se
> recreó desde `dashboard/analista.html` en https://claude.ai/artifact/W7eK5Q7ML7uqLdczuKktYo, slug
> ebc67a56-80c5-49bf-98bb-06ebc70a5f78, con db (regla: `datos` lectura view, escritura admin) y user/profile).
> La tarea de cada 6 h vuelve a leer sus notas (paso 3) y a subirle `datos/partidos` y `datos/rendimiento` (paso 10).
> Las notas y picks del cuaderno anterior se perdieron con él. Los enlaces del dashboard («Escríbelo en el Cuaderno» y
> «Guardar mis picks», con botón «Copiar código») volvieron el 5-nov (files/index.html v40). La tarea «dia-anterior-futbol»
> vuelve a bajar los picks personales (colección data/users/me del Cuaderno nuevo, paso 2) y a liquidarlos desde el 5-nov.

> **Calibración y ROI (1-nov-2026).** `scripts/calibracion.py` escribe `calibracion.json` y `metricas.json`
> (menú «Calibración»): curvas por tramos de 10 puntos, Brier, log loss, RPS, acierto y ROI simulado (1X2 con
> cuotas reales) por origen (Histórico = `datos/backtest_dump/bt_<LIGA>.csv` de `backtest.py --dump`; En vivo =
> evaluados.json + registro), mercado y competición. Hallazgos con 9,407 partidos de backtest: Brier 1X2 0.191
> (modelo solo 0.195); ROI al favorito −2.7%, ROI de las «apuestas de valor» del modelo −10.9% (5,582
> apuestas). Calibración buena en 20–60%, pero los favoritos claros ocurren más de lo publicado (70–80% →
> 79.6% real; 80–90% → 88.8%) y los extremos bajos menos (0–10% → 4.8%). Una recalibración por potencia
> (p^a normalizado, a ≈ 1.11–1.17, entrenada en la primera mitad) no cambia nada con cuotas (RPS −0.07%, z −0.75)
> pero mejora los partidos SIN cuotas (RPS −1.1%, z −2.8; log loss z −3.1). **Aplicada desde el 1-nov-2026 solo sin
> cuotas:** `stat_models.calibrar` con `CALIB_SIN_CUOTAS = 1.2` (óptimo con los 1,189 partidos sin cuotas = 1.26;
> Saudi 1.16, Champions 1.54) sobre la final del modelo, antes del ajuste por noticias (`dashboard_export.py`).

> **Informe diario en Markdown (1-nov-2026).** `scripts/informe_md.py [--fecha AAAA-MM-DD]` escribe
> `C:\Users\cesar\Documents\Pronosticos Futbol\informes\pronosticos_<fecha>.md` con los partidos del día:
> tabla de recomendaciones, y por partido 1X2 (final, modelo, mercado), recomendación con su criterio,
> justificación estadística, factores subjetivos ya registrados (noticias de ajustes.json, notas del Cuaderno,
> medios/analistas con motivos, compromisos, importancia, clásico, pocos datos) y el listado completo de
> selecciones. No inventa contexto: solo usa lo registrado. La tarea `informe-diario-pronosticos` lo corre a las 06:45.

> **1-nov-2026: Europa League (UEL) agregada**, con el mismo método que Champions y Conference
> (`COPAS_POOL["UEL"]`, fase de liga de 8 partidos). Backtest de 419 partidos: RPS 0.2114 frente a 0.2322
> de la línea base (−9.0%).
>
> **1-nov-2026: Conference League (UECL) agregada.** Se modela como la Champions: `europa.COPAS_POOL["UECL"]`
> usa el mismo conjunto (15 ligas europeas + Champions, Europa y Conference League), con totales según la
> frecuencia de la propia Conference. Backtest (305 partidos, oct-2024 a oct-2026): RPS 0.2098 frente a
> 0.2326 de la línea base (−9.8%); sin comparación con el mercado (ESPN no guarda cuotas históricas). Muchos
> equipos vienen de ligas que no tenemos (Croacia, Serbia, Chipre, Kazajistán…) y solo tienen sus partidos
> europeos: el dashboard los marca con «pocos partidos» y ahí pesan sobre todo las cuotas de ESPN.
> Importancia (fase de liga de 6 partidos: top 8 y top 24), posiciones, escudos y compromisos la incluyen.

> **22-nov-2026: entran Superliga de Turquía (T1), Bundesliga de Austria (AUT) y Primera División de Bélgica (B1),
> y vuelven Brasileirão (BRA) y Liga Profesional Argentina (ARG)** a pedido del usuario: `LIGAS_EXCLUIDAS` quedó
> vacío y las cinco están en LABEL, JUG_LIGAS, posiciones, logos, recalibración, calibración, tarjetas e informe.
> Sin zonas en `contexto.ZONAS` ni objetivos en `importancia.OBJETIVOS` para T1, AUT, B1 y ARG (formatos con
> playoffs o tablas que no se verificaron). Respaldo de los scripts previos en datos\respaldo_tareas\scripts_22nov.
>
> **31-oct-2026 (revertido el 22-nov): Brasileirão (BRA) y Liga Profesional Argentina (ARG) quedaron fuera del modelo y del
> dashboard a pedido del usuario.** `dashboard_export.LIGAS_EXCLUIDAS` las omite aunque se pidan, y
> `evaluar_registro.py`, `semana_export.py`, `posiciones.py` y `logos.py` ya no las incluyen. Sus datos y
> su historial en los registros se conservan en `datos/` por si se reactivan.

**Escudos y diseño (30-oct-2026).** El dashboard muestra escudos de equipos desde el dataset `logos`
(`datos/dashboard/logos.json`, de `python scripts/logos.py`: escudos de ESPN a 48 px en WebP, como
data: URL, porque la página no puede cargar imágenes externas, más el color principal del club).
No lo toca la tarea programada: correrlo de nuevo solo al empezar temporada o si llega un equipo
nuevo (sin escudo se ven sus iniciales), subir el archivo como asset y actualizar `datasets/logos`.
La página tiene lista con filtros por día y orden «más claros primero», encabezado tipo marcador
y dona 1X2 interactiva; la letra usa una escala propia (`--lx-fs-*`) un paso mayor que la del tema.
Tema claro fijo «verde bosque y crema» (5-nov-2026, inspirado en un panel de RR. HH. de Dribbble): banda
verde profunda con título y pestañas que se monta sobre un fondo crema, tarjetas blancas redondeadas, etiquetas
menta y ámbar, fuente Plus Jakarta Sans. Se añadió como bloque CSS DESPUÉS del tema oscuro con acento lima
(que sigue en el archivo pero queda anulado): para volver al oscuro basta borrar el bloque «Tema claro».
Los colores se redefinen dentro de `.lx` (`--lx-*` y `--color-*`); `--lx-lime` es ahora el verde de acento.

**Navegación (5-nov-2026).** Menú principal en la banda verde: Partidos · Recomendaciones (antes «Pronósticos»:
recomendación por partido, constructor y Mi lista) · Resultados (submenú Día anterior / Semana anterior) · Posiciones ·
Calibración. En Partidos aparece el submenú de regiones (Europa, Latam, Arabia Saudita) y debajo el de ligas; cada
sección recuerda la última liga o el último submenú visto. «Qué tan fiable es el pronóstico» y «Rendimiento real de lo
publicado» son plegables (<details>), cerrados por defecto; lo que el usuario abre se recuerda en su navegador
(localStorage lx-fold-fiab / lx-fold-real). Los anclajes (#pronosticos, #dia, #semana, #posiciones, #calibracion, #<liga>)
no cambiaron.

**Celular y tableta (6-nov-2026).** En ≤640 px la lista de partidos es un carrusel horizontal (deslizar; la fecha
va como etiqueta vertical) y al tocar un partido la página baja suave al detalle; en 641–959 px la lista va en dos
columnas. En ≤959 px los botones, pestañas y selectores miden al menos ~40 px de alto, y aparece un botón flotante
«↑ Menú» al bajar más de 600 px.
Ancho en el visor de iPhone (v71): el visor de claude.ai crecía hasta lo que pedía el menú principal (`width: fit-content`, ~630 px) y recortaba la página sin dejar deslizar. En ≤959 px el menú va a `width: auto`, las tiras deslizables (pestañas, fechas, carrusel, tablas, contexto, controles) llevan `contain: inline-size` y los contenedores `min-width: 0`; en ≤640 px el menú principal se acomoda en varios renglones. Regla: nada en la página puede pedir un ancho propio mayor que la pantalla.
Ficha del partido plegable (v75): «Resultado a 90 minutos», «Tres escenarios», «Estadísticas esperadas por equipo», «Jugadores» y «Goles totales» pasan por `plegar(c)` (envuelve el contenido de la tarjeta en `<details class="lx-fold lx-fold-card">` con el h3 como resumen). Cerradas por defecto; clave `lx-fold-<id de la tarjeta>` en localStorage (si el visor lo bloquea, vuelven cerradas en cada visita). Una cerrada junto a una abierta en `.lx-grid` no se estira (`align-self: start`).
Recomendación en Día y Semana anterior (v76, 8-nov-2026): `semana_export.py` añade a cada partido `recomendacion`, `prob_recomendacion` y `recomendacion_acertada` (1/0/null), tomados de `rec_codigo`/`rec_mercado`/`rec_prob` del último pronóstico previo en registro_pronosticos.csv y liquidados con `liquidar_pick` (mismo criterio que los picks). La tarjeta muestra el renglón «Recomendación» (✓/✗, «Se cumplió»/«Falló») y el resumen la ficha «X de Y recomendaciones cumplidas» (`recomendaciones_acertadas`/`recomendaciones_evaluadas` en `resumenComparacion`).
Prioridad entre competiciones (v77, 9-nov-2026): en los partidos de copa (Copa del Rey, Carabao, Champions, Europa, Conference) `compromisos.anotar` agrega `sig_liga_local`/`sig_liga_visita` y `_dias`: el siguiente partido de LIGA de cada equipo en 7 días (ESPN; ligas por copa en `LIGAS_DE_COPA`). Se muestra como etiqueta en el detalle; **no cambia las probabilidades**: en 3,058 partidos de copa entre clubes (2023–2026, backtest sin cuotas) los equipos con liga a ≤3 días rindieron +0.07 puntos sobre lo esperado (z 1.8) y en ligas, con partido europeo a 1–4 días, +0.06 frente al modelo y +0.02 frente al mercado (n.s.). Análisis: scratchpad factores/p4_prioridad.py.
Goles con las cuotas de más/menos (9-nov-2026): `fd_common` guarda `ou_o`/`ou_u` (más/menos 2.5; ligas principales, también en fixtures) y `dashboard_export` pasa `ou_mercado` a `predict_match`. Con cuotas de goles, P(más 2.5) = 0.9·mercado + 0.1·modelo (`W_MARKET_OU`), λ y μ se escalan hasta igualarla y los mercados de goles salen de la matriz escalada sin mezclar con la liga (1X2 igual). partidos.json agrega `p_mercado_over_2_5` y `goles_factor_mercado`. Walk-forward de 2,967 partidos: más 2.5 −1.8% de Brier (IC −2.9% a −0.7%), más 3.5 −1.9%, más 1.5 −0.8%, ambos marcan −0.4%. Detalle en references/metodologia.md.
Selecciones (11-nov-2026): Liga de Naciones UEFA (`UNL`, uefa.nations) y Liga de Naciones Concacaf (`CNL`, concacaf.nations.league), región «Selecciones» del dashboard. Se modelan como las copas europeas: un conjunto con todos los partidos de selecciones de ESPN (`europa.SELECCIONES`: UNL, CNL, amistosos AMI, eliminatorias WCQE/WCQC/WCQS, Euro EUR/EURQ, Copa Oro ORO, Mundial MUN, Copa América CAM; ~2,400 partidos y 204 selecciones en 4 temporadas). Nombres en español en `dashboard_export.SELECCIONES_ES`; escudos en logos.json. Backtest: RPS −24% frente a la base en UNL (292 partidos) y −18% en CNL (183). En la UNL 2026 (104 partidos con cuotas del resumen de ESPN) el mercado gana con claridad (RPS 0.1586 frente a 0.1736 del modelo recalibrado), y entre selecciones de niveles muy distintos que casi no se cruzan el modelo falla (el Elo de clubes no separa selecciones: México 1549 ≈ Jamaica 1537; San Martín y Montserrat sobrevaloradas). Por eso, con cuotas, la probabilidad es 90% mercado. Desde el 15-nov-2026 (a pedido del usuario) los partidos de `SOLO_CON_CUOTAS` sin cuotas **también se publican**, con `solo_modelo: true` (píldora «Solo modelo · sin cuotas» y aviso en la ficha) y **sin recomendación**; pasan a «mercado» en cuanto ESPN publica la línea. Sin jugadores ni posiciones. Pendiente: un Elo propio de selecciones (K mayor, ranking FIFA como punto de partida) y la cancha neutral, que ESPN no informa en el marcador.
Nombres de ESPN en las copas (8-nov-2026): `espn._fd_namer` solo empareja un nombre desconocido con uno de football-data si comparten una palabra (y `_sim` ≥ 0.6) o si son casi idénticos (ratio ≥ 0.85), vía `_parecido_seguro`. Antes, el parecido de letras convertía rivales de categoría inferior de la Copa del Rey en equipos de liga (Alcoyano→Vallecano, Puertollano/Calvo Sotelo→Castellon, Tarancón→Tarazona, CD Pamplona y Badajoz→Badalona, Trival Valderas→Talavera) y publicaba favoritos al revés. Los emparejamientos legítimos con nombres muy distintos viven en names.json y no dependen de esta regla.

**Contexto del partido (5-nov-2026)**, en la ficha de cada partido (informativo, no cambia probabilidades):
- Movimiento del mercado: `mov_local/empate/visita` = probabilidad sin margen (Shin) de la PRIMERA publicación con
  cuotas en `registro_pronosticos.csv` (`mov_desde` = su hora) frente a `p_mercado_*` actual.
- Descanso y carga: `desc_local/visita` (días desde el último partido) y `carga14_local/visita` (partidos en los 14
  días previos), con las fechas de las alineaciones de ESPN (ligas y copas europeas de JUG_LIGAS; sin copas
  nacionales). Solo se calculan si la exportación corre con jugadores (sin `--no-jugadores`).
- Actualización: `publicado` (hora de la exportación) y `cuotas_hora` si hubo cuota de último momento.

**Menú Posiciones (30-oct-2026).** `python scripts/posiciones.py` escribe `datos/dashboard/posiciones.json`
(dataset `posiciones`): tabla oficial de ESPN de las 13 ligas con tabla (sin Copa del Rey ni Carabao),
con conferencias de MLS, zonas de Argentina y fase de liga de Champions, zonas de la tabla traducidas,
y la racha de los últimos 5 partidos en esa competición calculada con nuestros datos. Los nombres se
pasan a los del dashboard (los de Champions, por el nombre de su liga doméstica). Solo consulta.

**Siguiente partido fuera de la liga (31-oct-2026).** `scripts/compromisos.py` (lo llama
`dashboard_export.py`) agrega a cada pronóstico `sig_local`/`sig_visita` (competición, rival, sede y
fecha), `sig_*_dias` y `sig_*_tipo` ("internacional" o "copa"): el primer partido de otra competición en
los 7 días siguientes según el calendario de ESPN (Champions, Europa y Conference League, Libertadores,
Sudamericana, Concachampions, Champions de Asia y copas nacionales), limitado a las competiciones de la
región de cada liga. Se muestra como etiqueta en la lista y aviso en el detalle. **No cambia las
probabilidades:** en 14,172 partidos de liga europeos (2023–2026), los equipos con partido europeo 1–4
días después rindieron igual o algo mejor que lo que daban las cuotas (local con compromiso: gana 64.7%
real vs 62.8% mercado; visitante: 52.0% vs 49.7%; coeficiente −0.04, p = 0.24). Las cuotas ya lo
descuentan; úsalo como contexto al revisar noticias de rotaciones.

Competiciones del dashboard desde el 27-oct-2026 (15), agrupadas en menús por región:
- Europa: LaLiga, Premier, Serie A, Bundesliga, Ligue 1, Eredivisie, Primeira Liga (P1),
  Champions League (UCL), Copa del Rey (CDR) y Carabao Cup (CRB).
- Latam: Liga MX, Brasileirão (BRA), Liga Profesional Argentina (ARG) y MLS.
- Arabia Saudita: Saudi Pro League (SAU, vuelve al dashboard; sin cuotas).

Copas con conjunto propio (`europa.COPAS_POOL`): Copa del Rey = SP1 + SP2 + partidos de copa;
Carabao Cup = E0–E3 + partidos de copa. En la Copa del Rey, los equipos sin liga en los
datos (Primera RFEF y regionales) se modelan como un solo equipo, «Categoría inferior»,
estimado con sus partidos de copa; los cruces entre dos de ellos no se pronostican.
Backtest 27-oct-2026 (RPS modelo / base / mercado): BRA 0.2019 / 0.2176 / 0.1958, ARG
0.2119 / 0.2225 / 0.2067, SAU 0.1746 / 0.2341 / —, CDR 0.1792 / 0.1973 / — (199 partidos con
al menos un equipo de liga), CRB 0.2021 / 0.2429 / —.

El usuario tiene un dashboard en claude.ai con la próxima jornada de cada liga:
https://claude.ai/artifact/AMYQjJcJk1K522x8DbeSjP (pestañas por liga, detalle por
partido). Lo alimentan cinco archivos que genera `scripts/dashboard_export.py`
(partidos, marcadores, fiabilidad, mercados) y `scripts/evaluar_registro.py` (rendimiento):

```bash
# datos persistentes de la tarea diaria
set FUTBOL_DATA_DIR=<esta carpeta>\datos
python scripts/fetch_data.py --league MEX SP1 E0 I1 D1 F1 N1 P1 USA BRA ARG SAU UCL CDR CRB --seasons 4 --fixtures
python scripts/backtest.py --league SP1 --json        # semanal basta (fiabilidad por liga)
python scripts/dashboard_export.py --league MEX SP1 E0 I1 D1 F1 N1 P1 USA BRA ARG SAU UCL CDR CRB \
    --ajustes datos/ajustes.json --out datos/dashboard
```

La última pestaña, **Pronósticos**, se arma con `mercados.json` (~40 selecciones por
partido: 1X2, doble oportunidad, más/menos 1.5/2.5/3.5, ambos marcan, 1er tiempo, y
más/menos en tres líneas de tiros a puerta, córners y amarillas, cada una con su
probabilidad final, la frecuencia típica de la liga y la cuota justa). **Faltas: retiradas
del dashboard el 27-oct-2026** a pedido del usuario (no le sirven para apostar): el modelo
las sigue calculando y `registro_pronosticos.csv` guarda `fal_e` y `arbitro_faltas` para
análisis interno, pero no hay selecciones, recomendaciones, etiquetas ni notas del analista
de faltas, y `partidos.json` no las publica (`FALTAS_INTERNAS` en `dashboard_export.py`):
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
Picks personales: el dashboard no puede guardar datos, así que «Mi lista» genera un enlace
(y un código) al Cuaderno del analista, que guarda los picks en el espacio privado del
usuario (`data/users/<id>`, documentos `pick-…` con clave del partido y código de la
selección). La tarea diaria los baja y `semana_export.py --dia --picks <carpeta>` los
liquida (✓/✗; los de jugador, anulados si no fue titular) en la fila «Picks personales».

**Contexto del partido** (`scripts/contexto.py`): clásicos y derbis (lista fija por liga) y
"nada en juego" (tramo final sin ninguna frontera de la tabla alcanzable) ajustan amarillas
y faltas esperadas; el dashboard los muestra como etiquetas en el detalle del partido. En
goles y 1X2 ninguna variable de contexto mejoró el backtest; tabla completa en
`references/metodologia.md`.

**Importancia del partido por simulación** (`scripts/importancia.py`, prueba en
`scripts/probar_importancia.py`, 28-oct-2026): antes de cada fecha simula 2,000 veces lo que
falta de la fase regular (Elo + tabla real) y mide, por equipo, cuánto cambia su probabilidad
de alcanzar cada objetivo si gana frente a si pierde (título, Europa/Libertadores, descenso;
Liga MX top 6/top 10 por torneo; MLS top 7/top 9 por conferencia; Champions top 8/top 24).
Con ~10,000 partidos de 11 ligas el efecto existe (el equipo que más se juega gana algo más
y mete +1.6% goles por cada +0.1 de importancia; p < 0.001) pero fuera de muestra mejora el
RPS solo 0.1% (z −0.9) y en la Liga MX empeora; con las cuotas como base el efecto en 1X2
desaparece (p = 0.13): el mercado ya lo descuenta. **No se aplica a las probabilidades.**
El dashboard la muestra como etiqueta informativa en el detalle del partido (`imp_local`,
`imp_visita` en partidos.json; «se juega mucho/bastante/poco/casi nada» con cortes 0.25/0.10/0.02).
Argentina no está cubierta (zonas, tabla anual y promedios).
Descenso por separado (9-nov-2026): importancia solo del objetivo «salvarse», simulada en las 8 ligas con descenso (~8,900 partidos). Puntos reales − esperados: frente al mercado de cierre/apertura (15,414 equipos-partido) ningún tramo se aparta (de −0.02 a +0.02; regresión p = 0.95); frente al modelo sin cuotas (6,752) tampoco (p = 0.55). Subgrupo «se juega el descenso (>0.15) y el rival casi nada (<0.05)»: +0.06 mercado, +0.10 modelo, sin significancia e inestable (0.00 y +0.21 por mitades; Saudi 0.00). **No se aplica.** Análisis: scratchpad factores/p5_descenso*.py.

**Jugadores** (`scripts/jugadores.py`, `jugadores.json`): en cada partido, los 4 principales
delanteros o medios de cada equipo con tiros esperados, tiros a puerta esperados,
P(1+ y 2+ tiros a puerta) y P(anota), y el portero habitual con atajadas esperadas y
P(más de 2.5 / 3.5). Todo "si es titular", con la probabilidad estimada de que lo sea y la
marca "duda" si no jugó el partido anterior. Al presentarlos, decir siempre "si es titular".
Desde el 5-nov-2026 la parte de goles de cada jugador se encoge hacia lo que predicen sus propios
tiros a puerta (no hacia la media de su posición), con A_G = 40: la media de la posición
subestimaba a los goleadores. Walk-forward de 38,749 titulares: log loss de los publicados −0.87%
(IC −1.19% a −0.55%). Queda una subestimación leve en P(anota) > 50% (57% previsto, 67% real, n 150).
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

**Cuaderno del analista** (https://claude.ai/artifact/W7eK5Q7ML7uqLdczuKktYo): página aparte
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
`dashboard/index.html`; la tarea programada "Pronósticos de fútbol (cada 6 h)" sube
los archivos nuevos cuatro veces al día (00:00, 06:00, 12:00 y 18:00).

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

- **Cuotas de último momento (31-oct-2026).** Las cuotas de cierre fueron más precisas que las previas en
  7,667 partidos de las 7 ligas europeas (2023–2026): RPS −0.5% (z −3.9; Portugal −1.4%, Eredivisie −0.9%,
  Premier −0.8%). `scripts/cuotas_previas.py` refresca, para los partidos que empiezan en los próximos
  minutos, la cuota 1X2 de ESPN y la mezcla con el modelo (w_market), sin reentrenar; actualiza
  partidos.json (`cuotas_hora`, que el dashboard muestra como «Cuotas de último momento»), mercados.json y
  agrega al registro una fila `fuente = mercado-cierre`, que pasa a ser la evaluada. No toca nada si la
  actualización completa escribió partidos.json hace menos de 25 min. `--evaluar` compara en vivo la
  publicación anterior con la de último momento en los partidos ya jugados.

- **Cuando hay cuotas, el mercado es más preciso que el modelo.** En 5 de 6 ligas
  probadas, el RPS mejora al darle más peso a las cuotas (óptimo 0.7–1.0), y una
  simulación sin dinero apostando 1 unidad cuando el modelo ve valor esperado ≥ 5% pierde
  entre 7% y 35% por unidad. Por eso `dashboard_export.py` publica como probabilidad final
  **80% mercado + 20% modelo** cuando el partido tiene cuotas, y no suma ajustes por
  noticias encima (las cuotas ya las incorporan).
- **Cuotas de ESPN (desde 30-oct-2026).** Para lo que football-data no cubre (Saudi Pro League,
  Champions, Copa del Rey, Carabao Cup y cualquier partido sin cuotas) `espn.schedule` toma el
  momio 1X2 de DraftKings del marcador de ESPN o, si falta, del resumen del partido; `apply_kickoffs`
  y `fetch_data.py` lo ponen en `odds_*` de los fixtures. Las líneas salen unos 3–5 días antes del
  partido (la Copa del Rey de equipos modestos, a veces nunca). Validación ago–oct 2026: Champions
  53 partidos, RPS modelo 0.1962 → 0.1804 con 80% mercado (−8%, z −2.0); Saudi 94 partidos, modelo
  0.1704 = mitad y mitad 0.1704 < mercado solo 0.1726. Por eso `W_MARKET_LIGA = {"SAU": 0.5}`
  (`stat_models.w_market`), provisional hasta tener más partidos.
- **Bajas automáticas por jugador: no se usan (probado 30-oct-2026).** Con las alineaciones de
  ESPN (Premier, LaLiga y Liga MX, 2,979 partidos; entrenado antes de ago-2025, probado en 1,321
  después): ni "titular habitual que no jugó el partido anterior" ni "titular habitual no
  convocado al anterior" (ponderado por su parte de la producción) mejoran fuera de muestra
  (log loss −0.0014 y −0.0021 por partido; IC incluye 0). Hay efecto dentro de muestra (−0.44 en
  log goles por toda la producción ausente, z −2.4), pero el indicador es demasiado ruidoso (70%
  de los equipos tendrían "alguna baja"). Las bajas reales siguen entrando por las cuotas y, sin
  cuotas, por el ajuste manual de noticias (paso 5 de la tarea).
- **Pesos fijos frente a stacking (27-oct-2026).** `scripts/stacking.py` (con los CSV de
  `backtest.py --dump`) estimó los pesos con regresión logística multinomial y validación
  temporal en 13 ligas (~5,000 partidos evaluados). Ajustado por liga empeora el RPS
  (+0.3% de media: sobreajuste); con todas las ligas juntas mejora solo 0.1–0.2% (z ≈ −1,
  no significativo). Se mantienen los pesos fijos. Con cuotas, el ajuste común da al
  mercado peso ≈ 1.2 y al modelo ≈ 0: el modelo casi no añade información a las cuotas.
- **Sin cuotas** (Champions, partidos sin línea publicada) la final es
  el modelo, con los ajustes por noticias.
- Las **estadísticas** (goles esperados por mitad, tiros, córners, faltas, amarillas) y los
  escenarios de marcador siguen saliendo del modelo: ahí no hay mercado y es donde aporta.
- Al hablar de "valor" frente a cuotas: los backtests muestran que la gran mayoría de las
  diferencias modelo-mercado son error del modelo. Nunca presentar esas diferencias como
  oportunidades.
- **Tiros a puerta y córners** (recalibración 29-oct-2026, walk-forward de 400 días en 12
  ligas, ~5,200 partidos por estadística). Encoger a la media de la liga con k = 0.5
  (TEAM_WEIGHT) sigue siendo lo mejor: k = 0/0.25/0.75/1, media de los últimos 90 días y
  corrección de sesgo móvil no mejoran el MAE (z ≤ 1.7 o peores). El error (~2.5 tiros, ~2.7
  córners por partido) está cerca del piso de ruido de un conteo de media ~9, así que no
  esperar mucho más. Sí había un fallo de datos: ESPN pone **todas las estadísticas en 0**
  cuando no las tiene (67 partidos en Brasil, 57 en Liga MX, 30 en Europa desde jul-2025).
  `fd_common.sin_ceros_falsos` (en `load_league`) y `espn._parse_event` los tratan como
  faltantes. Mejora: MAE de tiros −3.1% en Brasil y −2.4% en Liga MX (z −3.6 en total), sesgo
  de −0.25 a −0.17; los mercados de córners/tiros de Brasil pasan de peor a igual que la
  frecuencia de la liga. El 1X2 casi no cambia. El sesgo restante (predicción algo baja) es lo
  que minimiza el MAE en conteos asimétricos; no corregirlo.

## Registro de pronósticos y rendimiento real

`dashboard_export.py` añade cada pronóstico publicado a `datos/registro_pronosticos.csv`
(fecha, versión del modelo, probabilidades del modelo y finales, cuotas si las hay). Con
`python scripts/evaluar_registro.py` se evalúan contra los resultados: solo cuentan
pronósticos guardados antes del partido, así que es el rendimiento real (más honesto que
el backtest). Escribe `datos/dashboard/rendimiento.json`, que el dashboard muestra.

## Pronósticos de medios y analistas (comparación con el modelo, desde 27-oct-2026)

Un agente recolector lee previas de medios y analistas y registra cada pick con sus motivos
clasificados en 16 categorías fijas (forma, bajas, localía, H2H, motivación, táctica, xG,
cuotas, intangibles…) y el peso relativo que el analista les da. Instrucciones completas y
formato: `analistas_recoleccion.md`.

1. `python scripts/analistas.py partidos [--dias 7]` → `datos/analistas/partidos_objetivo.json`
   (próximos partidos con los nombres del modelo; el recolector solo usa esos).
2. El agente escribe `datos/analistas/recoleccion_<fecha>_<hora>.jsonl`.
3. `python scripts/analistas.py ingest` valida, descarta partidos ya empezados, deriva el
   resultado de los picks de marcador, agrega la probabilidad que publicó el modelo para esa
   selección y añade a `datos/registro_analistas_medios.csv` (mueve el .jsonl a `procesados/`).
4. `python scripts/analistas.py evaluar` → `datos/analistas_eval.json`: acierto y Brier de
   analistas frente al modelo (si el analista no da probabilidad se usa 45/55/65% en 1X2 y
   55/65/75% en mercados de dos opciones según su confianza), quién acierta cuando no
   coinciden, RPS del consenso de analistas frente al modelo y al mercado, y por categoría:
   peso medio, acierto ponderado frente a lo esperado por el modelo y, con 150+ picks
   liquidados, una regresión logística (logit del modelo + pesos por categoría) cuyo `z`
   indica si esa categoría añade información al modelo (|z| > 2).

**Analista IA (Gemini) — DESACTIVADO el 2026-10-29 a pedido del usuario.** El script quedó como
`scripts/analista_ia.py.desactivado`; no lo uses ni lo reactives sin que el usuario lo pida. Los 8 picks
ya registrados (tipo_fuente `ia`) se conservan en el histórico. Uso original: `python scripts/analista_ia.py [--busqueda] [--horas 48]` pide a
Gemini (clave en `GEMINI_API_KEY`, modelo en `--modelo` o `GEMINI_MODEL`, def. gemini-3.5-flash; los 3.7/3.8 y
`gemini-flash-latest` se colgaban en oct-2026) resultado, más/menos 2.5, ambos marcan y marcador de cada partido de
`partidos_objetivo.json`, con probabilidad y motivos en las mismas 16 categorías. Recibe
solo datos previos de nuestros CSV (tabla, balance en casa/fuera, últimos 6, tiros a
puerta, historial directo); **nunca** las probabilidades del modelo ni las cuotas, para que
su juicio sea independiente. Escribe `recoleccion_<fecha>_gemini.jsonl` (tipo_fuente `ia`),
que `ingest` carga como cualquier otra fuente; `evaluar` lo separa en `por_fuente`/`por_tipo`.

La tarea programada `analistas-futbol` corre los pasos 1–4 cada día a las 09:00 (con
`--dias 3`; sale hacia las 09:11 por el retraso de carga).

Es un análisis interno: no se publica en el dashboard. Con pocos picks las diferencias son
ruido; no sacar conclusiones antes de unos cientos de picks liquidados.

## Qué considera el modelo y qué no (responder así si lo preguntan)

- **Rivales**: la fuerza de cada equipo sale de *todos* sus partidos contra todos los
  rivales (últimas 3–4 temporadas, con más peso a lo reciente: vida media ≈ 1 año), y el
  pronóstico X vs Y cruza el ataque de X con la defensa de Y (y viceversa). El historial
  directo X vs Y **no** entra al modelo: son pocos partidos, con plantillas distintas, y
  añade ruido. `trends.py --team X --vs Y` lo muestra solo como contexto.
- **Alineaciones**: hay datos por jugador de ESPN (alineaciones.py, jugadores.py), pero
  las bajas estimadas automáticamente no mejoraron el pronóstico (ver "Modelo y mercado"). El
  modelo ve al equipo como un todo; las bajas entran por las cuotas o por el ajuste manual de
  noticias.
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

## Auditoría del 18-nov-2026 (errores corregidos y lo que NO se recalibró)

- **Prórroga en copas**: ESPN da el marcador de 120'. `espn._parse_event` reconstruye el de 90' con los minutos de gol
  en los partidos `STATUS_FINAL_AET`/`_PEN` (los lanzamientos de la tanda no cuentan) y deja sin estadísticas esos
  partidos (son de 120'); si los goles no cuadran, el partido se descarta. Caché de ESPN v4 solo para las competiciones
  solo-ESPN (`CACHE_VER_SOLO_ESPN`); las ligas siguen en v2. Afectaba a Copa del Rey, eliminatorias europeas y torneos
  de selecciones: en la Copa salían 4% de empates reales (19% previstos) y 3.8 goles (2.5 esperados).
- **Nombres duplicados en copas**: `europa.unificar_nombres` une "Mirandés"/"Mirandes", "FC Cartagena"/"Cartagena",
  "Real Zaragoza"/"Zaragoza" (misma clave normalizada sin "real" y sin partido del club de liga a ±2 días;
  "Betis CF" no es el Betis). Antes contaban como "Categoría inferior".
- **Titularidad en copas**: `jugadores.FACTOR_TITULAR` (CDR 0.2, CRB 0.55, UEL/UCL 0.92). En ligas estaba calibrada.
- **Tiros a puerta esperados**: se escalan con `recalibracion.escala_media` para cuadrar con la corrección de sus
  líneas (factor típico 1.05). Las amarillas no (su media ya cuadraba; el sesgo es de dispersión).
- **"Valor"**: cuando el modelo ve ≥5% más que el mercado acierta 27.5% contra 29.2% que da el mercado (4,031
  partidos): no presentar diferencias modelo–cuota como ventaja. Se quitó el "valor esperado" del combinador.
- **No recalibrar** (es ruido de la muestra en vivo, comprobado contra el histórico y el mercado): empates en 1X2,
  favoritos/selección destacada, más de 2.5, ambos marcan, P(anota) del jugador (el cambio del 5-nov ya la corrigió;
  un factor ajustado en la 1ª mitad empeoraba la 2ª). `W_MARKET` 0.9 vs 1.0: diferencia de 0.14% en RPS, sin cambiar.

## Sección «Análisis» del dashboard (19-nov-2026)

Pestaña «Análisis» (hash `#analisis`, dataset `analisis`): análisis experto partido a partido redactado a mano
(contexto, bajas, lectura, riesgo, rotación) sobre las probabilidades publicadas. No lo genera la tarea programada:
se actualiza a petición. Cubre LaLiga, Premier, Champions, Liga MX, Serie A, Bundesliga y Ligue 1, con menús
desplegables de liga y encuentro. Fuentes de trabajo en `datos/analisis/` (`contenido.py` y `contenido_b.py` = textos por partido,
`exportar.py` escribe `analisis.json` con filas `clave`, `partido` y `previa`). Para publicar: subir el JSON como
asset y actualizar `datasets/analisis.source.url` con `if_version`.

## Archivos del dashboard en partes (19-nov-2026)

claude.ai no podía revisar los archivos grandes del artefacto y no dejaba compartirlo públicamente. Por eso
`mercados.json` se sube en 12 partes (`mercados_1..12.json`, desde el 9-dic-2026; antes 8) y `logos.json` en 3
(`logos_1..3.json`), cada una de menos de 1 MB. Desde el 9-dic-2026 también `jugadores.json` (`jugadores_1..2`, dashboard
de fútbol) y `evaluados.json` (`evaluados_1..2`, dashboard de evaluación) van en 2 partes seguidas, unidas con
`dash.calc('jugadores')` y `dash.calc('evaluados')`. Las escribe `scripts/partes.py`, que se llama desde
`dashboard_export.py`, `cuotas_previas.py`, `logos.py` y al final de la fase `futbol_final` de `nube/corrida.sh`.
La página las une con `dash.calc('mercados')` y `dash.calc('logos')`, así que ya no existen los datasets "mercados"
ni "logos". Los archivos completos se siguen escribiendo para los scripts locales, pero nunca se suben. Las tareas
programadas borran el archivo que reemplazan.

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
- Champions League, Copa del Rey y Carabao Cup sí (conjuntos de `europa.COPAS_POOL`); otras copas
  (Libertadores, Concachampions, Europa League como competición a pronosticar) no: para
  esos cruces, comparar con cautela el ranking de fuerza dentro de cada liga.
- Detalles de los modelos, parámetros y cómo ajustarlos: `references/metodologia.md`.

Recalibración por mercado (15-nov-2026, `scripts/recalibracion.py`, idea tomada de «Calibra»): un walk-forward sin mirar el futuro de todas las opciones de `market_rows` (datos/backtest_dump/mercados_<LIGA>.csv, 15 competiciones, ~84,000 «más de» desde ago-2025) mide si cada mercado se cumple más o menos de lo anunciado. Corrección: q = sigmoide(logit(p) + a_mercado + a_liga), con peso de vida media 30 días, encogida hacia 0 (λ 50 global, 100 por liga) y tope ±0.5; el «menos de» es 1 − q. Solo en **tiros a puerta y amarillas**: en la prueba semanal (nov-2025 a nov-2026, 66,669 opciones) bajó el log loss −0.36% y −0.38% (−0.6% en la segunda mitad); en goles, ambos marcan, 1er tiempo y córners no mejoró (ya calibrados: desvíos de ±1 punto en 5,590 partidos) y no se corrigen. Al 15-nov: tiros a puerta +0.22 (8 semanas: anunciado 43.9%, corregido 49.2%, real 50.4%), amarillas −0.12 (38.4% → 35.6%, real 35.8%). `dashboard_export.py` aplica `datos/recalibracion.json` y lo regenera solo si tiene más de 7 días (actualiza el walk-forward con los partidos nuevos, un reentreno por cada 14 días). Las medias mostradas (tap_local/tap_visita) no cambian; solo las probabilidades de las líneas. Análisis: scratchpad recal/ (bt_mercados.py, analiza.py, rolling.py).

Mercados derivados de la matriz (15-nov-2026, `dashboard_export.derivados`): hándicap europeo (±1.5, ±2.5), empate no válido, goles por equipo (0.5/1.5/2.5), gana sin recibir gol, marcador exacto (8 más probables), goles par/impar, 1X2 del 1er tiempo, totales del 2º tiempo (0.5/1.5) y descanso/final (9). La matriz usa los goles esperados publicados y se reescala por resultado para que su 1X2 sea el final publicado. Liquidación en `evaluar_registro.settle` (empate no válido: empate = NaN, devolución). Walk-forward ago-2025 a nov-2026 (8 ligas, ~3,600 partidos), log loss frente a la frecuencia de la liga: hándicap −9.8%, empate no válido −12.6%, goles por equipo −4 a −6%, gana sin recibir −5 a −6%, descanso/final −2.9%, marcador exacto −1.7%, 1er tiempo −0.8 a −3.7%, 2º tiempo −0.4%; par/impar empata. «Mitad con más goles» fue peor que la frecuencia (+1.3%) y **no se publica**. No entran a «Recomendaciones» (REC_GRUPOS sin cambios).

Alineaciones confirmadas (prueba 15-nov-2026, scratchpad recal/alin_test.py): con los índices de `alineaciones.team_indices` (titulares reales, ~60 min antes) unidos a los goles esperados del walk-forward (7 ligas; entrena 1,540 partidos hasta mar-2026, prueba 1,589 después), log E[goles] = log λ + 0.224·d_ataque propio + 0.08·d_defensa propio + 0.087·d_ataque rival − 0.222·d_defensa rival mejora el log loss del 1X2 del modelo −0.0026 por partido (IC95 −0.0051 a −0.0004; −0.25%). La variante «previa» (bajas estimadas sin alineación) sigue sin efecto (−0.0002, IC incluye 0). ESPN no publica lesionados de fútbol. **Implementado (15-nov-2026)** en `alineaciones.alineacion_confirmada / indices_partido / factores_goles` y `cuotas_previas.py` (tarea «Cuotas de último momento», cada 30 min 5:00–21:30 desde el 21-nov-2026 —estuvo pausada del 16 al 21-nov—, ventana 5–40 min): en LIGAS_ALINEACION (las 7 probadas), con los titulares ya anunciados, multiplica los goles esperados (tope ±15%), mueve el 1X2 del modelo por la diferencia entre matrices, los totales con el peso del modelo (W_TOTALS) y recalcula los derivados de la matriz; partidos sin cuotas también se actualizan (registro con fuente «modelo-alineacion»). Campos: alineacion_hora, alin_factor_local/visita. Con cuotas el efecto en el 1X2 es pequeño (90% mercado); en goles por equipo y hándicap sí se nota. Pendiente: tiros a puerta, córners, amarillas y los mercados de jugadores no se tocan (siguen «si es titular»).

Tarjetas del día (17-nov-2026, `scripts/tarjetas.py` + plantilla `dashboard/tarjetas.html`): una tarjeta por competición con la selección recomendada de cada partido por jugar (la de «Recomendaciones»; si no hay, la de 55–85% que más se aparta de lo típico), probabilidad, cuota justa, cuota del mercado (1X2), riesgo por probabilidad (Bajo ≥70%, Medio 60–70%, Alto <60%), factores clave escritos con los datos (tabla y racha de ESPN, goles esperados, típico de la liga, movimiento de la cuota, fuente y noticia) y la probabilidad de acertar todas por liga. Escribe datos/tarjetas/tarjetas.json y la página HTML autónoma; publicada en https://claude.ai/artifact/3keSAz8yW9fbkyjBmaHcc3 (se actualiza publicando la página de nuevo en esa url).
Desde el 17-nov-2026 las tarjetas también están dentro del dashboard (menú «Tarjetas», hash #tarjetas): `python scripts/tarjetas.py --dashboard` escribe datos/dashboard/tarjetas.json (dataset «tarjetas», una fila por partido de hoy y los 2 días siguientes, incluidos los ya empezados: la página los oculta con la hora del visor).
Redacción de las tarjetas (18-nov-2026, a pedido del usuario, con una tarjeta de pronósticos como referencia): `tarjetas.etiqueta` (selección corta en mayúsculas: «GANA X», «X O EMPATE», «EXISTE UN GANADOR», «MÁS DE 2.5 GOLES»), `tarjetas.analisis` (2–3 frases: cómo llegan según tabla y racha —líder, sin victorias, último, rachas de 3+—, por qué la selección con su probabilidad, y el riesgo: refuerzo de las casas o típico de la liga si es bajo, «lo que la tumba» si es medio o alto) y `peligro`. En el dashboard las filas se agrupan por riesgo dentro de cada competición y arriba van las «Claves del día» (primer partido, la más sólida, el mayor peligro, reparto por riesgo y probabilidad de todas juntas). Sin consejos de apuesta.

## Tareas programadas reorganizadas (21-nov-2026)

La computadora se duerme de noche y al despertar las tareas atrasadas arrancaban juntas (p. ej. el 21-nov «Pronósticos», «Día anterior» e «Informe diario» en el mismo segundo, 09:32): el informe salía con datos de la noche anterior, dos tareas escribían los mismos CSV a la vez y el backtest semanal se saltaba porque solo corría entre 03:00 y 09:00. Cambios:
- **Una sola tarea escribe**: «Pronósticos de fútbol (cada 6 h)» hace también, una vez al día, el Día anterior (en cualquier corrida), la Semana anterior (primera corrida del lunes) y el bloque Diario (backtest de fiabilidad + `informe_md.py`, primera corrida desde las 05:00). Lo controla `datos/bloque_diario.json` (`dia_anterior`, `semana`, `diario` = última fecha local hecha), no la hora programada. Las tareas `dia-anterior-futbol`, `informe-diario-pronosticos` y `semana-anterior-futbol` quedaron **pausadas** (no borradas); sus prompts anteriores están en `datos/respaldo_tareas/`.
- **Candado** `datos/.corrida_en_curso` (hora ISO local de inicio): la tarea de cada 6 h lo crea al empezar y lo borra al terminar; si encuentra uno de menos de 90 min, se sale (copias atrasadas). «Cuotas de último momento» también se salta si lo encuentra; uno más viejo se ignora.
- **Noticias**: búsqueda a fondo solo en partidos sin cuotas (fuente «modelo»), que es donde los ajustes cambian la probabilidad (en vivo, 91% de los partidos tenía cuotas). Con cuotas, como máximo una búsqueda por competición en LaLiga, Premier, Serie A, Bundesliga, Ligue 1, Liga MX y Champions, solo en corridas que arrancan entre 03:00 y 15:59, registrada como nota con delta 0.
- **Cuotas de último momento** reactivada con horario 5:00–21:30 (inicios reales en nov-2026: de 05:00 a 21:10 hora local; el horario anterior, 6:00–23:30, no cubría los de las 05:xx).
