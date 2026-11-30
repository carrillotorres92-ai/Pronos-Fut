# Actualización del 21-nov-2026 (mañana, hora de México) con convocatorias, ruedas de prensa y resultados
# del viernes 20. Cada entrada reemplaza campos de contenido.py / contenido_b.py ("bajas", "lectura", "riesgo",
# "ctx", "tag") y añade "nov": la última hora que la página muestra arriba de cada ficha.
FECHA = "21 nov 2026"

U = {}

# ---------------- LaLiga ----------------
U["Sevilla|Betis"] = dict(
    nov="El Betis citó a 23. Vuelven Cucho Hernández, recuperado de su lesión muscular, y Facundo Bernal, que cumplió cuatro partidos de sanción. Se caen Ceballos (molestias musculares) y Morante (cadera).",
    bajas="Sevilla: Miguel Sierra y Alfon; duda Marcão. Betis: Ceballos y Morante; vuelven Cucho Hernández y Bernal.",
    riesgo="Expulsiones y ritmo de derbi. El regreso de Cucho le devuelve al Betis su mejor finalizador; la baja de Ceballos le quita pausa en el mediocampo.")
U["Real Madrid|Celta de Vigo"] = dict(
    nov="Convocatoria oficial del 20-nov: entran Tchouaméni (se recuperó de su lesión en el aductor) y Bernardo Silva, y vuelve Vinícius tras cumplir su sanción. Mbappé y Bellingham, convocados. Solo faltan Rodrygo, Asencio y Mendy.",
    bajas="Madrid: Rodrygo (hasta enero), Raúl Asencio y Mendy. Tchouaméni y Bernardo Silva entraron en la convocatoria y vuelve Vinícius. Celta: Borja Iglesias, Starfelt, Álvaro Núñez, El-Abdellaoui y Miguel Román; duda Ilaix Moriba.",
    lectura="82% de victoria local. Con Tchouaméni, Bernardo y Vinícius de vuelta, al Madrid ya casi no le falta nada, mientras el Celta llega diezmado y con un partido europeo el jueves. Se esperan 2.3 goles del Madrid contra 0.8: el escenario es una victoria cómoda.")
U["Barcelona|Villarreal"] = dict(
    nov="Flick (21-nov): Christensen se pierde dos partidos por una lesión en el gemelo que sufrió el viernes en el entrenamiento, y Cubarsí empieza en el banquillo por molestias en la cadera. Koundé y Eric García están disponibles, y De Jong y Olmo vuelven.",
    bajas="Barça: Christensen (gemelo, dos partidos), Rodri (inicios de diciembre), Bardghji, Xavi Espart y Juan Hernández; Cubarsí, al banquillo. Koundé, Eric García, De Jong y Olmo, disponibles. Villarreal: Foyth, Gerard Moreno y Akhomach; duda Diatta.")
U["Getafe|Atlético de Madrid"] = dict(
    nov="Lookman tiene un esguince de rodilla de alto grado: se pierde este partido y al menos otros seis, hasta mediados de diciembre. Pubill (esguince leve) es seria duda y Cuti Romero no llega. Hjulmand ya está recuperado; Le Normand y Hancko serían la pareja de centrales.",
    bajas="Atlético: Lookman (rodilla, hasta mediados de diciembre), Cuti Romero y Grimaldo (enfermedad); Pubill, seria duda; Hjulmand, recuperado. Getafe: Juanmi Jiménez y Uche; duda Zaid Romero.")
U["Racing de Santander|Real Sociedad"] = dict(
    nov="Yangel Herrera no viaja a Santander por una lesión en el sóleo, y Sarr sigue en duda. En el Racing se suma Gueye: rotura fibrilar en el isquiotibial, de cuatro a seis semanas.",
    bajas="Racing: Mantilla, Andrés Martín y Gueye (isquiotibial, 4-6 semanas); duda Aarón Martín. Real Sociedad: Yangel Herrera (sóleo), Odriozola y Barrenetxea; duda Mamadou Sarr.")
U["Osasuna|Málaga"] = dict(
    nov="Osasuna perdió en el parón al portero Aitor Fernández y a Bretones; recupera a Aimar Oroz. El Málaga sigue sin Lobete, Rafita y Ochoa, y Aznou cumple sanción por su expulsión.",
    bajas="Osasuna: Aitor Fernández (portero) y Bretones; vuelven Aimar Oroz y Romain Del Castillo. Málaga: Lobete, Rafita, Aarón Ochoa y Moussa Diarra; Aznou, sancionado; duda Juan Cruz.")

