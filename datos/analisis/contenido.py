# Análisis experto partido a partido (redactado el 18-nov-2026 con datos del modelo, tabla, calendario y bajas
# publicadas hasta el 18-nov). Claves: "Local|Visitante" con los nombres del dashboard.
A = {}

# ---------------- LaLiga, jornada 13 ----------------
A["Athletic Club|Espanyol"] = dict(
    tag="Dos equipos sin su nueve",
    ctx="Athletic (7º, 16 pts, un partido menos) llega invicto en sus últimos tres y con 13 días de descanso; Espanyol (13º) ganó solo uno de sus últimos cinco. Ninguno juega entre semana: no hay rotación.",
    bajas="Athletic: Guruzeta y Maroan Sannadi (sus dos delanteros centro) y Egiluz; dudas Aitor Paredes y Nico Serrano. Espanyol: Kike García, su referencia arriba; dudas Jofre Carreras y Urko.",
    lectura="San Mamés pesa y el mercado da 65% al Athletic, pero los dos equipos pierden a su nueve. Eso empuja hacia un partido corto: más de 2.5 apenas 48%. Athletic gana más por control que por pegada; un 1-0 o 2-0 es el guion más probable.",
    riesgo="Que Athletic no convierta su dominio sin delantero centro: el empate (21%) es la amenaza real, más que una victoria del Espanyol (14%).",
    rot="baja")
A["Alavés|Deportivo La Coruña"] = dict(
    tag="El partido con más empate de la jornada",
    ctx="Alavés (12º) ganó uno de sus últimos ocho y cayó a la zona baja de la tabla; Deportivo (9º) es el rey del empate: seis en 12 jornadas. Partido de media tabla sin presión europea.",
    bajas="Alavés: Facundo Garcés (cruzado, hasta abril) y Mikel Rodríguez, ambos de larga duración. Deportivo: recupera a Bright Ede y Zakaria Eddahchouri tras el parón.",
    lectura="Las casas ven al Alavés favorito (43%), pero es la cuota más pareja de la jornada: el empate (29%) es el más alto de las 20 jornadas que reviso aquí. Con Garcés fuera, la defensa local pierde a su central titular, y el Deportivo recupera ataque. Menos de 2.5 goles: 54%.",
    riesgo="Partido de pocas ocasiones: cualquier selección de ganador aquí es de riesgo alto.",
    rot="baja")
A["Rayo Vallecano|Valencia"] = dict(
    tag="Rayo con la defensa en cuadro contra el peor ataque",
    ctx="Rayo (14º, un partido menos) y Valencia (19º, en descenso) se juegan aire. El Valencia lleva solo 8 goles en 12 jornadas, el peor registro de la liga junto al Getafe, y su necesidad es mayor.",
    bajas="Rayo: Batalla (portero), Luiz Felipe y Álvaro García, más un sancionado; dudas Kumbulla y Óscar Valentín. Valencia: Diego López, Sergi Canós, Jesús Vázquez y Otorbi; duda Umar Sadiq, su principal delantero.",
    lectura="El Rayo es favorito (50%) en Vallecas, pero pierde portero y central titulares. Lo que lo sostiene es el Valencia: si Sadiq no llega, al visitante le cuesta mucho generar. «Rayo o empate» se da el 76% de las veces según el modelo y las casas.",
    riesgo="Un error de la defensa improvisada del Rayo en un partido cerrado. Valencia necesita puntuar y eso lo puede volver más agresivo.",
    rot="baja")
A["Sevilla|Betis"] = dict(
    tag="Derbi con el Betis entre dos frentes",
    ctx="Betis (4º, 26 pts) llega mucho mejor que el Sevilla (6º, 18 pts), pero el martes viaja a Bratislava por la Champions. Ese rival es el colista con 0 puntos, así que, si alguien rota, será allí y no en el derbi.",
    bajas="Sevilla: Miguel Sierra y Alfon; duda Marcão. Betis: dudas Cucho Hernández y Morante.",
    lectura="El mercado pone al Betis favorito (40% contra 33%), y el modelo coincide: su Elo es claramente superior. Pero el derbi comprime las diferencias: empate 27% y ambos marcan 56%. Es un clásico de alta tensión: espera más amarillas que en un partido normal.",
    riesgo="Expulsiones y ritmo de derbi. Si Cucho Hernández no juega, el Betis pierde su mejor finalizador.",
    rot="baja (Betis guarda la rotación para Bratislava)")
