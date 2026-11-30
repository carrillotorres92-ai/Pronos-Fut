# Liga MX, Serie A, Bundesliga y Ligue 1 (redactado el 19-nov-2026 con datos del modelo, tabla, calendario y
# bajas publicadas hasta el 18/19-nov). Claves "Local|Visitante" con los nombres del dashboard.
A = {}

# ---------------- Liga MX, jornada 17 (última de la fase regular) ----------------
A["Puebla|Atl. San Luis"] = dict(
    tag="Despedida de dos eliminados",
    ctx="Puebla (13º) y San Luis (14º) tienen 19 puntos y ya no alcanzan al 8º (León, 23). Es el último partido del torneo para los dos.",
    bajas="Sin bajas relevantes reportadas en las fuentes consultadas.",
    lectura="Casi parejo: 39% contra 35%, empate 27%. Sin nada en juego, lo habitual es ver minutos para jóvenes y poca intensidad. El modelo no puede medir eso, así que la incertidumbre es mayor de lo que dicen los números.",
    riesgo="Máximo. Motivación incierta en los dos.",
    rot="alta (ambos eliminados)")
A["Juárez|Atlas"] = dict(
    tag="Atlas, clasificado, contra el último",
    ctx="Juárez es último (11 pts, 34 goles en contra) y no tiene nada en juego. Atlas (5º, 27 pts) ya está en la Liguilla y solo pelea su posición para la siembra de cuartos.",
    bajas="Sin bajas reportadas en las fuentes consultadas.",
    lectura="45% visitante. Atlas es mejor, pero puede cuidar a sus titulares a una semana de la Liguilla, y su defensa (30 goles en contra) no es sólida. Ambos marcan: 56%.",
    riesgo="Que Atlas salga con suplentes. En ese caso, el empate (27%) o el local ganan opciones.",
    rot="media (Atlas, pensando en la Liguilla)")
A["Tijuana|Atlante"] = dict(
    tag="Xolos a todo o nada",
    ctx="Tijuana (10º, 22 pts) necesita ganar y que le ayuden otros resultados para meterse entre los ocho. Para el local es el partido de la jornada con más en juego. Atlante (16º) está eliminado.",
    bajas="Atlante: Hardy Meza (fractura de rótula, fuera del torneo).",
    lectura="60% local. La necesidad del Tijuana contra un rival sin objetivo respalda la cuota. El dato en contra es que Xolos empató siete de 16 partidos.",
    riesgo="Su clasificación depende de Pachuca, León y Monterrey. Si en el descanso los otros resultados no le sirven, el equipo puede desconectarse.",
    rot="baja (Tijuana con todo)")
A["Pachuca|Toluca"] = dict(
    tag="Pachuca hambriento contra un Toluca ya clasificado",
    ctx="Pachuca (9º, 22 pts) ganó sus últimos tres y necesita ganar para meterse en la Liguilla. Toluca (4º, 27 pts) ya está clasificado.",
    bajas="Toluca: Helinho (suspendido por acumular cinco amarillas) y Marcel Ruiz (ligamento cruzado, fuera del torneo).",
    lectura="El mercado da 41% al Toluca y 35% al Pachuca. El contexto empuja al revés: Pachuca llega en racha y con necesidad, y Toluca pierde a Helinho y puede dosificar antes de cuartos. Para mí, Pachuca es al menos tan favorito como el visitante.",
    riesgo="El Toluca es el mejor equipo por Elo, y si sale con titulares la cuota es justa.",
    rot="media (Toluca)")
A["Santos|León"] = dict(
    tag="Duelo directo por el último boleto",
    ctx="Santos (6º, 25 pts) está casi dentro. León (8º, 23 pts) se juega la clasificación: si pierde, Pachuca, Tijuana o Monterrey lo pueden rebasar.",
    bajas="León: Valentín Gauthier (cirugía de tobillo).",
    lectura="Totalmente parejo: 39% contra 37%. Los dos necesitan puntos y el empate (25%) le sirve más a Santos. Ambos marcan: 59%.",
    riesgo="Máximo. Es partido de eliminación.",
    rot="baja")
