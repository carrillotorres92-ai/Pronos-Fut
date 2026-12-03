# «Alta confianza», ligas y perfil del partido (3-dic-2026)

Aplica las cuatro recomendaciones de `perfil_ligas_equipos_2026-12-03.md`:
1. dar prioridad a las ligas predecibles;
2. ser más estrictos en las ligas parejas;
3. destacar mercados que encajen con la liga;
4. usar el estilo de cada equipo como contexto, sin tocar las probabilidades.

Cada regla se probó con el walk-forward de sep-2024 a dic-2026: 20 competiciones y 373 mil opciones de mercado, con probabilidades publicadas sin ver el futuro. Se eligió la regla con la primera mitad y se comprobó en la segunda.

## Resultado

| | Prometido | Real | Partidos con selección | Cuota justa media |
|---|---|---|---|---|
| «Alta confianza», 1ª mitad | 83.9 % | 84.6 % | 58 % | 1.19 |
| «Alta confianza», **2ª mitad (prueba)** | **84.1 %** | **84.6 %** | 72 % | 1.19 |
| Referencia: «Mejor pronóstico» actual del sitio | 78.9 % | 76.5 % | | |

**La regla** (`scripts/confianza.py`):
- Una selección por partido con **80 % a 90 %** de probabilidad.
- Debe superar lo típico de su liga en ese mercado.
- Gana la que más se aparta de la liga.
- Entran resultado, doble oportunidad, empate no válido, hándicap, goles, goles por equipo, mitades, amarillas, tiros a puerta y ambos marcan.
- **No** entran córners ni jugadores.
- Quedan fuera Austria, la Copa del Rey y los partidos «solo modelo».

**Aviso honesto:** acertar 85 % paga poco. La cuota justa media es 1.19, y la casa paga algo menos por su margen. Es un nivel para quien busca certeza, no ganancia.

## 1. Ligas predecibles: la probabilidad ya las prioriza

La primera pregunta fue si el 80 % se cumple igual en ligas desiguales y en ligas parejas.

| Grupo de ligas | Prometido 80–85 % → real | 85–90 % → real |
|---|---|---|
| Desiguales (Portugal, Serie A, LaLiga, Bundesliga, Turquía, Saudí, Champions, Liga de Naciones UEFA, Copa del Rey) | 82.1 → **84.0 %** | 87.3 → **89.6 %** |
| Intermedias | 82.2 → 82.1 % | 87.3 → 88.8 % |
| Parejas (Liga MX, MLS, Argentina, Bélgica, Austria, Premier) | 82.3 → 81.5 % | 87.3 → 87.2 % |

Las desiguales cumplen hasta 2 puntos **más** de lo prometido y las parejas cumplen justo lo prometido. Las ligas predecibles ya aportan más selecciones de 80 % por sí solas, así que no hace falta una lista de ligas preferidas: el umbral de probabilidad ya hace ese trabajo.

**Ojo:** qué tan predecible es una liga cambia de un año a otro. La correlación del RPS por liga entre las dos mitades fue de solo 0.26. Por eso los grupos se usan para el detalle del punto 2 y no como filtro rígido.

## 2. Más exigencia en las ligas parejas

En las ligas parejas, la **doble oportunidad** de 75–85 % se cumplió entre 1 y 2 puntos por debajo de lo prometido, y el **resultado** de 75–80 % unos 6 puntos por debajo (38 casos). En las desiguales, los dos se cumplieron por encima.

**Regla:** en Liga MX, MLS, Argentina, Bélgica y Premier, el resultado y la doble oportunidad necesitan **85 %** para entrar en «Alta confianza». Los totales, hándicap y goles por equipo siguen con 80 %.

Además, dos competiciones prometían de más en las dos mitades, así que **quedan fuera**:
- **Austria:** 75.9 % y 77.8 % reales contra 85 % prometido, sobre todo en goles por equipo y hándicap.
- **Copa del Rey:** 76 % contra 85 %. Los resultados de 80 % o más acertaron 52 % (29 casos); el 1X2 de copa va sin cuotas.

## 3. Mercados que encajan con la liga

Se probó si conviene elegir los mercados más «típicos» de la liga, como los unders en Argentina. **No conviene:**

| Selecciones de 80–90 % según cuánto superan a la liga | Casos | Prometido | Real |
|---|---|---|---|
| Por debajo de lo típico de la liga | 3,652 | 84.4 % | 83.5 % (−0.9) |
| 0–5 puntos por encima | 5,496 | 83.5 % | 84.5 % (+1.1) |
| 5–10 puntos | 1,847 | 84.8 % | 85.4 % (+0.7) |
| 10–20 puntos | 854 | 85.3 % | 86.5 % (+1.2) |
| 20+ puntos | 208 | 85.0 % | 88.5 % (+3.5) |

Lo que funciona es que **el partido sea más extremo que su liga**, no que el mercado sea el típico de la liga. Un under en Argentina ya viene con una probabilidad alta de base. Si el modelo no le ve nada especial a ese partido, es justo el caso que cumple de menos.

Por eso la regla pide **probabilidad ≥ lo típico de la liga** y elige **la que más se aparta**.

También se buscaron combinaciones liga × mercado que prometieran de más en la primera mitad. **Ninguna** fue significativa, así que no se bloquea ninguna.

## 4. Perfil del partido (solo contexto)

`scripts/perfil_partido.py` agrega a cada partido:
- un texto como «Chivas suele tener el balón (59 %) y Pachuca juega con menos posesión (45 %); Pachuca: juego directo, físico/faltas, muchas tarjetas…»;
- los rasgos de la liga;
- la tabla de estilo de los dos equipos: posesión, pases, precisión, balones largos, centros, tiros, córners, faltas y amarillas.

Las diferencias entre casa y fuera solo se mencionan con 12+ partidos. Nada de esto cambia probabilidades: la prueba del reporte anterior mostró que corregir por equipo no mejora.

## Dónde se ve

- **Dashboard de fútbol:**
  - en «Pronósticos», una sección «Alta confianza» con la tabla de selecciones y su rendimiento en vivo;
  - en la ficha de cada partido, las tarjetas «Alta confianza» y «Perfil del partido»;
  - en el rendimiento por liga, el indicador «alta confianza cumplidas».
- **Registro:**
  - `registro_pronosticos.csv` guarda `ac_codigo`, `ac_mercado`, `ac_prob` y `ac_base`;
  - `evaluar_registro.py` liquida cada selección y publica `ac_partidos`, `ac_acierto` y `ac_prob_media`.
  - La medición en vivo empieza con lo publicado desde hoy.
- **Sitio (PixelPicksMX):**
  - `publicar_web.py` manda `alta_confianza`, `p_alta_confianza` y `perfil_texto`;
  - `app.js` muestra «★ Alta confianza» bajo el Mejor pronóstico, y en Análisis el bloque «Alta confianza» y el perfil.
  - Hace falta desplegar la página: `actualizar_sitio.ps1 -SoloPagina`.

## Lo que no se cambió

- El «Mejor pronóstico» y las recomendaciones (55–85 %) siguen igual. La doble oportunidad de 65–85 % en ligas parejas se cumple entre 0 y 3.5 puntos por debajo: es leve y se vigila en vivo.
- Las probabilidades no cambian por estilo ni por grupo de liga.

Scripts de la prueba: `scratchpad/conf/` (`datos.py`, `calib.py`, `sim.py`, `perfil.py`, `final.py`).