# ---------------- Premier League ----------------
U["Newcastle|Arsenal"] = dict(
    nov="Arteta descartó a Zubimendi: lesión en el isquiotibial con España, de unas ocho semanas. Saka sigue fuera (cuádriceps, unas cuatro semanas más). La buena noticia es Saliba, que vuelve tras una larga ausencia, con minutos dosificados.",
    bajas="Arsenal: Zubimendi (isquiotibial, unas ocho semanas) y Saka (cuádriceps, unas cuatro semanas); Dowman, sancionado; vuelve Saliba. Newcastle: Joelinton y Jaouen; Nico González y Willock, enfermos; vuelve Ramsey.",
    riesgo="Ya es un hecho: sin Zubimendi ni Saka, el Arsenal pierde su mejor salida bajo presión y su desborde. Una victoria corta sigue siendo el guion, pero el empate gana peso.")
U["Liverpool|Manchester United"] = dict(
    nov="Debut de Mauricio Pochettino en el United, nombrado el 13-nov tras el despido de Carrick. En el Liverpool, Van Dijk está apto (dejó su selección por precaución) y Gravenberch y Frimpong ya entrenan. En el United, Dorgu y Maguire entrenaron, vuelve Lisandro Martínez, y Shaw y Rashford están en observación.",
    bajas="Liverpool: Ekitike (Aquiles), Bradley y Leoni (ya entrenan con el grupo); Van Dijk, apto; Gravenberch y Frimpong, disponibles. United: Baleba, Ugarte y Sesko; Shaw y Rashford, en observación; vuelve Lisandro Martínez.",
    lectura="55% local. Es el partido con más goles esperados de la Premier (3.3): más de 2.5 y ambos marcan, 60% cada uno. Con Van Dijk apto, el Liverpool recupera solidez. El United estrena entrenador: el primer partido de un técnico nuevo suele traer más orden y esfuerzo, pero no cambia la calidad de la plantilla de un día para otro.",
    riesgo="La volatilidad del clásico y el efecto Pochettino, imposible de medir con datos. Una expulsión cambia todo.")
U["Brentford|Everton"] = dict(
    nov="Collins y Hickey estarán fuera varias semanas, e Igor Thiago cumple su sanción. Fábio Carvalho puede volver a la convocatoria. Moyes confirmó que el Everton no tiene lesionados, y Grealish regresa.",
    bajas="Brentford: Igor Thiago (sancionado), Collins y Hickey (varias semanas) y Furo; vuelven Henry y quizá Carvalho. Everton: sin lesionados; vuelve Grealish.")
U["Hull|Brighton"] = dict(
    nov="Crooks vuelve tras su sanción y Belloumi apunta al once del Hull. En el Brighton siguen fuera Mitoma y Ferguson.")

# ---------------- Serie A ----------------
U["Atalanta|Inter de Milán"] = dict(
    nov="Lautaro empezaría en el banquillo por precaución: Thuram superó su fatiga muscular y formaría pareja con Pio Esposito. Bonny no está y Zielinski va hacia la baja; Pavard está recuperado. Arbitra Fabio Maresca.",
    bajas="Atalanta: Hien, Kossounou, Pompei y Gaetano; duda Kristensen. Inter: Stanković, Bonny y probablemente Zielinski; Lautaro, al banquillo por precaución.")
U["Parma|Roma"] = dict(
    nov="Gasperini recupera a Svilar, Koné y Dybala; Malen sería el delantero. El Parma no tiene a Bernabé ni a Romero.",
    bajas="Roma: Pellegrini (fines de diciembre) y Rensch; Svilar, Koné y Dybala, recuperados. Parma: Ndiaye (sancionado), Bernabé y Romero; duda Diego Carlos.")
U["Juventus|Venezia"] = dict(
    nov="Spalletti sigue sin Kalulu, Yildiz, Locatelli, Thuram y Grabara. Mazzocchi llegaría para el Venezia.")
U["Bologna|Udinese"] = dict(
    nov="Palladino apostaría por Orsolini, Odgaard y Bernardeschi arriba. En la Udinese, Davis y Zaniolo son la referencia ofensiva.")