A["Pumas|Monterrey"] = dict(
    tag="Pumas, obligado a ganar en CU",
    ctx="Pumas (11º, 21 pts) solo sigue vivo si gana y le ayudan. Monterrey (7º, 24 pts) jugó el 14 de noviembre un partido pendiente ante Querétaro, con siete bajas entre lesiones, sanciones y selecciones, y llega con 7 días de descanso contra 13.",
    bajas="Pumas: Sebastián Córdova (ligamento cruzado, fuera del torneo). Monterrey: recupera a sus seleccionados; hay que confirmar el resto.",
    lectura="Parejo en la cuota (38% contra 36%). Pumas tiene más necesidad y más descanso. A Monterrey el empate le basta casi seguro.",
    riesgo="Alto. Un Monterrey que especula con el empate puede volver el partido muy cerrado.",
    rot="baja")
A["Tigres|América"] = dict(
    tag="Clásico sin nada en juego para Tigres",
    ctx="Tigres (15º) está eliminado en su peor torneo en años. América (2º, 30 pts) ya está clasificado y pelea el liderato con Cruz Azul (32): el primer lugar da la ventaja de localía en la Liguilla.",
    bajas="América: Erick Sánchez (suspendido); Kevin Álvarez probablemente descansa, porque con una amarilla más se perdería la ida de cuartos; Brian Rodríguez no llega; Víctor Dávila, pronóstico reservado. Tigres: Marco Farfán (lesión muscular).",
    lectura="45% visitante. El América llega mejor y con un objetivo, pero va a cuidar tarjetas y titulares. Tigres juega por orgullo en casa. Un empate (26%) es más probable de lo que parece.",
    riesgo="Las rotaciones del América y la motivación del Tigres ante su afición.",
    rot="media (América)")
A["Chivas|Cruz Azul"] = dict(
    tag="Se juega el liderato",
    ctx="Cruz Azul es líder (32 pts) con cinco victorias seguidas. Chivas (3º, 30 pts) tiene la mejor defensa del torneo (15 goles en contra). El primer lugar y la siembra de la Liguilla se deciden aquí.",
    bajas="Cruz Azul: Amaury Morales, Mateo Levy y Cristian Jiménez (lesiones graves); ya se recuperaron Érik Lira, Andrés Montaño y Jesús Orozco Chiquete.",
    lectura="43% local, 34% visitante. A los dos les importa la posición, así que es el único partido grande de la jornada con incentivo real para ambos. Cruz Azul llega en racha y casi completo; para mí, más parejo de lo que dice la cuota.",
    riesgo="Que alguno cuide titulares si se da por seguro su lugar en cuartos.",
    rot="baja")
A["Querétaro|Necaxa"] = dict(
    tag="Querétaro necesita un milagro y perdió cinco seguidos",
    ctx="Querétaro (12º, 20 pts) solo se clasifica si gana y se dan varios resultados. Llega con cinco derrotas seguidas y 8 días de descanso. Necaxa (17º) está eliminado.",
    bajas="Sin bajas reportadas en las fuentes consultadas.",
    lectura="47% local. Esa cuota pesa más la tabla de la temporada que la racha. Con cinco derrotas seguidas, el Querétaro no está para ser favorito tan claro. Lo veo más parejo.",
    riesgo="Alto. Es un local en crisis.",
    rot="media (Necaxa, sin objetivo)")

# ---------------- Serie A, jornada 12 ----------------
A["Como|Cagliari"] = dict(
    tag="Como sin Kean, con la Champions el martes",
    ctx="Como (5º, 23 pts) recibe el martes al AEK en Champions, un partido que lo puede dejar en octavos directos. Cagliari (9º) perdió cuatro de sus últimos cinco.",
    bajas="Como: Kean (hasta fin de año) y Jesús Rodríguez; dudas Addai y Diao. Cagliari: Felici (temporada terminada); dudas Fadera y Winks.",
    lectura="73% local. Sin Kean, el Como pierde su referencia arriba: más de 2.5 apenas 49%, raro para el segundo mejor ataque de la Champions. Victoria local corta, tipo 1-0 o 2-0.",
    riesgo="Rotación parcial pensando en el AEK.",
    rot="media (Como)")