A["Real Madrid|Celta de Vigo"] = dict(
    tag="Madrid sin su mediocampo titular ante un Celta que piensa en Europa",
    ctx="Madrid (2º) suma cinco victorias seguidas y recibe al PSV el martes, aunque ya tiene 12 puntos en Champions. Celta (11º) es el equipo de los empates (7 en 12) y juega Europa League el jueves ante el Bournemouth.",
    bajas="Madrid: Rodrygo (hasta enero), Raúl Asencio, Tchouaméni (inicios de diciembre) y Bernardo Silva (1-2 semanas); Mendy ya entrena. Celta: Borja Iglesias, Starfelt, Álvaro Núñez, El-Abdellaoui y Miguel Román; duda Ilaix Moriba.",
    lectura="82% de victoria local. Al Madrid le faltan dos mediocampistas de control, pero el Celta llega con la plantilla diezmada y con un partido europeo el jueves, así que puede reservar a alguno. El escenario favorece una victoria cómoda del Madrid: se esperan 2.3 goles suyos contra 0.8.",
    riesgo="Que el Celta se cierre como en sus siete empates y el partido se atasque. Con probabilidad tan alta, el margen de error está en el marcador, no en el ganador.",
    rot="media (Celta, por la Europa League del jueves)")
A["Barcelona|Villarreal"] = dict(
    tag="El Villarreal tiene la cabeza en Praga",
    ctx="Barça (1º, 48 goles en 12) visita al Sabah en Bakú el miércoles, el rival más débil de su fase. El Villarreal (8º) está casi eliminado en Champions (3 pts) y el miércoles se juega la vida ante el Slavia.",
    bajas="Barça: Cubarsí (1-2 semanas), Rodri (inicios de diciembre), Bardghji, Xavi Espart y Juan Hernández; dudas De Jong, Koundé y Dani Olmo. Villarreal: Foyth, Gerard Moreno y Akhomach; duda Diatta.",
    lectura="80% local. El dato de contexto que más pesa: el Villarreal tiene un partido mucho más importante cuatro días después y bajas en ataque, así que es probable que dosifique. El Barça sin Cubarsí concede algo más: ambos marcan 56%, más de 2.5 goles 57%.",
    riesgo="La defensa del Barça sin Cubarsí. El Villarreal sigue teniendo gol aunque rote.",
    rot="alta (Villarreal)")
A["Racing de Santander|Real Sociedad"] = dict(
    tag="Partido de goles: la peor defensa contra una Real en racha",
    ctx="Racing (10º) recibió 30 goles, la peor defensa de la liga. La Real (5º) ganó cuatro de sus últimos cinco y el jueves va a Londres a jugar con el Crystal Palace por la Europa League.",
    bajas="Racing: Mantilla (lesión grave) y Andrés Martín, su jugador más desequilibrante. Real Sociedad: Odriozola y Barrenetxea; dudas Mamadou Sarr y Aihen Muñoz.",
    lectura="La Real es favorita (47%). Es el partido con más goles esperados de la jornada en LaLiga (3.6): más de 2.5 al 58% y ambos marcan al 60%. Sin Andrés Martín, al Racing le cuesta más marcar, pero su defensa sigue concediendo.",
    riesgo="Rotación parcial de la Real pensando en el jueves, y el ritmo del Racing en casa.",
    rot="media (Real Sociedad)")
A["Osasuna|Málaga"] = dict(
    tag="Osasuna recupera a sus creativos ante el colista",
    ctx="Málaga es último: cero victorias, 5 puntos y 9 goles en 12. Osasuna (16º) está a un punto del descenso y es el equipo de la jornada con más en juego según la simulación de la tabla.",
    bajas="Osasuna: Aitor Fernández (portero) y un sancionado; vuelven Romain Del Castillo y Aimar Oroz. Málaga: Aarón Ochoa, Moussa Diarra, Julen Lobete y Rafita; duda Juan Cruz.",
    lectura="54% local. La vuelta de Del Castillo y Oroz es la mejor noticia del Osasuna en semanas, y el Málaga llega con cuatro bajas. El contexto empuja hacia el local más de lo que dice la cuota. «Osasuna o empate»: 79%.",
    riesgo="Osasuna encajó 23 goles y su portero titular no juega. La necesidad también puede pesarle en casa.",
    rot="baja")
A["Getafe|Atlético de Madrid"] = dict(
    tag="Partido corto con el Atlético mirando al miércoles",
    ctx="Atlético (3º) vuelve de la Champions en apuros: es 23º con 4 puntos y el miércoles recibe al Viking en un partido que no puede perder. Getafe (15º) tiene el peor ataque de la liga (8 goles) y juega Conference el jueves.",
    bajas="Atlético: Lookman (hasta enero), Grimaldo (enfermedad) y Pubill; duda Cuti Romero. Getafe: Juanmi Jiménez y Uche; duda Zaid Romero.",
    lectura="60% visitante. Es el partido con menos goles esperados de la jornada: más de 2.5 solo 44%. Con Grimaldo y Pubill fuera, el Atlético pierde carrileros, y Simeone puede dosificar pensando en el Viking. Eso hace al empate (24%) un riesgo real.",
    riesgo="Un 0-0 o 1-0 de pizarra. El Getafe vive de partidos cortos en casa.",
    rot="media (Atlético)")