# ---------------- Bundesliga ----------------
U["Werder Bremen|Hamburg"] = dict(
    nov="Grüll es duda por una molestia en el gemelo; Njinmah sería su relevo. El Werder sigue sin sus delanteros Topp (cruzado) y Musah. En el Hamburgo, Sambi Lokonga se lesionó en la semana y Amoako lo reemplazaría.",
    bajas="Werder: Topp (cruzado) y Musah; duda Grüll (gemelo). Hamburgo: Sambi Lokonga (lesión en la semana); Vušković, con molestias en la espalda.")
U["Augsburg|Mainz"] = dict(
    nov="El Mainz confirma las bajas de Kohr (sindesmosis) y Silas (falta de ritmo).",
    bajas="Mainz: Kohr (sindesmosis, hasta enero) y Silas (falta de ritmo). Augsburg: sin bajas reportadas.")

# ---------------- Ligue 1 ----------------
U["Lille|Lyon"] = dict(
    nov="Debut de Carlos Vicens como entrenador del Lyon. Al Lyon le faltan Morton, Šulc, Openda, Ouédraogo y Mata. El Lille sigue sin Santos ni Igamane.",
    bajas="Lyon: Morton, Šulc (hasta marzo), Openda, Ouédraogo y Mata. Lille: Santos e Igamane.",
    riesgo="Que el Lille rote pensando en el Bayern, y el efecto de un entrenador nuevo en el Lyon.")
U["Marseille|Le Mans"] = dict(
    nov="Once probable del Marsella con Gouiri arriba y Harit, Abdelli y Paixão detrás. En el Le Mans, Yohou está por confirmar tras un golpe en la cabeza.")
U["Lorient|Rennes"] = dict(
    nov="Haise jugaría con tres centrales y Al-Tamari y Dia arriba; Lepaul está en duda.")

# ---------------- Liga MX ----------------
U["Tigres|América"] = dict(
    nov="Tras el viernes, América (30) necesita ganar y que Cruz Azul no gane el domingo para quedarse con el liderato. Brian Rodríguez (bíceps femoral) y Erick Sánchez (sanción) no juegan; Kevin Álvarez se cuidaría antes de cuartos, e Israel Reyes se evalúa por la carga de la selección. Vuelve Santiago Bueno. En Tigres regresa Alan Franco.",
    bajas="América: Brian Rodríguez (bíceps femoral) y Erick Sánchez (suspendido); Kevin Álvarez, probablemente fuera para cuidarlo; duda Israel Reyes; vuelve Santiago Bueno. Tigres: Marcelo Flores (cruzado), Francisco Reyes (Aquiles), Jesús Angulo (rodilla) y Marco Farfán; vuelve Alan Franco.")
U["Chivas|Cruz Azul"] = dict(
    nov="Si Cruz Azul gana, es líder sin importar lo demás; con un empate, América lo puede pasar. Chivas necesita ganar y que América no gane. Cruz Azul no tiene bajas nuevas, pero tres seleccionados llegan con viaje largo. Milito tuvo a Chivas entrenando casi toda la semana del parón; Huiqui dio cuatro días libres.",
    bajas="Cruz Azul: Amaury Morales, Mateo Levy y Cristian Jiménez (lesiones largas); tres seleccionados con poco descanso. Chivas: sin bajas importantes.")
U["Santos|León"] = dict(
    nov="Con la victoria del Tijuana el viernes (ahora 25 puntos), Santos (25) necesita al menos el empate para clasificar sin depender de nadie. León (23) está obligado a ganar.")
U["Pumas|Monterrey"] = dict(
    nov="Tijuana ganó el viernes y subió a 25 puntos: eso aprieta a Monterrey (24), que con un empate puede quedarse fuera. Pumas (21) necesita ganar y que le ayuden.")
U["Pachuca|Toluca"] = dict(
    nov="Tras la victoria del Tijuana, Pachuca (22) solo entra si gana y se le dan otros resultados.")
U["Querétaro|Necaxa"] = dict(
    nov="Querétaro (20) quedó casi sin opciones de Liguilla tras los resultados del viernes; Necaxa está eliminado.")

# ---------------- Champions League (impacto de lo nuevo) ----------------
U["Arsenal|Borussia Dortmund"] = dict(
    nov="Zubimendi está fuera unas ocho semanas y Saka sigue lesionado; Saliba vuelve. El Arsenal pierde a su mejor organizador para este partido.")
U["Atlético de Madrid|Viking"] = dict(
    nov="Lookman se pierde el partido (esguince de rodilla, hasta mediados de diciembre), y Pubill y Cuti Romero son duda o baja en defensa.")