A["Lazio|Lecce"] = dict(
    tag="El líder invicto contra un Lecce diezmado",
    ctx="Lazio lidera la Serie A (29 pts, 9 ganados y 2 empatados, solo 9 goles en contra). Lecce (14º) ganó uno de sus últimos cinco.",
    bajas="Lazio: Zaccagni (fines de noviembre), Nuno Tavares y Šutalo (inicios de diciembre) y Marusic. Lecce: Monteiro, Pierotti e Ilic.",
    lectura="69% local. A la Lazio le faltan dos laterales y su extremo titular, pero su defensa es la mejor de la liga. Partido de control: más de 2.5 al 48%.",
    riesgo="Bajo. Lo peor que le puede pasar a la Lazio es atascarse sin Zaccagni.",
    rot="baja")
A["Parma|Roma"] = dict(
    tag="El mejor ataque contra un Parma sin dos titulares",
    ctx="La Roma (3º, 27 pts) es la más goleadora de la Serie A (31 goles) y no perdió. El miércoles visita al PSG en un partido que necesita ganar. Parma es 16º.",
    bajas="Roma: Pellegrini (fines de diciembre) y Rensch; Gollini, muy en duda. Parma: Ndiaye, suspendido, y Bernabé; duda Diego Carlos.",
    lectura="73% visitante. La Roma puede dosificar algo antes de París, pero aun así es muy superior. Que falte Diego Carlos dejaría al Parma sin su central de experiencia.",
    riesgo="Que la Roma rote pensando en el PSG.",
    rot="media (Roma)")
A["Napoli|Torino"] = dict(
    tag="Napoli, sin defensa titular, se aferra a la liga",
    ctx="Napoli (10º, 15 pts) tiene una temporada mala y en Champions está casi eliminado (27º): la liga es su prioridad, aunque el martes juega en Manchester. Torino es 11º.",
    bajas="Napoli: Di Lorenzo, Badiashile, Lobotka, Alisson Santos y Buongiorno. Torino: Vlasic, muy en duda.",
    lectura="65% local. Al Napoli le faltan tres defensas y su mediocentro, pero el Torino también llega justo y sin Vlasic pierde su creación. Pocos goles: más de 2.5 al 48%.",
    riesgo="La defensa improvisada del Napoli.",
    rot="media (Napoli)")
A["Juventus|Venezia"] = dict(
    tag="Juve sin Yildiz ni Locatelli",
    ctx="Juventus (7º, 18 pts) ha sido irregular. Venezia (19º, 6 pts) tiene uno de los peores ataques de la liga (8 goles).",
    bajas="Juventus: Yildiz (hasta la primera mitad de diciembre), Locatelli (inicios de 2027), Thuram, Kalulu y Grabara. Venezia: Franjic; duda Sverko.",
    lectura="71% local. Sin Yildiz y Locatelli, a la Juve le cuesta crear, pero el Venezia casi no ataca: se esperan 2.0 goles locales contra 0.7. Victoria con portería a cero como guion más probable.",
    riesgo="La falta de ideas de la Juve sin su mejor jugador.",
    rot="baja")
A["Bologna|Udinese"] = dict(
    tag="Bologna en racha contra el colista",
    ctx="Bologna (8º) ganó sus últimos cuatro. Udinese es último (5 pts) y es de los equipos de la jornada que más se juegan.",
    bajas="Bologna: Holm (hasta marzo-abril) y Juan Miranda (fines de noviembre); duda Enem. Udinese: Bertola y Gueye; Alaba, recuperable.",
    lectura="56% local. La racha del Bologna y el estado del Udinese me hacen ver al local algo por encima de la cuota. «Bologna o empate»: 81%.",
    riesgo="Un Udinese desesperado y con Alaba de vuelta.",
    rot="baja")
A["Sassuolo|Genoa"] = dict(
    tag="Sassuolo en caída libre",
    ctx="Sassuolo (17º) perdió sus últimos cinco y encajó 29 goles, la peor defensa de la liga. Genoa (13º) ganó tres de sus últimos cinco.",
    bajas="Sassuolo: Koné (enero) y Leysen (temporada terminada); dudas Berardi y Volpato; Boloca, muy en duda. Genoa: duda Frendrup.",
    lectura="Casi parejo: Genoa 38%, Sassuolo 34%. Con la racha del Sassuolo y la duda de Berardi, su mejor jugador, me inclino por el Genoa más de lo que dice la cuota.",
    riesgo="Alto. Es un partido de zona baja con nervios.",
    rot="baja")
