# Códigos de ligas (football-data.co.uk)

## Ligas principales (temporada europea, ago–may)
| Código | Liga | Código | Liga |
|---|---|---|---|
| E0 | Inglaterra – Premier League | SP1 | España – La Liga |
| E1 | Inglaterra – Championship | SP2 | España – Segunda |
| E2 | Inglaterra – League One | I1 | Italia – Serie A |
| E3 | Inglaterra – League Two | I2 | Italia – Serie B |
| SC0 | Escocia – Premiership | F1 | Francia – Ligue 1 |
| D1 | Alemania – Bundesliga | F2 | Francia – Ligue 2 |
| D2 | Alemania – 2. Bundesliga | N1 | Países Bajos – Eredivisie |
| B1 | Bélgica – Pro League | P1 | Portugal – Primeira Liga |
| T1 | Turquía – Süper Lig | G1 | Grecia – Super League |

## Ligas extra (un archivo con todas las temporadas)
| Código | Liga | Código | Liga |
|---|---|---|---|
| MEX | México – Liga MX | USA | Estados Unidos – MLS |
| BRA | Brasil – Serie A | ARG | Argentina – Liga Profesional |
| JPN | Japón – J1 League | CHN | China – Super League |
| AUT | Austria – Bundesliga | SWZ | Suiza – Super League |
| DNK | Dinamarca – Superliga | NOR | Noruega – Eliteserien |
| SWE | Suecia – Allsvenskan | FIN | Finlandia – Veikkausliiga |
| IRL | Irlanda – Premier Division | POL | Polonia – Ekstraklasa |
| ROU | Rumania – Liga I | RUS | Rusia – Premier League |

## Solo en ESPN (resultados y estadísticas de ESPN, sin cuotas)
| Código | Competición | Notas |
|---|---|---|
| SAU | Arabia Saudita – Saudi Pro League | temporada ago–may |
| UCL | UEFA Champions League | modelo conjunto europeo (`scripts/europa.py`) |

**Champions League (UCL)**: `fetch_data.py --league UCL` arma un conjunto con 15 ligas
domésticas europeas (E0, SP1, I1, D1, F1, N1, P1, B1, T1, SC0, G1, AUT, SWZ, DNK, NOR) más
todos los partidos de Champions, Europa League y Conference League. Los cruces europeos
ponen a los equipos de todas las ligas en una misma escala. El backtest y los totales
(más/menos, córners, faltas…) usan solo los partidos de Champions. Tarda unos minutos la
primera vez (reutiliza las ligas descargadas en las últimas 20 horas). Los equipos sin liga
doméstica en el conjunto (Qarabag, Slavia, Shakhtar…) solo tienen partidos europeos:
advertir mayor incertidumbre.

Los nombres de equipos siguen la convención de football-data (en inglés y a veces
abreviados: "Man United", "Ath Madrid", "Club America"). Los scripts hacen búsqueda
difusa, así que "america", "Atletico" o "man utd" funcionan; si hay ambigüedad, el
script muestra la lista de equipos.
