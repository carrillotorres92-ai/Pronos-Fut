# ¿Quién acierta el 90 %? Investigación sobre tipsters y modelos (3-dic-2026)

**Pregunta:** ¿qué hacen los modelos y tipsters que dicen acertar 90 % de sus pronósticos, y en qué ligas y mercados les va mejor?

**Respuesta corta:** nadie con un historial verificado acierta 90 % en mercados con cuotas razonables.

- Los «90 %» que circulan salen de:
  - cuotas bajísimas (1.05–1.15), donde acertar 9 de 10 sigue sin dejar ganancia;
  - historiales maquillados: pérdidas borradas, grupos divididos, capturas editadas;
  - muestras chicas.
- Los mejores profesionales verificados aciertan **55–60 %** en cuotas cercanas a 2.0, con **1–5 % de rendimiento** a largo plazo.
- Los mejores modelos públicos **empatan con las casas** en precisión, no las superan.
- Nuestro modelo ya está en ese nivel: RPS 0.1923 en vivo contra 0.1931 del mercado.

**Lo que sí podemos hacer** es elegir **dónde y qué** publicamos. En nuestros propios datos hay segmentos donde ya acertamos **75–85 %** con probabilidades bien calibradas. La propuesta está en la sección 5.

---

## 1. Los tipsters del «90 %»: qué hay detrás