A["AC Milan|Frosinone"] = dict(
    tag="Milan sin defensa contra la revelación goleadora",
    ctx="Milan es 4º (24 pts). Frosinone (6º, 24 goles a favor) es la sorpresa del torneo.",
    bajas="Milan: Tomori, Gabbia, Loftus-Cheek, Chukwueze y Saelemaekers; dudas Maignan, Pavlovic y Terracciano. Frosinone: Bracaglia (suspendido) y Raimondo; dudas Terzic y Grillitsch.",
    lectura="61% local. Al Milan le pueden faltar hasta cuatro defensas y su portero, y el Frosinone marca mucho: es el partido con más goles esperados de la jornada en Italia (3.6), con más de 2.5 al 57% y ambos marcan 58%.",
    riesgo="La defensa del Milan. El 19% del Frosinone no es pequeño.",
    rot="baja")
A["Atalanta|Inter de Milán"] = dict(
    tag="Inter contra una Atalanta sin centrales",
    ctx="Inter (2º, 28 pts) va a un punto de la Lazio y el miércoles recibe al Stuttgart en Champions. Atalanta (12º) tiene una temporada para olvidar.",
    bajas="Atalanta: Hien, Kossounou, Pompei y Gaetano; duda Kristensen. Inter: Stanković (fines de noviembre) y Bonny (inicios de diciembre).",
    lectura="60% visitante. Sin Hien ni Kossounou, a la Atalanta le faltan sus dos centrales titulares contra el segundo mejor ataque (28 goles). El contexto respalda al Inter.",
    riesgo="El partido de Champions del miércoles puede llevar al Inter a rotar.",
    rot="media (Inter)")
A["Monza|Fiorentina"] = dict(
    tag="Duelo de zona baja",
    ctx="Monza (18º, 7 pts) contra Fiorentina (15º, 9 pts): la Fiorentina tiene una temporada en crisis. Cierra la jornada el lunes.",
    bajas="Monza: Maye; dudas Folorunsho y Robinson. Fiorentina: Pongracic y Parisi (inicios de diciembre); Atta, muy en duda.",
    lectura="49% visitante. La Fiorentina es mejor plantilla, pero ganó solo uno de sus últimos cinco. Empate: 25%.",
    riesgo="Alto. Es una Fiorentina sin confianza fuera de casa.",
    rot="baja")

# ---------------- Bundesliga, jornada 10 ----------------
A["Bayern Múnich|Colonia"] = dict(
    tag="La probabilidad más alta de la semana",
    ctx="El Bayern es colíder (21 pts, 29 goles en 9 partidos) y el miércoles visita al Lille en Champions. Colonia es 15º.",
    bajas="Bayern: Neuer (hasta enero), Gnabry, Saibari y Davies; Musiala y Luis Díaz están por volver.",
    lectura="90% local, la cifra más alta de las siete ligas. Aun sin Neuer y con bajas en ataque, se esperan 3.4 goles del Bayern. Al jugar el viernes, tiene cinco días antes del Lille y no necesita rotar.",
    riesgo="Solo el marcador: con 90%, el margen de error está en por cuánto gana.",
    rot="baja")
A["Union Berlin|RB Leipzig"] = dict(
    tag="Leipzig en An der Alten Försterei",
    ctx="Union (16º) ganó un partido en nueve y marcó solo 7 goles. Leipzig (4º) ganó cuatro de sus últimos cinco en liga, pero en Champions está en zona de eliminación: el martes recibe al Lens en un partido que tiene que ganar.",
    bajas="Leipzig: Ouédraogo (enero) y Marc Guiu (fines de noviembre). Union: sin bajas reportadas.",
    lectura="62% visitante. Es un estadio difícil, pero el Union casi no genera. Leipzig podría dosificar algo pensando en el martes.",
    riesgo="El ambiente y la intensidad del Union en casa.",
    rot="media (Leipzig)")