A["Levante|Elche"] = dict(
    tag="Duelo directo por la permanencia",
    ctx="Levante (17º, 11 pts) contra Elche (18º, 10 pts): el que pierda se hunde. Ninguno juega entre semana. Es el cierre de la jornada, el lunes.",
    bajas="Levante: duda Manu Sánchez. Elche: sin Marc Aguado, pero recupera a Lemar, Sangaré y Gonzalo Villar.",
    lectura="Levante 44%, Elche 29%. La vuelta de tres titulares del Elche acorta la distancia más de lo que muestra la cuota. Ambos marcan 55%: los dos defienden mal.",
    riesgo="Partido de nervios: empate 27% y resultado muy abierto. Riesgo alto para cualquier selección de ganador.",
    rot="baja")

# ---------------- Premier League, jornada 11 ----------------
A["Manchester City|Fulham"] = dict(
    tag="City en mala racha, con dudas atrás y el Napoli el martes",
    ctx="City (3º) perdió tres de sus últimos cinco. Abre la jornada a las 12:30 en Inglaterra, justo después del parón, y el martes recibe al Napoli en Champions. Fulham es 15º.",
    bajas="City: Semenyo (hasta mediados de diciembre); dudas Guéhi y Khusanov, que dejaron sus selecciones. Fulham: Cairney; duda Ryan King.",
    lectura="69% local. Si faltan Guéhi y Khusanov, el City pierde dos centrales y el Fulham tiene más opciones de marcar: ambos marcan 55%. La victoria sigue siendo lo más probable, pero el horario temprano tras el parón ha dado sustos.",
    riesgo="La defensa del City y su racha negativa.",
    rot="media (City, Champions el martes)")
A["Bournemouth|Nottingham Forest"] = dict(
    tag="Bournemouth en forma contra un Forest tocado",
    ctx="Bournemouth (7º) ganó cuatro de sus últimos cinco y el jueves visita al Celta en Europa League. Forest (16º) solo ganó uno de cinco.",
    bajas="Bournemouth: Toth, Alex Araujo y Juanlu Sánchez. Forest: Dominguez (hasta finales de diciembre); Schlager y Neco Williams volvieron lesionados de sus selecciones; Savona ya entrena.",
    lectura="50% local, y el contexto lo respalda: la racha es buena y al Forest le pueden faltar un lateral y un mediocentro. «Bournemouth o empate»: 76%.",
    riesgo="Cierta dosificación del Bournemouth antes de viajar a Vigo.",
    rot="baja")
A["Aston Villa|Sunderland"] = dict(
    tag="Sunderland pierde a Xhaka",
    ctx="Villa (10º) es irregular en Premier pero va bien en Champions (6º) y el martes juega en Estambul. Sunderland (19º) está en descenso y juega Europa League el jueves.",
    bajas="Villa: Matty Cash (conmoción, casi descartado), Manzambi (gemelo) y Onana (larga duración); Wan-Bissaka vuelve y Ruggeri está cerca. Sunderland: Xhaka (gemelo, la más seria), Brobbey, Ballard, Diarra y Mundle; vuelve Alderete.",
    lectura="53% local. Sin Xhaka, el Sunderland pierde a su organizador y a su líder. Con cinco bajas y viajes europeos, el contexto empuja al Villa por encima de lo que dice la cuota.",
    riesgo="El Villa empató tres de sus últimos cinco en liga y puede guardar algo para Estambul.",
    rot="media (Villa)")
A["Chelsea|Leeds"] = dict(
    tag="Chelsea irregular y sin su nueve",
    ctx="Chelsea (5º) alterna victorias y derrotas. Leeds (9º) tiene la segunda mejor defensa de la Premier (8 goles en contra).",
    bajas="Chelsea: Reece James y Lacroix (hasta Año Nuevo), Hato, Gittens y Acheampong; João Pedro, su delantero, sigue en duda; Caicedo volvió enfermo de la selección. Leeds: Joseph; dudas Stach y Rodon.",
    lectura="50% local. Si no están João Pedro ni Caicedo, el Chelsea pierde a su goleador y a su ancla, y el Leeds sabe cerrarse. El empate (25%) es más amenaza de lo habitual en Stamford Bridge.",
    riesgo="Partido trabado. El Leeds de Farke encaja poco.",
    rot="baja")