U["Sabah FK|Barcelona"] = dict(
    nov="Christensen está fuera dos partidos (gemelo) y Cubarsí arrastra molestias en la cadera: es probable que Flick rote en defensa en Bakú.")
U["Sporting de Lisboa|Manchester United"] = dict(
    nov="Será el segundo partido de Pochettino al frente del United, tres días después de Anfield.")
U["Lille|Bayern Múnich"] = dict(
    nov="El Lille juega antes con el Lyon (sábado 21), que estrena entrenador.")

CLAVES = [
    ("Bajas confirmadas esta semana", "Zubimendi (Arsenal, unas ocho semanas) y Saka; Lookman (Atlético, hasta mediados de diciembre); Christensen (Barça, dos partidos); Yangel Herrera (Real Sociedad). Vuelven Tchouaméni, Bernardo y Vinícius en el Madrid, Saliba en el Arsenal, Van Dijk en el Liverpool y Cucho Hernández en el Betis."),
    ("Entrenadores nuevos", "Pochettino debuta con el United en Anfield (domingo) y Carlos Vicens con el Lyon en Lille (sábado). Ningún modelo mide ese efecto; la cifra publicada no lo incluye."),
    ("Dónde se rota", "El Villarreal en el Camp Nou (el miércoles se juega la vida en Praga), el Betis en Bratislava, el Barça en Bakú, el Celta en el Bernabéu, y en Liga MX los clasificados antes de la Liguilla."),
    ("Sin favorito claro", "Coventry–Palace, Feyenoord–Porto, Shakhtar–Fenerbahçe, Santos–León, Augsburg–Mainz y Lorient–Rennes: ninguno pasa de 45%."),
    ("Cómo leer esta sección", "Actualizada el " + FECHA + " con convocatorias, ruedas de prensa y los resultados del viernes. Las probabilidades de los partidos por jugar son las publicadas más recientes; las de los partidos jugados, las de antes del pitido. Las alineaciones se confirman unos 60 minutos antes."),
]

CLAVES_LIGA = {
    "Liga MX": [
        ("Lo que dejó el viernes", "Puebla 1-1 San Luis, Juárez 3-3 Atlas (empate de penal al 90+8) y Tijuana 1-0 Atlante. Atlas llega a 28 y Tijuana sube a 25, sexto provisional, a la espera del sábado."),
        ("Lo que queda", "Solo los ocho primeros van a cuartos, sin play-in. Cruz Azul (32) es líder si gana en el Akron; América (30) necesita ganar y que Cruz Azul no gane. Por los últimos boletos pelean Santos (25), Monterrey (24), León (23), Pachuca (22) y Pumas (21)."),
        ("Rotación", "América cuida a Kevin Álvarez y no tiene a Brian Rodríguez ni a Erick Sánchez. Toluca ya está clasificado. Tigres, Necaxa y Querétaro casi no se juegan nada."),
    ],
}


# ---------------- Actualización del 22-nov-2026 (mediodía) ----------------
# Marcadores del fin de semana (ESPN) y la tabla de la Liga MX antes de la última fecha.
# Las fichas de días anteriores se quitan al subir al sitio (publicar_web.py).
FECHA = "22 nov 2026"

def _nov(clave, texto, **otros):
    U.setdefault(clave, {}).update(nov=texto, **otros)

_nov("Chivas|Cruz Azul",
     "El América perdió 1-0 en Monterrey ante Tigres y ya no puede ser líder. Cruz Azul (32) termina primero si gana o empata; Chivas (30) solo lo pasa si gana. Los dos ya están en la Liguilla, así que lo que se juega es la siembra.",
     riesgo="Clásico con la siembra en juego: partido cerrado y tenso. Paradela, con cuatro amarillas, podría cuidarse para no perderse el arranque de la Liguilla.")
_nov("Querétaro|Necaxa",
     "Querétaro quedó eliminado con los resultados del sábado: con 20 puntos ya no alcanza a los equipos de 25. Ninguno de los dos se juega nada.",
     riesgo="Partido sin nada en juego para ninguno: más rotación y menos intensidad de lo habitual.")
_nov("Atalanta|Inter de Milán",
     "El Inter llega como segundo y el miércoles recibe al Stuttgart, que empató 0-0 en Schalke. Lautaro empezaría en el banquillo por precaución; Thuram y Pio Esposito, arriba.")
