# Ajustes al modelo tras la auditoría (3-dic-2026)

Este documento acompaña a `auditoria_modelo_2026-12-03.md`.

**Regla de trabajo:** cada cambio se probó **fuera de muestra**, es decir, se entrenó con partidos viejos y se midió en partidos que el ajuste no había visto. Solo se aplicó lo que mejoró o, como mínimo, no empeoró. Varias propuestas de la auditoría **no pasaron la prueba**; también se reportan, porque saber qué no funciona evita cambios dañinos.

## Resumen

| Punto | Propuesta | Resultado de la prueba | ¿Se aplicó? |
|---|---|---|---|
| 9 | Darle números a las noticias | No hay historial para probarlo: se construyó la medición | ✅ Sí, con medición automática y regla de 200 partidos |
| 1 | Recalibrar las probabilidades | En 1X2 con cuotas **empeora**. Sin cuotas, la corrección actual se confirma. Se encontró y arregló una falla: la recalibración de tiros y amarillas no se actualizaba desde el 16-nov | ✅ Arreglo. ❌ No se recalibra el mercado |
| 2 | Peso del mercado por liga | Sin mejora significativa (z −0.44) | ❌ Se queda igual (documentado) |
| 3 | Filtro de «valor» | Un umbral más alto **empeora** el ROI. Se agregó la medición de CLV | ✅ Medición de CLV. ❌ Se sigue sin publicar «valor» |
| 4 | Picks de goles con 70 % o más | Los de 65–70 % aciertan 56 %; desde 70 % están calibrados | ✅ Sí, en los tres lugares donde se elige el pick |
| 5 | Contexto de eliminatoria | Mejora en las dos mitades del tiempo (efecto chico) | ✅ Sí, encogido, solo sin cuotas; con cuotas solo se muestra |
| 6 | Titulares y congestión | La congestión **no** influye. El problema real es la semana después de la fecha FIFA | ✅ Factor tras la fecha FIFA y tabla corregida |
| 7 | Modelo de goles con más dispersión | La binomial negativa **empeora**; Dixon-Coles ya estaba en uso | ❌ Se queda igual (documentado) |

---

## Punto 9: noticias con números

**Antes:** casi todas las entradas de `ajustes.json` llevaban delta [0, 0, 0]. Cuando había cuotas, el delta se ignoraba. Era imposible saber si las noticias ayudaban.

**Ahora** (`scripts/noticias.py`):

- La tarea diaria anota cada baja importante con un rol, y el delta sale de una regla fija:

  | Rol | Puntos que pierde el equipo |
  |---|---|
  | goleador | 3 |
  | portero titular | 2 |
  | titular clave | 1.5 |
  | rotación masiva / técnico nuevo | 4 |

- **Tope:** 5 puntos por equipo.
- **Reparto:** lo que pierde un equipo va 60 % al rival y 40 % al empate.
- **Según el estado de la noticia:**
  - confirmada: delta completo;
  - probable: la mitad;
  - duda y rumor: solo la nota, sin delta.
- **Sin cuotas:** el delta se publica.
- **Con cuotas:** lo publicado sigue siendo el mercado, y el ajuste queda **en sombra** (solo se registra). Así medimos si nuestra lectura de noticias aporta algo, sin arriesgar lo publicado.
- `evaluar_registro.py` calcula el RPS con y sin noticia en cada corrida y lo escribe en `datos/noticias_eval.json`.
- **Regla de los 200 partidos:** con 200 partidos o más sin mejora de RPS, la decisión pasa sola a «solo texto» y los deltas dejan de publicarse. Se siguen registrando en sombra, por si algo cambia.
- `nube/TAREA.md` ya pide las bajas con rol en lugar del delta a mano.

## Punto 1: recalibración

**Prueba** (walk-forward con reentreno mensual):

| Qué se recalibró | Partidos de prueba | RPS antes | RPS después | Lectura |
|---|---|---|---|---|
| 1X2 del mercado (potencia) | 4,255 | 0.20003 | 0.20012 | peor |
| 1X2 del mercado (potencia + factor de empate) | 4,255 | 0.20003 | 0.20010 | peor |
| 1X2 del modelo sin cuotas (potencia) | 7,559 | 0.20159 | 0.20115 | mejor (z −2.2); potencia óptima 1.16 |

- **Con cuotas, lo publicado es el mercado, y recalibrarlo no ayuda.** El «70–80 % → 86 %» de la auditoría venía de solo 78 partidos en vivo: era ruido.
- **Sin cuotas, la corrección que ya existía (potencia 1.2) se confirma.**
- **Selección destacada:** en la simulación de 7,122 picks está calibrada (68.7 % prometido, 69.4 % real).
- **Falla corregida:** la recalibración automática de tiros a puerta y amarillas fallaba en silencio desde el 16-nov (fechas en texto con pandas 3). Ya se actualizó con 4,410 opciones nuevas:
  - tiros a puerta: anunciado 43.2 %, corregido 50.4 %, real 52.3 %;
  - amarillas: anunciado 40.1 %, corregido 36.9 %, real 37.0 %.

## Punto 2: peso del mercado por liga

Se entrenó el peso de cada liga antes de julio de 2026 y se probó después (14 ligas, 1,871 partidos): RPS −0.00008, z −0.44. Solo Premier y Eredivisie insinuaban darle más peso al modelo, sin significancia. **Se queda 100 % mercado** (50 % en la Saudi Pro League). La prueba quedó documentada en `stat_models.py`.