A["Coventry|Crystal Palace"] = dict(
    tag="Final por no descender, y el Palace cambia de técnico",
    ctx="Coventry (17º, 9 pts) contra Crystal Palace (20º, 7 pts, cuatro derrotas seguidas). El Palace despide a su técnico y juega Europa League el jueves ante la Real Sociedad.",
    bajas="Coventry: Amenda y Wright (hasta diciembre); se esperan Bobby Thomas y Onyeka. Palace: Mateta sancionado (segundo de tres partidos), Riad; Sarr y Tomiyasu podrían volver; lo de Strand Larsen parece precaución.",
    lectura="Casi parejo: 39% local, 34% visitante. Sin Mateta, el Palace pierde su gol, y el cambio de técnico añade incertidumbre en los dos sentidos. Es el partido más imprevisible de la Premier esta jornada.",
    riesgo="Muy alto en cualquier dirección. No hay favorito claro.",
    rot="media (Palace)")
A["Tottenham|Ipswich"] = dict(
    tag="Spurs con el ataque en la enfermería",
    ctx="Tottenham (11º) ganó tres de sus últimos cinco. Ipswich (14º) llega sin problemas físicos, pero ha encajado 20 goles.",
    bajas="Spurs: Simons y Odobert (rodilla) y Tel (Aquiles); Mudryk, Bergvall y Savinho apuntan a volver, a confirmar por De Zerbi; duda el portero Dubravka. Ipswich: sin bajas; Lukic ya está bien.",
    lectura="62% local. Que vuelvan o no Mudryk y Savinho decide cuánto ataque tiene el Spurs. Con la defensa del Ipswich, el gol debería llegar: ambos marcan 58% y más de 2.5 al 58%.",
    riesgo="Si no vuelve ninguno de los tres, el Spurs tiene muy poca pólvora.",
    rot="baja")
A["Newcastle|Arsenal"] = dict(
    tag="El líder sin Saka y quizá sin Zubimendi",
    ctx="Arsenal es líder (27 pts) con cinco victorias seguidas y solo 5 goles en contra; el martes recibe al Dortmund. Newcastle (12º) ganó uno de sus últimos cinco.",
    bajas="Arsenal: Saka (hasta finales de noviembre o diciembre); Zubimendi se retiró con molestias en el isquiotibial con España, la preocupación nueva; Dowman cumple sanción. Newcastle: Joelinton y Jaouen; Nico González y Willock enfermos; vuelve Ramsey.",
    lectura="61% visitante. El Arsenal sin Saka y sin Zubimendi pierde desborde y control en un campo difícil. Al Newcastle también le faltan tres titulares de su mediocampo. Lo más probable es una victoria corta del Arsenal: se esperan 1.6 goles suyos contra 0.9.",
    riesgo="Que falte Zubimendi. Sin él, el Arsenal pierde su mejor salida bajo presión ante el Newcastle.",
    rot="media (Arsenal, Champions el martes)")
A["Hull|Brighton"] = dict(
    tag="Brighton, segundo, pero con las bandas vacías",
    ctx="Brighton (2º, 26 goles a favor) visita a un Hull (13º) que empata mucho: cinco empates en 10. El jueves, Brighton juega Conference League.",
    bajas="Brighton: Mitoma (una o dos semanas más), Ferguson, Struijk; Minteh salió cojeando con Gambia, Hadjam se fue de la concentración de Argelia, y hay dudas sobre Azeez, Tzimas, Chema Andrés y Yohanna. Hull: Targett, Matazo y Ansah; vuelve Crooks; Morita y Belloumi podrían volver; Mendy está en duda.",
    lectura="63% visitante. Sin Mitoma ni Minteh, el Brighton pierde sus dos extremos, que son la base de su ataque. El 63% del mercado me parece algo optimista: el contexto acerca al Hull.",
    riesgo="Rotación para el jueves y la falta de extremos. El Hull es incómodo en casa.",
    rot="media (Brighton)")
A["Liverpool|Manchester United"] = dict(
    tag="Clásico con el United en descenso",
    ctx="Liverpool (4º) recibe a un United 18º, en zona de descenso con solo una victoria en 10. Los dos juegan Champions el miércoles: el Liverpool en Brujas y el United en Lisboa, donde se juega mucho.",
    bajas="Liverpool: duda Van Dijk (una molestia), duda Gravenberch (talón), fuera Ekitike, Bradley y Leoni; Frimpong ya entrena. United: Baleba, Ugarte y Sesko; Dorgu tocado; Shaw y Rashford, cerca; Maguire debería llegar; vuelve Lisandro Martínez.",
    lectura="55% local. Es el partido con más goles esperados de la Premier (3.3): más de 2.5 y ambos marcan, 60% cada uno. Si falta Van Dijk, la defensa del Liverpool baja mucho. El United está en crisis, pero los clásicos igualan.",
    riesgo="La volatilidad del clásico y la duda de Van Dijk. Una expulsión cambia todo.",
    rot="baja (los dos priorizan el clásico)")
