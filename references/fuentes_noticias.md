# Fuentes de noticias por idioma (bajas, rotaciones, cambios de entrenador y de sistema)

Para el paso 4 de la tarea programada (`ajustes.json`) y el paso 6 de SKILL.md. Busca en el idioma
del club: la prensa local publica antes y con más detalle que la internacional. El buscador
devuelve muchas veces temporadas pasadas, así que añade el rival y «2026» o el mes, y confirma
siempre la fecha de la nota abriéndola (WebFetch) antes de usarla.

## Cómo clasificar (`estado`)
- **confirmada**: comunicado oficial del club, la liga, la UEFA o la federación nacional (por
  ejemplo, un jugador que se retira lesionado de la selección), o el entrenador en rueda de
  prensa o en declaraciones después del partido.
- **probable**: prensa local fiable que cita el entrenamiento o el parte médico sin una
  declaración oficial; declaraciones de una fecha anterior a un aplazamiento.
- **duda**: el jugador es duda según el entrenador o la prensa.
- **rumor**: agregadores (FotMob, Sportsdunia, webs de pronósticos o apuestas como Tipsterio o
  Pensebet), redes sociales y webs de fichajes. Sirven para saber qué buscar, no como fuente.

## Términos de búsqueda por idioma
| Idioma | Bajas / lesión | Convocatoria | Rueda de prensa | Rotación / once |
|---|---|---|---|---|
| Español | bajas, lesionado, sancionado | convocatoria, convocados | rueda de prensa | rotaciones, once, alineación |
| Inglés | team news, injury, suspended | squad | press conference | rotation, starting XI |
| Alemán | Ausfälle, verletzt, gesperrt | Kader | Pressekonferenz | Rotation, Startelf, Aufstellung |
| Italiano | indisponibili, infortunio, squalificato | convocati | conferenza stampa | turnover, formazione |
| Francés | absents, blessé, suspendu | groupe | conférence de presse | rotation, compo, onze |
| Portugués | lesionados, castigado, desfalques | convocados | conferência de imprensa / coletiva | rotação, onze, escalação |
| Neerlandés | blessures, geschorst | selectie | persconferentie | basisopstelling |
| Danés | skader, afbud, karantæne | trup | pressemøde | startopstilling |
| Noruego | skader, karantene | tropp | pressekonferanse | startoppstilling |
| Sueco | skador, avstängd | trupp | presskonferens | startelva |
| Turco | sakat, cezalı | kadro | basın toplantısı | ilk 11, rotasyon |
| Griego | τραυματίες, τιμωρημένοι | αποστολή | συνέντευξη Τύπου | ενδεκάδα |
| Checo | zranění, absence | nominace | tisková konference | základní sestava |
| Polaco | kontuzje, zawieszony | kadra meczowa | konferencja prasowa | skład |
| Croata / serbio | ozljede / povrede, suspenzija | popis igrača | konferencija za medije | sastav |
| Árabe | إصابة، غياب، إيقاف | قائمة | مؤتمر صحفي | التشكيلة |

## Medios por país o liga
- **España (LaLiga, Copa del Rey):** web y redes del club, rfef.es (horarios y aplazamientos de
  Copa), Marca, AS, Mundo Deportivo, Sport, Relevo, El Gol Digital, Jornada Perfecta,
  FútbolFantasy y Comuniate (partes médicos y onces probables), la prensa regional del club.
- **Inglaterra (Premier, Carabao):** web del club, BBC Sport, Sky Sports, The Athletic,
  Guardian, Express & Star (Villa), Manchester Evening News, Liverpool Echo y Sports Mole
  (previas con bajas).
- **Italia:** Gazzetta dello Sport, Corriere dello Sport, Tuttosport, Sky Sport Italia,
  Calciomercato y la web del club (inter.it, asroma.com).
- **Alemania:** Kicker, Sport1, Bild, transfermarkt.de (Verletzungen), dpa (en
  zdfheute/regionales) y la web del club (fcbayern.com, bvb.de, vfb.de).
- **Francia:** L'Équipe, RMC Sport, Foot Mercato, Le Parisien y la prensa del club
  (Culture PSG, La Voix du Nord para Lille y Lens).
- **Países Bajos / Bélgica:** Voetbal International, AD, De Telegraaf, NOS, Ajax Showtime,
  FC Update, Voetbalprimeur; Sporza, HLN, Het Nieuwsblad, Truiensnieuws (STVV), Walfoot.
- **Portugal:** A Bola, Record, O Jogo, Maisfutebol, RTP.
- **Dinamarca / Noruega / Suecia:** Tipsbladet, BT, Ekstra Bladet, Indkast; VG, Dagbladet,
  NRK, Bergens Tidende (Brann), Avisa Nordland (Bodø/Glimt), Stavanger Aftenblad (Viking);
  Fotbollskanalen, Expressen, Aftonbladet.
- **Turquía:** Fanatik, beIN Sports TR, A Spor, Fotomaç, Sabah, Habertürk.
- **Grecia / Chipre:** Gazzetta.gr, SDNA, Sport24, Novasports.
- **Europa Central y del Este:** iSport y Sport.cz (Chequia), Przegląd Sportowy (Polonia),
  Sportske novosti y Index (Croacia), Mozzart Sport (Serbia), Nemzeti Sport (Hungría),
  Gazeta Sporturilor (Rumanía).
- **México / EE. UU.:** Récord, ESPN Deportes, TUDN, Mediotiempo; MLSsoccer.com y el informe
  oficial de disponibilidad de la MLS, The Athletic.
- **Arabia Saudí:** Arriyadiyah, Al-Riyadiya, Okaz, SPL (spl.com.sa) y las cuentas oficiales
  de los clubes en X.
- **UEFA (UCL, UEL, UECL):** uefa.com (previas oficiales con bajas y suspendidos), la lista
  de jugadores inscritos y la prensa local de cada club.

## Orden práctico
1. Partidos sin cuotas (fuente «modelo»): busca en el idioma de **los dos** clubes y en la web
   oficial; abre la nota para fijar `publicado`.
2. Copas nacionales: revisa aplazamientos y nombres de rival (ESPN a veces confunde clubes
   de categoría inferior, por ejemplo «Tarazona» por CD Tarancón).
3. Partidos con cuotas: solo bajas de titulares o cambios de entrenador, como nota.
