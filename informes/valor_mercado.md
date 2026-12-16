# Momios inflados: método y resultados

Fecha: 16 de diciembre de 2026.

Inspiración: el caso Brentford (Matthew Benham). Es la misma idea que la inversión en valor en acciones: comparar el precio de mercado con el valor de fondo, y comprar cuando el precio está por arriba de lo que vale.

## Datos

- 87,737 partidos de 22 ligas, temporadas 2015-16 a 2026-27, de football-data.co.uk.
- Ligas de primera: E0, SP1, I1, D1, F1, N1, P1, SC0, B1, T1, G1.
- Divisiones inferiores: E1, E2, E3, EC, SP2, I2, D2, F2, SC1-SC3.
- Momios de Pinnacle (apertura y cierre), Bet365, el promedio y el máximo del mercado. Tiros a puerta.
- Muestra de entrenamiento: 2015-2023. Prueba fuera de muestra: 2023-2027, con 26,414 partidos.

## Hallazgos

### 1. El mercado sobrerreacciona a los resultados

Sea cual sea la liga, el mercado castiga de más al equipo que viene perdiendo sin merecerlo.

**Índice de suerte de un equipo.** En sus últimos 8 partidos, es la diferencia de goles menos lo que "debió" ser según sus tiros a puerta.

**Prueba.** Si el mercado fuera eficiente, el índice no debería añadir nada a la probabilidad que da Pinnacle.

**Resultado.** El coeficiente es negativo:
- Entrenamiento: −0.065, z = −3.7.
- Prueba: −0.120, z = −4.1.
- Primera: −0.125. Inferiores: −0.106.

Liga por liga, el coeficiente es negativo en las 21 ligas con muestra suficiente. Por azar, eso pasaría 1 vez en 2 millones. Ninguna liga por sí sola es significativa.

Este es el patrón común que buscabas. El momio del equipo con mala racha "inmerecida" sale un poco inflado.

**Límite.** El efecto es pequeño.
- Apostar siempre al equipo "desafortunado" a precio de Pinnacle no deja ganancia. En Primera da −11.7% y en Inferiores +1.1% ±2.5.
- Con el momio ya en el modelo, la ganancia es marginal.
- La suerte no predice hacia dónde se mueve el momio antes del partido (correlación −0.02).

### 2. Los momios largos están inflados... a favor de la casa

Por rangos de momio, a precio de cierre de Pinnacle:

| Momio | Rendimiento en Primera |
|---|---|
| 5 a 10 | −16.9% |
| Más de 10 | −28.9% |
| 1.0 a 1.5 | +0.5% |

Es el "sesgo favorito-sorpresa": el apostador paga de más por el batacazo.

**Regla.** Nunca buscar valor en momios mayores a 4.

### 3. La regla que sí funciona: mejor precio contra precio justo

Esta es la parte de "finanzas":
- **Precio justo.** El momio de Pinnacle sin su margen. Pinnacle es la casa más eficiente, así que funciona como el valor intrínseco.
- **Momio inflado.** Cuando otra casa paga más que ese precio justo, con un valor esperado de al menos +2% y un momio menor a 4.

Fuera de muestra (2023-2027), usando la apertura de Pinnacle para que no haya trampa:

| Nivel | Umbral | Apuestas | Rendimiento | Error | CLV |
|---|---|---|---|---|---|
| Primera | EV > 0% | 3,075 | +4.9% | ±2.7 | +1.8% |
| Primera | EV > 2% | 1,028 | +7.5% | ±5.0 | +3.3% |
| Inferiores | EV > 0% | 2,872 | +4.0% | ±2.8 | +1.2% |
| Inferiores | EV > 2% | 996 | +1.2% | ±4.8 | +2.3% |

El CLV es la ventaja contra el cierre de Pinnacle, y es la prueba más confiable de que el precio estaba inflado. Es positivo en todos los casos. El rendimiento también es positivo, aunque con mucho ruido.

En cambio, la regla "Bet365 contra promedio del mercado" no sirve: da negativo o ruido.

### 4. Otros datos

Las divisiones inferiores son menos predecibles:
- Log loss de 1.00 a 1.065, contra 0.908 a 0.985 en ligas de primera.
- Ahí las casas cobran más margen. En las ligas bajas de Escocia, Bet365 cobra de 8.8% a 9.9%.

## Método final: índice de momio inflado

Para cada partido y cada resultado (1, X, 2):

1. `p_justa` = probabilidad de Pinnacle sin margen.
2. `EV` = mejor momio disponible × p_justa − 1.
3. **INFLADO** si el EV es de 2% o más, menor a 15%, y el momio es menor a 4.
4. **Doble señal** si además el equipo tiene un índice de suerte de −0.4 o menos. Es decir, el mercado lo castiga por resultados que sus tiros no justifican.
5. Más de 15% se marca como "revisar". Suele ser un momio viejo o un error de la casa.

**Herramienta:** `python3 scripts/valor_hoy.py 3`. Revisa los próximos 3 días en 30 competiciones y escribe `informes/momios_inflados_<fecha>.csv`.

**Uso práctico en México.** Las casas que compara la API son europeas. Para tu casa, toma la columna `momio_justo`: si tu casa paga 2% o más por encima de esa cifra, ese momio está inflado.

## Advertencias honestas

- La ventaja es pequeña: de 1% a 5% por apuesta, con mucha varianza. Hacen falta cientos de apuestas para que se note.
- Las casas suaves limitan a quien gana seguido.
- Esto no convierte una apuesta en segura. Solo dice que el precio es mejor que el justo.
- Con la renta del 23 en puerta: stakes de 2%, sin perseguir pérdidas.

Tablas completas: `informes/valor_mercado_tablas.md`. Código: `scripts/valor_mercado.py` (estudio) y `scripts/valor_hoy.py` (detector).

Solo mayores de 18. Son probabilidades, no consejo de apuesta.