A["Brentford|Everton"] = dict(
    tag="Brentford sin su goleador",
    ctx="Everton (6º) llega con dos victorias seguidas, sin lesionados y con 17 días de descanso. Brentford (8º) cierra la jornada el lunes.",
    bajas="Brentford: Igor Thiago, sancionado tres partidos, y es su goleador; Hickey y Collins son preocupaciones nuevas; Furo, fuera; vuelven Henry y Carvalho. Everton: sin lesionados; Grealish podría regresar tras su sanción disciplinaria.",
    lectura="46% local, 28% visitante. La sanción de Thiago es la noticia clave. El mercado la descuenta en parte, pero el Everton completo y descansado merece más de 28%. Lo veo cerca de un partido parejo.",
    riesgo="El gol del Brentford sin Thiago.",
    rot="baja")

# ---------------- Champions League, jornada 5 (de 8) ----------------
A["Bodo/Glimt|LASK"] = dict(
    tag="Bodø, obligado a ganar en su césped artificial",
    ctx="Bodø/Glimt es 25º con 4 puntos, justo fuera de la zona de play-off: es el partido con más importancia para el local de toda la jornada. Su liga ya terminó, así que llega con 21 días sin competir. LASK es 16º con 6 puntos.",
    bajas="Bodø: Evjen y Mikkelsen vuelven de lesiones. LASK: sin bajas reportadas.",
    lectura="63% local. Césped artificial, frío del Ártico y necesidad: el factor campo es enorme aquí. Es partido de goles: más de 2.5 al 64%.",
    riesgo="La falta de ritmo del Bodø, que hace tres semanas que no compite.",
    rot="baja")
A["Galatasaray|Aston Villa"] = dict(
    tag="Galatasaray sin seis titulares",
    ctx="Galatasaray es 18º con 6 puntos y Villa 6º con 9. El Villa viene de jugar el sábado en liga y viaja a Estambul.",
    bajas="Galatasaray: Osimhen, Rafael Leão, Sallai, Batrakov, Davinson Sánchez y el portero Çakır. Villa: Cash y Manzambi; Onana, de larga duración.",
    lectura="Parejo en la cuota (37% contra 38%), pero el Galatasaray pierde a sus dos delanteros estrella y a su portero titular. Me inclino por el Villa más de lo que dice el mercado, aunque el ambiente del estadio pesa. Más de 2.5: 64%.",
    riesgo="El ambiente de Estambul, y un Villa que ha sido irregular fuera de casa en liga.",
    rot="baja")
A["Arsenal|Borussia Dortmund"] = dict(
    tag="La mejor defensa contra un Dortmund sin Guirassy",
    ctx="Arsenal es 3º con 10 puntos y el Dortmund 12º con 9. Para el Arsenal ganar es casi asegurar los octavos directos.",
    bajas="Arsenal: Saka; hay que confirmar a Zubimendi tras el sábado. Dortmund: Guirassy, su goleador, en duda; Anton en duda; Chukwuemeka y Lerma fuera; Emre Can vuelve.",
    lectura="69% local. Si Guirassy no juega, al Dortmund le falta su principal fuente de gol contra la defensa menos goleada de Europa: se esperan 0.7 goles visitantes. El escenario natural es una victoria del Arsenal con portería a cero.",
    riesgo="El cansancio del Arsenal después de St James' Park, y que el Dortmund pegue a la contra.",
    rot="baja")
A["Como|AEK"] = dict(
    tag="El Como goleador contra un AEK desesperado",
    ctx="Como es 4º con 9 puntos y 19 goles, el segundo mejor ataque del torneo. AEK es 29º con 3 puntos y necesita ganar para seguir vivo.",
    bajas="Sin bajas relevantes reportadas en ninguno de los dos.",
    lectura="71% local. El AEK tiene que arriesgar y eso le abre espacios al Como: es un guion de victoria local con goles.",
    riesgo="Bajo. El mayor riesgo es un AEK con nada que perder.",
    rot="baja")
A["Feyenoord|Porto"] = dict(
    tag="Final anticipada: el que pierda queda casi fuera",
    ctx="Los dos tienen 3 puntos, en zona de eliminación (Porto 26º, Feyenoord 32º). La importancia es altísima para ambos y el empate no le sirve a ninguno.",
    bajas="Sin bajas reportadas en las fuentes consultadas.",
    lectura="Casi parejo: Porto 40%, Feyenoord 35%. Como el empate no le sirve a nadie, ambos van a buscar el partido: más de 2.5 al 60%. El Porto es mejor equipo (su Elo es superior), pero De Kuip pesa.",
    riesgo="Muy alto. Es un partido abierto sin favorito claro.",
    rot="baja")