_nov("Getafe|Atlético de Madrid",
     "El Atlético juega sin Lookman ni Cuti Romero, y Pubill sigue en duda. El miércoles recibe al Viking en Champions, donde necesita ganar.")
_nov("Marseille|Le Mans",
     "El Marsella llega con cinco victorias seguidas; el PSG, líder, ganó 3-2 en Niza el sábado y lo obliga a no fallar.")

# Champions: cómo llegan tras el fin de semana
_nov("Arsenal|Borussia Dortmund", "El Arsenal empató 2-2 en Newcastle sin Zubimendi ni Saka; Saliba volvió. El Dortmund ganó 1-0 en Mönchengladbach.")
_nov("Real Madrid|PSV", "El Madrid ganó 2-1 al Celta con Tchouaméni, Bernardo y Vinícius de vuelta.")
_nov("Manchester City|Napoli", "El City empató 1-1 con el Fulham; el Napoli ganó 1-0 al Torino pese a su defensa con bajas.")
_nov("RB Leipzig|Lens", "El Leipzig goleó 5-1 en Berlín al Union; el Lens empató 1-1 con el Toulouse.")
_nov("Como|AEK", "El Como ganó 2-0 al Cagliari sin Kean.")
_nov("Slovan Bratislava|Betis", "El Betis empató 1-1 en el derbi de Sevilla, con Cucho Hernández de vuelta.")
_nov("Sabah FK|Barcelona", "El Barça ganó 3-2 al Villarreal sin Christensen; Cubarsí empezó en el banquillo.")
_nov("Slavia Prague|Villarreal", "El Villarreal perdió 3-2 en el Camp Nou y llega con 3 puntos en Champions: el miércoles se juega la vida.")
_nov("PSG|Roma", "El PSG ganó 3-2 en Niza; la Roma goleó 5-1 en Parma con Dybala y Koné de vuelta.")
_nov("Lille|Bayern Múnich", "El Lille perdió 1-0 con el Lyon en el debut de Vicens; el Bayern empató 1-1 con el Colonia.")
_nov("Inter de Milán|Stuttgart", "El Stuttgart empató 0-0 en Schalke; el Inter juega este domingo en Bérgamo.")
_nov("Galatasaray|Aston Villa", "El Aston Villa empató 0-0 con el Sunderland y suma cuatro empates en sus últimos seis de liga.")
_nov("Brujas|Liverpool", "El Liverpool recibe este domingo al Manchester United, en el debut de Pochettino.")
_nov("Sporting de Lisboa|Manchester United", "El United juega este domingo en Anfield, primer partido de Pochettino, tres días antes de Lisboa.")

CLAVES = [
    ("Lo que dejó el fin de semana", "Sorpresas: Chelsea 1-4 Leeds, Hull 2-0 Brighton, Lille 0-1 Lyon, Bayern 1-1 Colonia y Athletic 0-1 Espanyol. Goleadas de la Roma (5-1 en Parma) y del Leipzig (5-1 en Berlín)."),
    ("Bajas que siguen", "Zubimendi y Saka (Arsenal), Lookman y Cuti Romero (Atlético), Christensen (Barça), Kean (Como) y Guirassy (Dortmund)."),
    ("Entrenadores nuevos", "Vicens debutó con victoria del Lyon en Lille. Pochettino debuta con el United en Anfield este domingo; ningún modelo mide ese efecto."),
    ("Dónde se rota", "En Champions, el Villarreal (en Praga) y el Atlético (ante el Viking) no pueden fallar; el Barça en Bakú y el Betis en Bratislava pueden rotar. En Liga MX, los ya clasificados cuidan tarjetas antes de la Liguilla."),
]
CLAVES_LIGA = {
    "Liga MX": [
        ("Lo que dejó el sábado", "Tigres 1-0 América, Pumas 0-2 Monterrey, Pachuca 2-0 Toluca y Santos 1-2 León. Monterrey (27) y León (26) entran a la Liguilla; Pumas queda fuera."),
        ("El liderato, hoy", "El América (30) ya no puede ser líder. Cruz Azul (32) termina primero si no pierde en el Akron; Chivas (30) solo lo pasa si gana."),
        ("El octavo lugar", "Tijuana, Santos y Pachuca terminaron con 25 puntos: el último boleto se decide por diferencia de goles. Querétaro, con 20, quedó eliminado."),
    ],
}