**Corrección a la auditoría:** la idea de «darle más peso al mercado en Saudí, Brasil, Argentina y Ligue 1» venía de mezclar partidos con y sin cuotas. En Saudí, con cuotas, lo publicado ya rinde igual o mejor que el mercado (0.138 contra 0.140).

## Punto 3: filtro de «valor» y CLV

**Aclaración:** el «ROI valor» es un indicador interno. Ni el dashboard ni el sitio publican apuestas de valor.

| Umbral de valor | Apuestas | ROI |
|---|---|---|
| 5 % | 3,326 | −15.6 % |
| 10 % | 2,420 | −18.1 % |
| 20 % | 1,281 | −29.2 % |

Mientras más seguro está el modelo de que la casa se equivoca, peor le va: **sus desacuerdos con el mercado son errores del modelo**. Solo los empates con 10 % de valor salieron positivos (+7.8 %, 159 apuestas), sin significancia.

**Nuevo:** CLV en `calibracion.py` y en el panel de Calibración. En vivo (245 apuestas), la cuota de cierre se movió a favor del modelo en el 50 % de los casos, con CLV medio de +0.2 %. Es decir, **cero información propia por ahora**. Este indicador avisará antes que el ROI si algún día aparece ventaja.

## Punto 4: picks de goles

En la simulación con la regla del sitio, los picks de goles de **65–70 %** acertaron **56 %** (132 casos, prometían 68 %). Es lo mismo que se vio en vivo (55 % contra 66 %).

| Regla | Acierto de goles | Probabilidad prometida | Acierto total de picks |
|---|---|---|---|
| Antes (55 % o más) | 76.1 % | 77.3 % | 76.2 % |
| Ahora (70 % o más en goles) | 78.9 % | 78.9 % | 76.5 % |

**Aplicado en:**
- `dashboard_export.py` (selección destacada);
- `publicar_web.py` (Mejor pronóstico y las cajas de los parlays);
- `recomendaciones.py` (tarjetas).

**Tiros a puerta:** no se tocaron. En la simulación rinden **más** de lo prometido, y la recalibración arreglada los corrige.

**Faltas:** ya no se recomendaban ni se publicaban (0 de 21,822 opciones). Los picks de faltas de la auditoría eran de octubre.

## Punto 5: eliminatorias

`scripts/eliminatorias.py` detecta los partidos de vuelta: mismo cruce con la localía invertida en la misma competición, hasta 10 días antes. Aplica a la Liguilla, las rondas europeas de eliminación, las Ligas de Naciones y las copas.

**Prueba:** 222 vueltas, validación cruzada por mitades de tiempo: RPS −0.00072 y −0.00055. La dirección se repite, pero la muestra es chica, así que los factores van encogidos hacia 1.

| Ventaja del local en la ida | Efecto en el empate |
|---|---|
| Va abajo por 1 | × 0.83 (el local sale a remontar) |
| Global empatado | × 1.05 |
| Va arriba por 1 | × 1.08 |
| Alguien va 2+ arriba | × 0.76–0.87 |

- **Sin cuotas:** se aplica a la probabilidad.
- **Con cuotas:** no se toca (el mercado ya lo sabe). El dashboard muestra una tarjeta «Eliminatoria» con el global, por ejemplo: «Vuelta: la ida terminó Pachuca 2-1 Guadalajara Chivas; Pachuca llega 1 arriba en el global».

## Punto 6: titulares

**La hipótesis de la congestión no se sostiene.** Real/previsto (antes de la tabla nueva):

| Situación | Real / previsto |
|---|---|
| Con otro partido en 4 días o menos | 0.95 |
| Sin congestión | 0.91 |
| **Primer partido de club después de la fecha FIFA** | **0.76** (1,280 casos) |
| Resto del tiempo | 0.96–0.99 |

**Cambios:**
- **Factor 0.80 a la probabilidad de titular** en el primer partido de liga tras una ventana de selecciones (sin partido de club en 9+ días y con partidos de la Liga de Naciones en medio).
- **Tabla general +5 %.** La recalibración del 30-nov había absorbido el efecto de la fecha FIFA y dejó los casos nuevos cortos (real/previsto 1.07).
- En las copas siguen los factores por competición que ya existían.

## Punto 7: dispersión de goles

- **Dixon-Coles ya estaba en uso.**
- **Binomial negativa** (r = 37, entrenada en la 1ª mitad de 8.5 mil partidos), en la 2ª mitad:

  | Mercado | Cambio en log loss | z |
  |---|---|---|
  | Más de 1.5 | +0.13 % | +2.9 |
  | Ambos marcan | +0.11 % | +2.7 |
  | Más de 2.5 | +0.05 % | — |
  | 1X2 | también peor | — |

- **Escalar los goles esperados:** el óptimo fue 1.00.
- **No se cambia.** Las líneas de goles ya usan el mercado de más/menos cuando lo hay (peso 0.9).

---

## Pendientes y avisos

- **Importancia del partido:** falla en Liga MX y MLS desde antes de estos cambios («'DataFrame' object has no attribute 'date'»). Es solo informativa, no cambia probabilidades; queda por revisar.
- **Noticias:** la medición empieza hoy. Harán falta varias semanas para llegar a 200 partidos con ajuste.
- **Dashboard:** el panel de Calibración (tarjeta de CLV) y la tarjeta «Eliminatoria» requieren volver a publicar la página del dashboard de fútbol.
- **Archivos de las pruebas:** `scratchpad/mejoras/` (recal1x2.py, sim_rec.py, sim_sitio.py, peso_mercado.py, valor.py, vuelta.py, titular.py, disp.py).