A["Manchester City|Napoli"] = dict(
    tag="Napoli llega desmantelado",
    ctx="City es 7º con 9 puntos. El Napoli es 27º con 3 puntos y necesita ganar.",
    bajas="Napoli: Di Lorenzo, Lobotka, Badiashile y Alisson Santos fuera; Buongiorno en duda; Rafa Marín, sancionado. Antes ya se dudaba de De Bruyne y Højlund. City: Semenyo; duda Guéhi.",
    lectura="76% local. El Napoli puede llegar sin su capitán, sin su mediocentro y con media defensa nueva. Es el partido de la jornada donde más claro está el favorito por bajas: se esperan 2.1 goles del City.",
    riesgo="Que el City siga en baja forma. En liga perdió tres de sus últimos cinco.",
    rot="baja")
A["RB Leipzig|Lens"] = dict(
    tag="Dos colistas, y el Lens es la peor defensa",
    ctx="Los dos tienen 3 puntos. El Lens encajó 16 goles en 4 partidos. El Leipzig necesita ganar para seguir con opciones.",
    bajas="Sin bajas reportadas en las fuentes consultadas.",
    lectura="66% local. Se esperan 3.5 goles, de los más altos de la jornada: más de 2.5 al 66% y ambos marcan 61%.",
    riesgo="El Leipzig también es frágil atrás.",
    rot="baja")
A["Real Madrid|PSV"] = dict(
    tag="Madrid casi clasificado; PSV obligado",
    ctx="Madrid lleva 12 puntos de 12. El PSV es 24º con 4 y necesita ganar. El Madrid viene de recibir al Celta el sábado.",
    bajas="Madrid: Tchouaméni, Bernardo Silva y Rodrygo. PSV: Plea (hasta enero) y Nagalo (toda la temporada); Schouten, día a día.",
    lectura="79% local. El PSV tiene que salir a buscarlo y eso da goles en los dos arcos: más de 2.5 al 69% y ambos marcan 62%. El Madrid puede rotar algo con 12 puntos, pero en el Bernabéu sigue siendo muy favorito.",
    riesgo="Que el Madrid rote más de lo esperado. El PSV llega con ataque.",
    rot="media (Madrid)")
A["Slovan Bratislava|Betis"] = dict(
    tag="El colista contra un Betis que viene del derbi",
    ctx="Slovan tiene 0 puntos y −16 de diferencia de goles. El Betis es 11º con 9 puntos y llega del derbi del sábado.",
    bajas="Betis: hay que confirmar a Cucho Hernández y Morante tras el derbi.",
    lectura="77% visitante. Es el partido más sencillo del Betis en la fase, y su técnico puede rotar sin mucho riesgo. Se esperan 2.5 goles del Betis contra 0.9.",
    riesgo="El cansancio del derbi, y la rotación si el Betis sale con un once muy cambiado.",
    rot="alta (Betis)")
A["Sabah FK|Barcelona"] = dict(
    tag="Viaje largo a Bakú para un Barça que rotará",
    ctx="Sabah es 31º con 3 puntos. El Barça es 5º con 9 y viene de recibir al Villarreal el domingo. El viaje a Azerbaiyán es el más largo de su fase.",
    bajas="Barça: Cubarsí, Rodri, Bardghji, Espart y Juan Hernández; a confirmar De Jong, Koundé y Olmo.",
    lectura="89% visitante, la probabilidad más alta de toda la jornada. Aun con rotaciones, el Barça debería ganar con holgura: se esperan 3.6 goles suyos.",
    riesgo="Solo el exceso de rotación o la relajación. El Sabah marca en casa: ambos marcan 58%.",
    rot="alta (Barcelona)")
A["Slavia Prague|Villarreal"] = dict(
    tag="Partido de vida o muerte para el Villarreal",
    ctx="El Villarreal es 28º con 3 puntos y, si no gana, queda prácticamente eliminado. El Slavia (34º, 1 punto) también está al límite.",
    bajas="Villarreal: Foyth, Gerard Moreno y Akhomach fuera; Diatta en duda. Slavia: Piták en duda; Ogbu y Ouanda vuelven.",
    lectura="44% visitante. Las bajas ofensivas del Villarreal y lo difícil que es jugar en Praga hacen que lo vea más cerca de un partido parejo que el mercado. Más de 2.5: 65%.",
    riesgo="Alto. Un Villarreal sin delanteros titulares y con presión.",
    rot="baja (el Villarreal pone a sus titulares aquí)")