A["Bayer Leverkusen|Paderborn"] = dict(
    tag="Leverkusen contra el recién ascendido más cerrado",
    ctx="Leverkusen es 5º. Paderborn (13º) encajó solo 11 goles en nueve partidos: se defiende bien, pero marca poco (8).",
    bajas="Leverkusen: Maza (hasta el 22 de noviembre), Terrier (diciembre) y Eichhorn (enero).",
    lectura="74% local. Sin Maza ni Terrier, el Leverkusen pierde creación, y el Paderborn se encierra. Es probable que el Leverkusen gane por poco.",
    riesgo="Un partido trabado si el gol tarda.",
    rot="baja")
A["Borussia Mönchengladbach|Borussia Dortmund"] = dict(
    tag="Derbi de las Borussias con el Gladbach en la enfermería",
    ctx="El Gladbach es último (4 pts). El Dortmund es colíder invicto con solo 7 goles en contra y el martes visita al Arsenal en Champions.",
    bajas="Gladbach: Kleindienst, Itakura, Hashioka, Bolin y Leszczyński (en duda para esta jornada), Ullrich y Leopold. Dortmund: Guirassy, Anton, Chukwuemeka, Lerma y Kaba en duda o fuera; Emre Can, hasta enero.",
    lectura="60% visitante. Sin Guirassy, al Dortmund le falta su goleador, pero el Gladbach llega con siete bajas, entre ellas su delantero centro y dos defensas. El contexto respalda al Dortmund.",
    riesgo="Que el Dortmund guarde fuerzas para Londres y lo afecte la falta de gol.",
    rot="media (Dortmund)")
A["Eintracht Fráncfort|Hoffenheim"] = dict(
    tag="El partido de los goles",
    ctx="Los dos tienen 12 puntos. El Eintracht encajó 20 goles en nueve partidos.",
    bajas="Sin bajas relevantes reportadas en las fuentes consultadas.",
    lectura="Parejo: 41% contra 35%. Se esperan 3.6 goles: más de 2.5 al 65%, y ambos marcan 64%, la cifra más alta de la Bundesliga esta jornada.",
    riesgo="Alto para elegir ganador. El partido está claro en goles, no en resultado.",
    rot="baja")
A["Elversberg|Freiburg"] = dict(
    tag="El modelo cree más en el Elversberg que las casas",
    ctx="El Elversberg, recién ascendido, es la sorpresa de la liga: 7º. El Freiburg es 3º y ganó sus últimos dos partidos.",
    bajas="Sin bajas reportadas en las fuentes consultadas.",
    lectura="El mercado da 46% al Freiburg, pero nuestro modelo espera más goles del Elversberg (1.8 contra 1.4) por cómo ha jugado. La publicada es una mezcla, así que el local tiene más opciones de lo que indica la cuota.",
    riesgo="Alto. Un recién ascendido es difícil de valorar con pocos partidos.",
    rot="baja")
A["Schalke 04|Stuttgart"] = dict(
    tag="Schalke, sin gol y sin seis jugadores",
    ctx="El Schalke (17º) marcó solo 5 goles en nueve partidos, el peor ataque de la liga. El Stuttgart (8º) ganó sus últimos dos y el miércoles juega en San Siro.",
    bajas="Schalke: Gosens, Sylla, Wöber, Becker, Schallenberg y Bachmann. Stuttgart: Jaquez.",
    lectura="53% visitante. Con seis bajas y sin gol, el Schalke tiene poco para inquietar: se espera 1.0 gol suyo. El contexto empuja al Stuttgart por encima de la cuota, salvo que rote para el Inter.",
    riesgo="La rotación del Stuttgart antes de Milán.",
    rot="media (Stuttgart)")
A["Augsburg|Mainz"] = dict(
    tag="Partido parejo de la zona media-baja",
    ctx="Augsburg (14º, 9 pts) y Mainz (12º, 10 pts) vienen mal: el Mainz perdió tres de sus últimos cuatro.",
    bajas="Mainz: Dominik Kohr (hasta enero). Augsburg: sin bajas reportadas.",
    lectura="Parejo: 40% contra 36%. Muchos goles esperados (3.2): más de 2.5 al 62%. No hay favorito claro.",
    riesgo="Máximo para elegir ganador.",
    rot="baja")