| Hallazgo | Dato | Fuente |
|---|---|---|
| Tipsters con ventaja real a largo plazo | ~1 % de 1,525 analizados (medido con CLV) | Buchdahl / Pyckio, citado por [Spectralbet](https://spectralbet.com/learn/why-most-tipsters-lose-money) |
| Rendimiento antes y después de verificarlos | +17.4 % en lo que mostraban antes; +1.1 % en 90,451 picks ya verificados | [Spectralbet](https://spectralbet.com/learn/why-most-tipsters-lose-money) |
| Rendimiento de un tipster profesional real | ~1 % en ~19,000 picks | [Entrevista a Joseph Buchdahl, Trademate](https://www.tradematesports.com/en/blog/interview-betting-expert-joseph-buchdahl/) |
| Ganar la mayoría de picks no garantiza ganar dinero | 151 de 1,556 historiales aciertan más de la mitad y aun así pierden | [Spectralbet](https://spectralbet.com/learn/why-most-tipsters-lose-money) |
| Techo de acierto sostenido de los mejores | rara vez más de ~60 % | [Caanberry](https://caanberry.com/top-football-betting-tipsters/), [Tipster Reviews](https://tipsterreviews.co.uk/professional-tipsters/) |
| Muestra mínima para creerle a alguien | 400–1,000+ picks verificados; el CLV da señal desde ~50 | [HowProsBet](https://howprosbet.com/how-to-verify-your-betting-edge/), [Toolsgambling](https://toolsgambling.com/betting/tipster-tracker) |

**Cómo se fabrica un «90 %»:**

1. **Cuotas muy bajas.** Un 90 % de acierto exige cuotas de 1.11 o menos solo para no perder. La casa cobra margen, así que hace falta acertar más de 92 % para quedar en cero.
2. **Sesgo de supervivencia.** Se abren 10 canales con picks distintos, se cierran los que pierden y se presume el que ganó ([Wikipedia: sesgo de supervivencia](https://en.wikipedia.org/wiki/Survivorship_bias)).
3. **Historiales editados:** capturas retocadas, picks publicados después del partido y «racha» que solo cuenta los últimos días ([Kazibet](https://kazibet.com/how-to-spot-fake-betting-tipsters-edited-slips-screenshots-and-false-records/), [SportsWhizz](https://sportswhizz.com/guides/avoiding-tipster-and-prediction-scams/), [SoccerTipsters](https://www.soccertipsters.com/blog-detail/393/how-to-spot-a-fake-tipster-7-red-flags-every-bettor-should-know.html), [BetterGambling](https://bettergambling.co.uk/betting-sites/how-to/tell-if-a-tipster-is-legit/)).
4. **Mercados «inflados»:** doble oportunidad del favorito, más de 0.5 goles o «gana o empata» del líder contra el último. Son aciertos fáciles, con cuotas que no pagan.

**Sitios gratuitos de predicción** (Forebet, PredictZ, Windrawwin):

- **No existe una auditoría independiente** publicada.
- El único dato que se repite sin fuente clara es **52–54 % de acierto en 1X2** para Forebet en ligas europeas.
- Fuentes: [TipsterGPT (precisión)](https://www.tipstergpt.com/blog/most-accurate-football-prediction-site-2026), [TipsterGPT (gratuitos)](https://www.tipstergpt.com/blog/best-free-football-prediction-sites-2026), [SmartMatchPick](https://smartmatchpick.com/guides/matchoutlook-todays-football-predictions), [Footiehound](https://footiehound.com/most-accurate-football-prediction-site-independent-study-2026).
- Ojo: varias de estas páginas son competidores entre sí.

## 2. Los modelos serios: hasta dónde llegan

En 1X2 se compara con RPS (menor es mejor) y con el % de acierto del favorito.

| Modelo | Resultado | Contra el mercado |
|---|---|---|
| Ratings pi en la Premier | RPS ~0.195 | parecido a las casas ([arXiv 2003.09384](https://arxiv.org/pdf/2003.09384)) |
| Proyecto abierto con gradient boosting | RPS 0.1994 | casas 0.2003: empate técnico ([GitHub](https://github.com/barrosw5/football_match_predicter)) |
| Clasificadores de 1X2 | 0.2156 | Bet365/Pinnacle 0.2012: peor ([ResearchGate](https://www.researchgate.net/figure/Classifying-algorithms-selected-for-predicting-1-X-2-type-bets_tbl4_262395354)) |
| Soccer Prediction Challenge 2023 (CatBoost + ratings pi) | RPS 0.2195, lugar 16 | — ([arXiv 2309.14807](https://arxiv.org/pdf/2309.14807), [arXiv 2403.07669](https://arxiv.org/pdf/2403.07669), [Springer 2024](https://link.springer.com/article/10.1007/s10994-024-06608-w), [Springer 2025](https://link.springer.com/article/10.1007/s10994-025-06783-4)) |
| FiveThirtyEight (fútbol de clubes) | Brier 0.161 | no le gana al mercado ([FiveThirtyEight](https://fivethirtyeight.com/features/how-well-did-our-sports-predictions-hold-up-during-a-year-of-chaos/), [Soccermatics](https://soccermatics.medium.com/why-fivethirtyeight-predictions-dont-beat-prediction-markets-9d619b8c1c1e)) |
| En vivo (in-play) | el mejor RPS lo sigue teniendo Betfair | ([arXiv 2605.16066](https://arxiv.org/pdf/2605.16066)) |
| **Nuestro modelo (en vivo)** | **RPS 0.1923** | **mercado 0.1931** |

**Lectura:**

- En 1X2, **acertar ~52–54 % es el techo de la industria**, porque hay tres resultados y el empate es casi impredecible.
- Ningún modelo público supera de forma consistente a la cuota de cierre de Pinnacle o Betfair.
- Por eso nuestro modelo usa el mercado cuando hay cuotas. **No hay una «receta secreta» de 90 % que nos falte.**

## 3. Ligas y mercados donde, según la literatura, hay más margen

| Dónde | Qué se dice | Qué tan sólido es |
|---|---|---|
| **Premier y grandes ligas europeas** | El mercado más eficiente: el favorito gana lo que la cuota dice | Sólido. Ahí no hay ventaja contra la cuota, pero las probabilidades son las más **confiables** ([Betting-Forum](https://www.betting-forum.com/threads/which-betting-markets-are-most-efficient.46866/), [Soccer-Rating](https://www.soccer-rating.com/news/soccer-betting-which-leagues-are-profitable)) |
| **Ligas menores y de segunda** | Menos información y precios peores: más errores de la casa | Plausible, pero el margen de la casa sube a 6–10 %, contra 3–5 % en ligas top y ~2 % en Pinnacle. Se come casi toda la ventaja ([Tipstrr](https://tipstrr.com/articles/profitable-football-betting-on-lower-leagues), [TipsterCompetition](https://tipstercompetition.com/article/best-leagues-for-betting-odds-compare-bookmaker-margins-find-value)) |
| **Ambos anotan en ligas goleadoras** (Eredivisie ~64 %, Bundesliga) | Alta frecuencia de BTTS | Es una **tasa base**, no una ventaja: la cuota ya la refleja ([TipManTips](https://www.tipmantips.com/news/best-leagues-for-btts/)) |
| **Córners, tarjetas y props de jugador** | Precios con modelos más simples | Sin evidencia revisada por pares. Además, los props cargan 15–20 % de margen ([Caanberry](https://caanberry.com/which-football-betting-markets-are-most-profitable/), [Inbetsment](https://inbetsment.com/en/blog/types-of-tipsters-and-their-advantages-disadvantages-current-situation-of-limitations/117)) |
| **Favoritos muy fuertes** (sesgo favorito–longshot) | Históricamente, apostar al gran favorito perdía menos que apostar al débil | El sesgo existe en estudios grandes (116 mil y 160 mil partidos), pero se ha **debilitado** en 1X2 y en Pinnacle casi no aparece. Es más fuerte en marcador exacto ([SSRN Sestovic](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3035848), [ResearchGate 2021](https://www.researchgate.net/publication/351985837_Favorite-Longshot_Bias_and_Market_Efficiency_in_the_Soccer_Betting_Market), [Reading](https://www.reading.ac.uk/web/files/economics/emdp202003.pdf), [Wikipedia](https://en.wikipedia.org/wiki/Favourite-longshot_bias)) |
| **Rastreadores de pronósticos** | Los mercados de alta probabilidad (doble oportunidad, más de 1.5) dan los % de acierto más altos | Consistente con lo anterior: más acierto, menos pago ([BetTipsCompare](https://bettipscompare.com/prediction-performance-tracker), [arXiv 1910.08858](https://arxiv.org/pdf/1910.08858)) |

**Conclusión práctica:** «Acertar mucho» y «ganarle a la casa» son metas distintas.

- **Para el acierto**, lo que manda es el mercado y la probabilidad que se elige: favoritos claros, doble oportunidad y líneas bajas de goles, en ligas grandes y bien informadas.
- **Para el valor**, las ventajas que existen son chicas, temporales y están en ligas menores. Nuestra prueba de «valor» salió negativa (−15.6 % de ROI con umbral de 5 %; ver `ajustes_modelo_2026-12-03.md`).

## 4. Lo que hacen los serios y nosotros todavía no (o sí)

| Práctica de los profesionales | ¿La tenemos? |
|---|---|
| Usar la cuota de cierre como referencia | ✅ 1X2 = 100 % mercado |
| Medir CLV en lugar de solo el % de acierto | ✅ Desde hoy (+0.2 %, 50 % favorable, 245 apuestas: sin ventaja propia) |
| Historial público completo, sin borrar pérdidas | ✅ `registro_pronosticos.csv` y `evaluados.json`. **Conviene mostrarlo en el sitio** como diferenciador frente a los «90 %» |
| Calibración por mercado | ✅ Recalibración de tiros/amarillas (arreglada) y potencia 1.16 sin cuotas |
| Umbral de probabilidad por mercado | ✅ Parcial: goles ≥ 70 %. **Falta extenderlo** (sección 5) |
| Separar «pick de alta confianza» de «pick de valor» | ❌ Hoy hay un solo tipo de pick |
| Muestra mínima antes de presumir un segmento | ❌ Falta una regla formal |

## 5. Propuesta para ser «más certeros» con nuestros datos

Datos propios ya medidos (en vivo y en simulación con la regla del sitio):

| Segmento | Acierto | Comentario |
|---|---|---|
| Picks con probabilidad ≥ 80 % | ~83 % | calibrado |
| Favoritos con ≥ 65 % | 79 % | calibrado |
| Picks de la regla del sitio (todos) | 76.2 % → 76.5 % con el filtro de goles | |
| Doble oportunidad | 73.5 % | |
| Liga de Naciones (UNL) | 83.7 % | muestra chica |
| Serie A | 78 % | |
| Champions | 77.8 % | |
| LaLiga | 76.7 % | |
| NCAA femenil | 75 % | |

**Propuesta, en orden de impacto:**

1. **Un nivel «Alta confianza» en el sitio.** Solo picks con probabilidad del modelo ≥ 80 %, sobre todo doble oportunidad, gana o empata y goles calibrados. Debería acertar **~80–85 %** con honestidad. Mostrarlo **con la cuota promedio**, para que el suscriptor entienda que el acierto alto paga poco.
2. **Umbrales mínimos por mercado,** como ya se hizo con goles (≥ 70 %). Calcularlos con la simulación del sitio para cada grupo: 1X2, doble oportunidad, ambos anotan, tiros y amarillas. Cada umbral se elige en datos viejos y se valida en nuevos.
3. **Priorizar ligas por calibración, no por fama.** Publicar «Alta confianza» solo en ligas con 200+ partidos evaluados y error de calibración bajo (hoy: Serie A, LaLiga, Champions, Premier). En ligas con muestra chica o mala calibración, solo probabilidades, sin pick destacado.
4. **Regla de muestra mínima:** ningún segmento se presume en redes con menos de 200 picks evaluados. Siempre se muestra el historial completo, incluidas las pérdidas.
5. **No perseguir el «valor».** La evidencia externa y la nuestra coinciden: el modelo no le gana a la cuota. El CLV seguirá midiendo; si en 300+ apuestas pasa de forma sostenida a más de +1 %, se reabre la discusión.
6. **No prometer 90 %.** Cualquier cifra así sería de cuotas ~1.10 o maquillada. Nuestro diferenciador puede ser justo lo contrario: **probabilidades calibradas y un historial auditable.**

Si te parece bien, el siguiente paso es implementar los puntos 1–3:

- calcular los umbrales por mercado y por liga con la simulación walk-forward;
- agregar el nivel «Alta confianza» al dashboard y a `publicar_web.py`.

---

## Fuentes

- Tipsters y verificación:
  - [Spectralbet: por qué la mayoría de los tipsters pierde](https://spectralbet.com/learn/why-most-tipsters-lose-money)
  - [Trademate: entrevista a Joseph Buchdahl](https://www.tradematesports.com/en/blog/interview-betting-expert-joseph-buchdahl/)
  - [Pyckio: cuotas de cierre de Pinnacle](https://blog.pyckio.com/en/pinnacle-closing-odds/)
  - [HowProsBet: CLV](https://howprosbet.com/what-is-closing-line-value/)
  - [HowProsBet: verificar una ventaja](https://howprosbet.com/how-to-verify-your-betting-edge/)
  - [Caanberry: mejores tipsters](https://caanberry.com/top-football-betting-tipsters/)
  - [Tipster Reviews](https://tipsterreviews.co.uk/professional-tipsters/)
  - [Toolsgambling](https://toolsgambling.com/betting/tipster-tracker)
  - [GambleMentor](https://gamblementor.com/posts/mastering-betting-tipsters-guide-profitability)
  - [FootballBetsAndTips](https://footballbetsandtips.com/find-informants/)
  - [TheTipzy](https://thetipzy.com/)
  - [FreeTipsBet](https://freetipsbet.com/best-free-betting-tipsters/)
- Fraudes y sesgos:
  - [Kazibet](https://kazibet.com/how-to-spot-fake-betting-tipsters-edited-slips-screenshots-and-false-records/)
  - [SportsWhizz](https://sportswhizz.com/guides/avoiding-tipster-and-prediction-scams/)
  - [SoccerTipsters](https://www.soccertipsters.com/blog-detail/393/how-to-spot-a-fake-tipster-7-red-flags-every-bettor-should-know.html)
  - [BetterGambling](https://bettergambling.co.uk/betting-sites/how-to/tell-if-a-tipster-is-legit/)
  - [Wikipedia: sesgo de supervivencia](https://en.wikipedia.org/wiki/Survivorship_bias)
- Sitios de predicción:
  - [TipsterGPT: precisión](https://www.tipstergpt.com/blog/most-accurate-football-prediction-site-2026)
  - [TipsterGPT: sitios gratuitos](https://www.tipstergpt.com/blog/best-free-football-prediction-sites-2026)
  - [TipsterGPT: historiales verificados](https://www.tipstergpt.com/blog/best-betting-tips-websites-verified-track-records)
  - [SmartMatchPick](https://smartmatchpick.com/guides/matchoutlook-todays-football-predictions)
  - [Footiehound](https://footiehound.com/most-accurate-football-prediction-site-independent-study-2026)
  - [Bawler](https://bawler.ai/guides/best-ai-football-prediction-tools-2026)
- Modelos:
  - [arXiv 2003.09384](https://arxiv.org/pdf/2003.09384)
  - [GitHub football_match_predicter](https://github.com/barrosw5/football_match_predicter)
  - [ResearchGate: clasificadores 1X2](https://www.researchgate.net/figure/Classifying-algorithms-selected-for-predicting-1-X-2-type-bets_tbl4_262395354)
  - [arXiv 2605.16066](https://arxiv.org/pdf/2605.16066)
  - [arXiv 2309.14807](https://arxiv.org/pdf/2309.14807)
  - [arXiv 2403.07669](https://arxiv.org/pdf/2403.07669)
  - [Springer 2024](https://link.springer.com/article/10.1007/s10994-024-06608-w)
  - [Springer 2025](https://link.springer.com/article/10.1007/s10994-025-06783-4)
  - [FiveThirtyEight](https://fivethirtyeight.com/features/how-well-did-our-sports-predictions-hold-up-during-a-year-of-chaos/)
  - [Soccermatics](https://soccermatics.medium.com/why-fivethirtyeight-predictions-dont-beat-prediction-markets-9d619b8c1c1e)
- Ligas, mercados y sesgo favorito–longshot:
  - [Tipstrr](https://tipstrr.com/articles/profitable-football-betting-on-lower-leagues)
  - [Betting-Forum](https://www.betting-forum.com/threads/which-betting-markets-are-most-efficient.46866/)
  - [TipsterCompetition](https://tipstercompetition.com/article/best-leagues-for-betting-odds-compare-bookmaker-margins-find-value)
  - [TipManTips](https://www.tipmantips.com/news/best-leagues-for-btts/)
  - [Soccer-Rating](https://www.soccer-rating.com/news/soccer-betting-which-leagues-are-profitable)
  - [BetTipsCompare](https://bettipscompare.com/prediction-performance-tracker)
  - [Caanberry: mercados](https://caanberry.com/which-football-betting-markets-are-most-profitable/)
  - [arXiv 1910.08858](https://arxiv.org/pdf/1910.08858)
  - [Inbetsment](https://inbetsment.com/en/blog/types-of-tipsters-and-their-advantages-disadvantages-current-situation-of-limitations/117)
  - [SSRN: Sestovic](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3035848)
  - [ResearchGate: FLB 2021](https://www.researchgate.net/publication/351985837_Favorite-Longshot_Bias_and_Market_Efficiency_in_the_Soccer_Betting_Market)
  - [Universidad de Reading](https://www.reading.ac.uk/web/files/economics/emdp202003.pdf)
  - [Academia.edu: FLB en el Reino Unido](https://www.academia.edu/5755424/The_Favourite_Longshot_Bias_and_Market_Efficiency_in_UK_Football_Betting)
  - [Wikipedia: sesgo favorito–longshot](https://en.wikipedia.org/wiki/Favourite-longshot_bias)