A["PSG|Roma"] = dict(
    tag="PSG sin media docena de titulares ante una Roma obligada",
    ctx="El PSG va líder con 12 puntos y casi clasificado: su importancia es la más baja de la jornada. La Roma es 20º con 4 puntos y necesita puntuar.",
    bajas="PSG: Dembélé, Marquinhos, Nuno Mendes y Akliouche fuera, y Kvaratskhelia toda la temporada. Roma (lista de Sky del 18 nov): Pellegrini y Rensch; Gollini, muy en duda. Una nota anterior hablaba de Koné, Dybala y Svilar lesionados, pero la lista más reciente no lo confirma.",
    lectura="72% local. Al PSG le faltan cinco titulares y le falta incentivo, y la Roma tiene más que ganar. Aun así, el PSG tiene plantilla de sobra. La Roma llega con el mejor ataque de la Serie A (31 goles) y casi completa. Me parece un partido algo más parejo de lo que dice la cuota. Más de 2.5: 65%.",
    riesgo="La baja motivación del PSG con la clasificación casi hecha.",
    rot="media (PSG)")
A["Shakhtar Donetsk|Fenerbahce"] = dict(
    tag="Mitad de tabla con todo en juego",
    ctx="Shakhtar (21º, 4 pts) y Fenerbahçe (19º, 5 pts) pelean por el play-off. La importancia es muy alta para los dos.",
    bajas="Sin bajas reportadas en las fuentes consultadas.",
    lectura="Totalmente parejo: 36% contra 37%, empate 27%. El Fenerbahçe es mejor por Elo, pero el Shakhtar juega en su sede.",
    riesgo="Máximo. Es una moneda al aire.",
    rot="baja")
A["Atlético de Madrid|Viking"] = dict(
    tag="El Atlético no puede fallar",
    ctx="El Atlético es 23º con 4 puntos, en el límite del play-off, y viene de jugar en Getafe el sábado. El Viking (22º, 4 pts) llega sin ritmo: su liga terminó.",
    bajas="Atlético: Lookman, Grimaldo y Pubill; duda Cuti Romero.",
    lectura="85% local. El Elo del Viking sale alto por su temporada noruega, pero el mercado no se lo cree. El contexto, con un Atlético obligado en casa y un Viking sin competición, respalda la cuota.",
    riesgo="Bajo. La presión del Atlético si el gol no llega pronto.",
    rot="baja (Atlético con titulares)")
A["Brujas|Liverpool"] = dict(
    tag="Duelo directo por el top 8, y aquí el modelo discrepa",
    ctx="Brujas (9º) y Liverpool (8º) tienen 9 puntos cada uno: el que gane se acerca a los octavos directos. El Liverpool viene del clásico ante el United del domingo.",
    bajas="Liverpool: dudas Van Dijk y Gravenberch; Ekitike, Bradley y Nallo fuera. Brujas: Ordóñez, día a día.",
    lectura="El mercado da 56% al Liverpool. Nuestro modelo ve al Brujas más fuerte de lo que dice la cuota (su Elo supera al del Liverpool), así que la publicada es una mezcla. Con el desgaste del clásico y las dudas defensivas del Liverpool, el empate o el local tienen más opciones que en la cuota. Más de 2.5: 65%.",
    riesgo="Alto. El Brujas es muy fuerte en casa.",
    rot="media (Liverpool)")
A["Inter de Milán|Stuttgart"] = dict(
    tag="Inter necesita ganar",
    ctx="Inter es 15º con 6 puntos y el Stuttgart 14º con 7. Los dos juegan copa el 1 de diciembre.",
    bajas="Inter: Pavard (muslo), Stanković y Bonny. Stuttgart: sin bajas reportadas.",
    lectura="67% local. El Inter en San Siro y con necesidad es un favorito sólido. Más de 2.5: 65%.",
    riesgo="El Stuttgart solo perdió uno de sus cuatro partidos.",
    rot="baja")
A["Lille|Bayern Múnich"] = dict(
    tag="Bayern sin Neuer ni media delantera",
    ctx="El Lille es 35º con 1 punto, casi eliminado. El Bayern es 13º con 8 puntos y necesita ganar para acercarse al top 8.",
    bajas="Bayern: Neuer (hasta enero), Gnabry, Saibari y Davies; Musiala y Luis Díaz vuelven a finales de noviembre, así que hay que confirmarlos. Lille: sin bajas reportadas.",
    lectura="71% visitante. Aun con bajas, el Bayern tiene mucha más plantilla. Se esperan 2.0 goles suyos contra 1.1.",
    riesgo="Un Lille sin nada que perder, y la portería del Bayern sin Neuer.",
    rot="baja")