A["Werder Bremen|Hamburg"] = dict(
    tag="Nordderby sin cuotas publicadas",
    ctx="Es el clásico del norte. Werder es 6º (15 pts) y Hamburgo 11º (12 pts). Todavía no hay cuotas de las casas, así que la probabilidad publicada es solo del modelo.",
    bajas="Hamburgo: Vušković dejó el entrenamiento por molestias en la espalda, aunque podría debutar.",
    lectura="52% local según el modelo. En los derbis las diferencias se achican y hay más tarjetas. Al no haber mercado, esta probabilidad es más incierta que las demás.",
    riesgo="Alto. Es un derbi y la cifra sale solo del modelo.",
    rot="baja")

# ---------------- Ligue 1, jornada 11 ----------------
A["Troyes|Le Havre"] = dict(
    tag="Final del fondo de la tabla",
    ctx="Troyes (17º, 8 pts) recibe al Le Havre, último con 2 puntos y sin ganar: perdió sus últimos cinco.",
    bajas="Troyes: Junior Diaz (suspendido), Gozzi y Y. Koné.",
    lectura="44% local. Le Havre no ganó en toda la temporada, pero el Troyes también marca poco (7 goles). Pocos goles: más de 2.5 al 48% y empate 28%.",
    riesgo="Alto. Es un partido de nervios.",
    rot="baja")
A["Nice|PSG"] = dict(
    tag="PSG en racha, con la Roma el miércoles",
    ctx="El PSG es líder (23 pts) con cinco victorias seguidas y el miércoles recibe a la Roma. Nice (6º) ganó cuatro de sus últimos cinco.",
    bajas="Nice: Bombito, Abergel, Mendy y Abdelmonem. PSG: Kvaratskhelia (toda la temporada), Nuno Mendes y Akliouche; dudas Marquinhos, Dembélé y Doué.",
    lectura="66% visitante. Al Nice le faltan dos defensas y su mediocentro. El PSG tiene dudas en ataque, pero mucha plantilla. Ambos marcan: 57%.",
    riesgo="Que el PSG rote pensando en la Roma, y la buena racha del Nice.",
    rot="media (PSG)")
A["Monaco|Auxerre"] = dict(
    tag="Monaco irregular contra una defensa frágil",
    ctx="Monaco (7º) alterna empates y derrotas. Auxerre (14º) encajó 24 goles.",
    bajas="Monaco: Ansu Fati (hasta finales de diciembre).",
    lectura="68% local. La defensa del Auxerre es de las peores de la liga, y el Monaco, aunque irregular, tiene ataque. Se esperan 2.0 goles locales.",
    riesgo="La irregularidad del Monaco: no ganó en sus últimos cuatro.",
    rot="baja")
A["Lens|Toulouse"] = dict(
    tag="Lens, entre la liga y una Champions casi perdida",
    ctx="Lens (11º) perdió sus últimos dos partidos de liga y el martes juega en Leipzig en Champions, donde tiene 3 puntos. Toulouse es 12º.",
    bajas="Toulouse: Rafik Messali (hasta inicios de diciembre). Lens: sin bajas reportadas.",
    lectura="52% local. La Champions está casi perdida para el Lens, así que la liga debería ser su prioridad. El Bollaert pesa.",
    riesgo="Que el Lens rote de todos modos. Toulouse empata mucho.",
    rot="baja")
A["Lille|Lyon"] = dict(
    tag="El partido grande de la jornada en Francia",
    ctx="Lille es 2º (21 pts) con la mejor defensa de la liga (7 goles en contra) y el miércoles recibe al Bayern. Lyon (5º) es irregular.",
    bajas="Lyon: Pavel Šulc (hasta marzo). La ficha de Foot Mercato menciona además las bajas de Ayase Ueda, Loïs Openda y Ruben Kluivert (neumonía).",
    lectura="43% local, empate 28%. Son dos buenas defensas: más de 2.5 al 52%. Es un partido táctico, y el empate es una amenaza real.",
    riesgo="Que el Lille rote pensando en el Bayern.",
    rot="media (Lille)")
A["Strasbourg|Brest"] = dict(
    tag="Brest llega mejor que lo que dice la cuota",
    ctx="Strasbourg (13º) perdió cuatro de sus últimos cinco y encajó 22 goles. Brest (9º) ganó tres de sus últimos cinco.",
    bajas="Sin bajas reportadas en las fuentes consultadas.",
    lectura="43% local, 31% visitante. Con las rachas de cada uno, me inclino por el Brest más de lo que dice el mercado. Ambos marcan: 57%.",
    riesgo="El factor campo del Strasbourg.",
    rot="baja")
A["Paris FC|Angers"] = dict(
    tag="La revelación contra un Angers que pelea el descenso",
    ctx="Paris FC (3º, 20 pts) es la sorpresa de la temporada. Angers es 16º, en promoción por la permanencia, y es de los equipos de la jornada con más en juego.",
    bajas="Angers: Jordan Lefort (suspendido).",
    lectura="72% local. El Angers marcó solo 9 goles y llega con un defensa menos. Se esperan 1.9 goles locales contra 0.7.",
    riesgo="Bajo. Un Angers desesperado puede salir a presionar.",
    rot="baja")
A["Lorient|Rennes"] = dict(
    tag="La mejor defensa sin su central",
    ctx="Lorient (10º) encajó solo 8 goles, la segunda mejor defensa de la liga. Rennes (8º) tiene partidos de muchos goles: 21 a favor y 21 en contra.",
    bajas="Lorient: Isaak Touré (aductor, varias semanas), su central titular.",
    lectura="40% visitante, 34% local. Sin Touré, la defensa del Lorient pierde a su pieza clave. El Rennes es irregular, pero tiene más ataque.",
    riesgo="Alto. No hay favorito claro.",
    rot="baja")
A["Marseille|Le Mans"] = dict(
    tag="Marsella con cinco victorias seguidas",
    ctx="Marsella (4º) ganó sus últimos cinco. Le Mans (15º) acaba de ascender.",
    bajas="Marsella: Emerson Palmieri (artroscopia de rodilla, varias semanas). Le Mans: Djibril Sidibé (hasta enero).",
    lectura="66% local. Es el favorito con más goles esperados de Francia (2.3). Más de 2.5 al 59%.",
    riesgo="Bajo.",
    rot="baja")