A["Sporting de Lisboa|Manchester United"] = dict(
    tag="El United, entre la crisis y la Champions",
    ctx="El Sporting es 10º con 9 puntos y el United 17º con 6. El United es el equipo de la jornada con más importancia en juego: viene del clásico en Anfield y está en descenso en la Premier.",
    bajas="United: Baleba, Ugarte y Sesko; Dorgu tocado. Sporting: Debast y Nuno Santos, día a día.",
    lectura="Parejo en la cuota (39% contra 36%). Nuestro modelo ve al Sporting bastante superior (su Elo es mucho mayor), y el desgaste del United en Anfield lo refuerza. Para mí, el Sporting es más favorito de lo que dice el mercado.",
    riesgo="Alto. Es un United impredecible.",
    rot="baja")

# ---------------- Fin de semana 27-30 nov (vista previa; probabilidades de las casas) ----------------
B = {
    ("Levante", "Santander"): ("Levante", "Racing de Santander", "Levante sale del duelo con el Elche y recibe a la peor defensa de la liga. Ninguno juega entre semana."),
    ("Betis", "Vallecano"): ("Betis", "Rayo Vallecano", "El Betis vuelve de Bratislava con cuatro días de descanso. El Rayo, con su defensa en cuadro, llega descansado."),
    ("Malaga", "Ath Bilbao"): ("Málaga", "Athletic Club", "Athletic, con una semana entera de descanso, contra el colista. Hay que ver si recupera a algún delantero."),
    ("Elche", "Ath Madrid"): ("Elche", "Atlético de Madrid", "El Atlético juega tres días después del Viking. Si la Champions le fue mal, aquí puede llegar tocado."),
    ("Real Madrid", "Alaves"): ("Real Madrid", "Alavés", "El Madrid juega entre el PSV (martes) y la visita a Anoeta (2 de diciembre): rotación probable ante el Alavés."),
    ("Valencia", "Osasuna"): ("Valencia", "Osasuna", "Partido de la zona baja. El Valencia necesita ganar ya."),
    ("La Coruna", "Barcelona"): ("Deportivo La Coruña", "Barcelona", "El Barça vuelve de Bakú y el 2 de diciembre recibe al Atlético: es el partido con más riesgo de rotación de la jornada."),
    ("Celta", "Villarreal"): ("Celta de Vigo", "Villarreal", "Los dos juegan en Europa el miércoles y el jueves: desgaste por partida doble."),
    ("Sociedad", "Sevilla"): ("Real Sociedad", "Sevilla", "La Real vuelve de Londres (Europa League del jueves) con tres días de descanso."),
    ("Espanol", "Getafe"): ("Espanyol", "Getafe", "El Getafe juega el lunes después de la Conference del jueves."),
    ("Nott'm Forest", "Chelsea"): ("Nottingham Forest", "Chelsea", "Abre la jornada el viernes. El Chelsea llega descansado: no juega en Europa."),
    ("Leeds", "Coventry"): ("Leeds", "Coventry", "El Leeds, sólido atrás, recibe a un Coventry en zona baja."),
    ("Man United", "Brentford"): ("Manchester United", "Brentford", "El United juega el sábado tras su partido del miércoles en Lisboa, con menos de tres días de descanso. Igor Thiago cumple su tercer y último partido de sanción."),
    ("Ipswich", "Aston Villa"): ("Ipswich", "Aston Villa", "El Villa vuelve de Estambul (martes). Hay que ver si recupera a Cash."),
    ("Brighton", "Newcastle"): ("Brighton", "Newcastle", "El Brighton jugó Conference el jueves. Habrá que ver si recupera a sus extremos."),
    ("Crystal Palace", "Hull"): ("Crystal Palace", "Hull", "El primer partido en casa con el nuevo técnico del Palace, tres días después de su partido de Europa League. Mateta ya cumplió su sanción."),
    ("Everton", "Liverpool"): ("Everton", "Liverpool", "Derbi de Merseyside a las 06:00 hora local. El Liverpool viene de Brujas (miércoles) y el Everton llega descansado."),
    ("Sunderland", "Tottenham"): ("Sunderland", "Tottenham", "El Sunderland jugó Europa League el jueves y sigue sin Xhaka."),
    ("Arsenal", "Man City"): ("Arsenal", "Manchester City", "Partido por el título. Los dos juegan Champions el martes; vuelve Dowman y quizá Saka."),
    ("Fulham", "Bournemouth"): ("Fulham", "Bournemouth", "El Bournemouth vuelve de Vigo (jueves) con tres días de descanso."),
}