# ---------------- Siguiente jornada (vista previa con cuotas) ----------------
B = {
    ("F1", "Brest", "Paris FC"): ("Brest", "Paris FC", "Abre la jornada el viernes. Ninguno juega en Europa."),
    ("F1", "Angers", "Lens"): ("Angers", "Lens", "El Lens vuelve de Leipzig (martes)."),
    ("F1", "Le Havre", "Strasbourg"): ("Le Havre", "Strasbourg", "Le Havre sigue buscando su primera victoria."),
    ("F1", "Le Mans", "Lille"): ("Le Mans", "Lille", "El Lille juega tres días después de recibir al Bayern."),
    ("F1", "Nice", "Troyes"): ("Nice", "Troyes", "El Nice en casa ante un rival de la zona baja."),
    ("F1", "Paris SG", "Lorient"): ("PSG", "Lorient", "El PSG viene de la Roma (miércoles). Rotación probable."),
    ("F1", "Auxerre", "Marseille"): ("Auxerre", "Marsella", "Marsella, en racha, visita a la defensa más débil."),
    ("F1", "Toulouse", "Rennes"): ("Toulouse", "Rennes", "Todavía no hay cuotas publicadas."),
    ("F1", "Lyon", "Monaco"): ("Lyon", "Monaco", "Partido de la zona europea."),
    ("I1", "Venezia", "Bologna"): ("Venezia", "Bologna", "El Bologna, en racha, ante uno de los tres últimos."),
    ("I1", "Frosinone", "Parma"): ("Frosinone", "Parma", "La revelación en casa ante un Parma de la zona baja."),
    ("I1", "Torino", "Lazio"): ("Torino", "Lazio", "El líder visita Turín."),
    ("I1", "Inter", "Genoa"): ("Inter de Milán", "Genoa", "El Inter juega tres días después del Stuttgart (miércoles)."),
    ("I1", "Udinese", "Fiorentina"): ("Udinese", "Fiorentina", "Duelo de la zona baja."),
    ("I1", "Sassuolo", "Napoli"): ("Sassuolo", "Napoli", "El Napoli vuelve de Manchester (martes)."),
    ("I1", "Roma", "Monza"): ("Roma", "Monza", "La Roma vuelve de París (miércoles) ante uno de los últimos. Rotación probable."),
    ("I1", "Como", "Juventus"): ("Como", "Juventus", "Como, tras recibir al AEK el martes, ante una Juve sin Yildiz."),
    ("I1", "Lecce", "Atalanta"): ("Lecce", "Atalanta", "Hay que ver si la Atalanta recupera centrales."),
    ("I1", "Cagliari", "Milan"): ("Cagliari", "AC Milan", "El Milan cierra la jornada el lunes. Hay que ver su defensa."),
    ("D1", "Werder Bremen", "M'gladbach"): ("Werder Bremen", "Borussia Mönchengladbach", "Abre la jornada el viernes contra el colista."),
    ("D1", "FC Koln", "Elversberg"): ("Colonia", "Elversberg", "La sorpresa del torneo visita Colonia."),
    ("D1", "Hamburg", "Bayern Munich"): ("Hamburg", "Bayern Múnich", "El Bayern viene de Lille (miércoles). Todavía no hay cuotas publicadas."),
    ("D1", "Mainz", "Union Berlin"): ("Mainz", "Union Berlin", "Duelo de la zona baja."),
    ("D1", "Paderborn", "Schalke 04"): ("Paderborn", "Schalke 04", "Paderborn, sólido atrás, ante el peor ataque."),
    ("D1", "Stuttgart", "Ein Frankfurt"): ("Stuttgart", "Eintracht Fráncfort", "El Stuttgart juega tres días después de San Siro."),
    ("D1", "Freiburg", "RB Leipzig"): ("Freiburg", "RB Leipzig", "El Leipzig vuelve del partido ante el Lens (martes). Duelo de la zona alta."),
    ("D1", "Hoffenheim", "Augsburg"): ("Hoffenheim", "Augsburg", "Partido de la zona media."),
    ("D1", "Dortmund", "Leverkusen"): ("Borussia Dortmund", "Bayer Leverkusen", "Partido grande de la jornada. El Dortmund juega cinco días después de Londres."),
}

# Claves por liga (se muestran al elegir la liga)
CLAVES_LIGA = {
    "Liga MX": [
        ("Última jornada", "Los ocho primeros van a la Liguilla. Cruz Azul, América, Chivas, Toluca y Atlas ya están dentro, y por los últimos lugares pelean Santos, Monterrey, León, Pachuca, Tijuana, Pumas y Querétaro."),
        ("Rotación", "Los clasificados (sobre todo América y Toluca) pueden cuidar titulares y tarjetas. Puebla, San Luis, Tigres, Atlante, Necaxa y Juárez no se juegan nada."),
        ("Donde el contexto pesa más", "Pachuca–Toluca y Querétaro–Necaxa: las cuotas pesan la tabla de la temporada más que la racha y la necesidad."),
    ],
    "Serie A": [
        ("Bajas que mueven partidos", "Milan sin cuatro defensas, Atalanta sin sus centrales, Napoli sin defensa titular, Juventus sin Yildiz ni Locatelli y Como sin Kean."),
        ("Europa entre semana", "Como, Napoli, Roma e Inter juegan Champions el martes o el miércoles."),
    ],
    "Bundesliga": [
        ("La más segura de la semana", "Bayern–Colonia, con 90%."),
        ("Bajas", "Seis bajas en el Schalke, siete en el Gladbach y el Dortmund sin Guirassy."),
        ("Discrepancia", "En Elversberg–Freiburg, el modelo ve al local más fuerte que las casas. Werder–Hamburgo todavía no tiene cuotas."),
    ],
    "Ligue 1": [
        ("Europa entre semana", "PSG (Roma), Lille (Bayern) y Lens (Leipzig) juegan Champions."),
        ("Racha contra cuota", "En Strasbourg–Brest, la racha del Brest no está del todo en la cuota."),
    ],
}
