"""Traductor de títulos por reglas.

Los títulos de kremlin.ru son formulaicos: casi todos empiezan con una de un
puñado de construcciones ("Meeting with President of...", "Press statements
following...", "Greetings on...") y siguen con cargos, instituciones, países,
efemérides y nombres propios. Un traductor automático general los arruina
justamente porque no reconoce la fórmula: "Press conference following visit to
China" le sale "conferencia de prensa previa visita a China" (al revés) y
"Russian-Chinese talks", "ruso-chino habla".

Este módulo traduce por reglas: primero busca la construcción inicial (de la
más larga a la más corta), después traduce el resto con una tabla de
vocabulario por frases (también de la más larga a la más corta) y al final
aplica las reglas del español que hacen falta para que no quede un engendro:
artículo antes de cargos e instituciones, contracciones "del" y "al",
adjetivos después del sustantivo y con concordancia, gentilicios compuestos
("ruso-chinas") y mayúsculas al estilo español.

Lo que no reconoce lo deja en inglés tal cual y baja la confianza: es mejor
dejar un nombre propio en inglés que inventarle una traducción.
"""

from __future__ import annotations

import re

try:  # como parte del paquete
    from .glosario import GLOSARIO
except ImportError:  # si se ejecuta el archivo suelto
    from verbostroika.traduccion.glosario import GLOSARIO

VERSION_TITULOS = "1.2"


# ---------------------------------------------------------------------------
# 1. Construcciones iniciales
# ---------------------------------------------------------------------------
# Se prueban de la más larga a la más corta sobre el principio del título.
# Ojo: "following" (tras) y "ahead of" (antes de) son opuestos.

CONSTRUCCIONES: dict[str, str] = {
    # reuniones
    "Meeting with President of": "Reunión con el Presidente de",
    "Meeting with Prime Minister of": "Reunión con el Primer Ministro de",
    "Meeting with Head of": "Reunión con el Jefe de",
    "Meeting with Chairman of": "Reunión con el Presidente de",
    "Meeting with Chairperson of": "Reunión con la Presidenta de",
    "Meeting with Governor of": "Reunión con el Gobernador de",
    "Meeting with Director of": "Reunión con el Director de",
    "Meeting with Mayor of": "Reunión con el Alcalde de",
    "Meeting with Patriarch": "Reunión con el Patriarca",
    "Meeting with representatives of": "Reunión con representantes de",
    "Meeting with members of": "Reunión con miembros de",
    "Meeting with heads of": "Reunión con jefes de",
    "Meeting with leaders of": "Reunión con líderes de",
    "Meeting with participants in": "Reunión con participantes de",
    "Meeting with participants of": "Reunión con participantes de",
    "Meeting with winners of": "Reunión con ganadores de",
    "Meeting with students of": "Reunión con estudiantes de",
    "Meeting with the leadership of": "Reunión con la dirección de",
    "Meeting with": "Reunión con",
    "Meeting on the results of": "Reunión sobre los resultados de",
    "Meeting on the situation in": "Reunión sobre la situación en",
    "Meeting on the development of": "Reunión sobre el desarrollo de",
    "Meeting on developing": "Reunión sobre el desarrollo de",
    "Meeting on implementing": "Reunión sobre la implementación de",
    "Meeting on improving": "Reunión sobre la mejora de",
    "Meeting on modernising": "Reunión sobre la modernización de",
    "Meeting on modernizing": "Reunión sobre la modernización de",
    "Meeting on socioeconomic development of": (
        "Reunión sobre el desarrollo socioeconómico de"
    ),
    "Meeting on socio-economic development of": (
        "Reunión sobre el desarrollo socioeconómico de"
    ),
    "Meeting on measures to": "Reunión sobre medidas para",
    "Meeting on": "Reunión sobre",
    "Meeting of the": "Reunión de",
    "Meeting of": "Reunión de",
    "Working meeting with Governor of": "Reunión de trabajo con el Gobernador de",
    "Working meeting with Head of": "Reunión de trabajo con el Jefe de",
    "Working meeting with Chairman of": "Reunión de trabajo con el Presidente de",
    "Working meeting with": "Reunión de trabajo con",
    "Working Meeting with": "Reunión de trabajo con",
    "Working meeting": "Reunión de trabajo",
    "Expanded meeting of the": "Reunión ampliada de",
    "Expanded meeting of": "Reunión ampliada de",
    "Expanded meeting with": "Reunión ampliada con",
    "Joint meeting of the": "Reunión conjunta de",
    "Joint meeting of": "Reunión conjunta de",
    "Informal meeting of": "Reunión informal de",
    "Informal meeting with": "Reunión informal con",
    "Enlarged meeting of": "Reunión ampliada de",
    "Beginning of meeting with": "Comienzo de la reunión con",
    "Beginning of working meeting with": "Comienzo de la reunión de trabajo con",
    "Beginning of the meeting with": "Comienzo de la reunión con",
    "Beginning of meeting on": "Comienzo de la reunión sobre",
    "Beginning of meeting of": "Comienzo de la reunión de",
    "Beginning of meeting": "Comienzo de la reunión",
    "Beginning of talks with": "Comienzo de las conversaciones con",
    "Beginning of talks": "Comienzo de las conversaciones",
    "Beginning of conversation with": "Comienzo de la conversación con",
    "Beginning of the conversation with": "Comienzo de la conversación con",
    "Beginning of": "Comienzo de",
    # conversaciones y llamados
    "Telephone conversation with": "Conversación telefónica con",
    "Telephone conversation": "Conversación telefónica",
    "Phone conversation with": "Conversación telefónica con",
    "Conversation with President of": "Conversación con el Presidente de",
    "Conversation with Prime Minister of": "Conversación con el Primer Ministro de",
    "Conversation with": "Conversación con",
    "Videoconference with": "Videoconferencia con",
    "Video linkup with": "Videoconferencia con",
    "Video conference call with": "Videoconferencia con",
    "Talks with President of": "Conversaciones con el Presidente de",
    "Talks with Prime Minister of": "Conversaciones con el Primer Ministro de",
    "Talks with": "Conversaciones con",
    # prensa
    "Press statements following talks with": (
        "Declaraciones a la prensa tras las conversaciones con"
    ),
    "Press statements following talks": (
        "Declaraciones a la prensa tras las conversaciones"
    ),
    "Press statements following": "Declaraciones a la prensa tras",
    "Press statements ahead of": "Declaraciones a la prensa antes de",
    "Press statements and answers to": "Declaraciones a la prensa y respuestas a",
    "Press statements": "Declaraciones a la prensa",
    "Press statement following": "Declaración a la prensa tras",
    "Press statement ahead of": "Declaración a la prensa antes de",
    "Press statement and answers to": "Declaración a la prensa y respuestas a",
    "Press statement": "Declaración a la prensa",
    "Media statements following": "Declaraciones a la prensa tras",
    "Media statements": "Declaraciones a la prensa",
    "Statements for the press following": "Declaraciones a la prensa tras",
    "Statements for the press": "Declaraciones a la prensa",
    "Statement for the press": "Declaración a la prensa",
    "Statements to the press": "Declaraciones a la prensa",
    "Joint news conference with": "Conferencia de prensa conjunta con",
    "Joint news conference following": "Conferencia de prensa conjunta tras",
    "Joint news conference": "Conferencia de prensa conjunta",
    "Joint press conference with": "Conferencia de prensa conjunta con",
    "Joint press conference following": "Conferencia de prensa conjunta tras",
    "News conference following": "Conferencia de prensa tras",
    "News conference ahead of": "Conferencia de prensa antes de",
    "News conference with": "Conferencia de prensa con",
    "News conference": "Conferencia de prensa",
    "Press conference following": "Conferencia de prensa tras",
    "Press conference ahead of": "Conferencia de prensa antes de",
    "Press conference with": "Conferencia de prensa con",
    "Press conference": "Conferencia de prensa",
    "Answers to journalists' questions following": (
        "Respuestas a las preguntas de los periodistas tras"
    ),
    "Answers to journalists' questions": (
        "Respuestas a las preguntas de los periodistas"
    ),
    "Answers to media questions": "Respuestas a las preguntas de la prensa",
    "Answers to questions from": "Respuestas a las preguntas de",
    "Answers to questions": "Respuestas a las preguntas",
    "Answer to a journalist's question": "Respuesta a la pregunta de un periodista",
    "Answers to": "Respuestas a",
    "Answer to": "Respuesta a",
    "Response to a journalist's question": (
        "Respuesta a la pregunta de un periodista"
    ),
    "Response to": "Respuesta a",
    "Interview to": "Entrevista a",
    "Interview with": "Entrevista con",
    "Excerpts from": "Extractos de",
    "Transcript of": "Transcripción de",
    "Article by": "Artículo de",
    "Statement by": "Declaración de",
    "Statement on": "Declaración sobre",
    "Statement following": "Declaración tras",
    "Comment on": "Comentario sobre",
    "Remarks at": "Palabras en",
    "Introductory Remarks at": "Palabras introductorias en",
    "Introductory remarks at": "Palabras introductorias en",
    "Introductory remarks": "Palabras introductorias",
    "Concluding Remarks at": "Palabras de cierre en",
    "Concluding remarks at": "Palabras de cierre en",
    "Concluding remarks": "Palabras de cierre",
    "Opening remarks at": "Palabras de apertura en",
    "Opening remarks": "Palabras de apertura",
    "Opening address at": "Discurso de apertura en",
    "Closing remarks at": "Palabras de cierre en",
    "Closing remarks": "Palabras de cierre",
    # discursos y mensajes
    "Speech by President of": "Discurso del Presidente de",
    "Speech by": "Discurso de",
    "Remarks by": "Palabras de",
    "Speech at the": "Discurso en",
    "Speech at a": "Discurso en una",
    "Speech at": "Discurso en",
    "Speeches at": "Discursos en",
    "Speech to": "Discurso ante",
    "Video address to participants in": "Mensaje en video a los participantes de",
    "Video address to participants of": "Mensaje en video a los participantes de",
    "Video address to": "Mensaje en video a",
    "Video address on the occasion of": "Mensaje en video con motivo de",
    "Video address on": "Mensaje en video sobre",
    "Video address at": "Mensaje en video en",
    "Video address": "Mensaje en video",
    "Video message to": "Mensaje en video a",
    "Video greeting to": "Saludo en video a",
    "Address to participants in": "Mensaje a los participantes de",
    "Address to participants of": "Mensaje a los participantes de",
    "Address to the Federal Assembly": "Mensaje a la Asamblea Federal",
    "Address to": "Mensaje a",
    "Address on the occasion of": "Mensaje con motivo de",
    "Address on": "Mensaje sobre",
    "Address at": "Mensaje en",
    "Address by": "Mensaje de",
    # saludos y felicitaciones
    "Greetings on the occasion of": "Saludo con motivo de",
    "Greetings to participants in": "Saludo a los participantes de",
    "Greetings to participants and guests of": (
        "Saludo a los participantes e invitados de"
    ),
    "Greetings to participants of": "Saludo a los participantes de",
    "Greetings to": "Saludo a",
    "Greetings on": "Saludo por",
    "Greeting to": "Saludo a",
    "Congratulations on the occasion of": "Felicitaciones con motivo de",
    "Congratulations to": "Felicitaciones a",
    "Congratulations on": "Felicitaciones por",
    "Condolences to": "Condolencias a",
    "Condolences over": "Condolencias por",
    "Message of condolences to": "Mensaje de condolencias a",
    # ceremonias y actos
    "Ceremony for presenting": "Ceremonia de entrega de",
    "Ceremony of presenting": "Ceremonia de entrega de",
    "Ceremony for the presentation of": "Ceremonia de entrega de",
    "Ceremony awarding": "Ceremonia de entrega de",
    "Ceremony to present": "Ceremonia de entrega de",
    "Ceremony to unveil": "Ceremonia de inauguración de",
    "Ceremony to launch": "Ceremonia de puesta en marcha de",
    "Ceremony to open": "Ceremonia de inauguración de",
    "Ceremony to sign": "Ceremonia de firma de",
    "Ceremony to lay": "Ceremonia de colocación de",
    "Ceremony launching": "Ceremonia de puesta en marcha de",
    "Ceremony opening": "Ceremonia de inauguración de",
    "Ceremony to mark": "Ceremonia con motivo de",
    "Ceremony marking": "Ceremonia con motivo de",
    "Ceremony for": "Ceremonia de",
    "Ceremony of": "Ceremonia de",
    "Opening ceremony of the": "Ceremonia de apertura de",
    "Opening ceremony of": "Ceremonia de apertura de",
    "Closing ceremony of the": "Ceremonia de clausura de",
    "Closing ceremony of": "Ceremonia de clausura de",
    "Presentation of the": "Entrega de",
    "Presentation of": "Entrega de",
    "Presenting the": "Entrega de",
    "Presenting state decorations": "Entrega de condecoraciones estatales",
    "Presenting": "Entrega de",
    "Unveiling of the": "Inauguración de",
    "Unveiling of": "Inauguración de",
    "Opening of the": "Inauguración de",
    "Opening of": "Inauguración de",
    "Opening the": "Inauguración de",
    "Opening a": "Inauguración de",
    "Launching the": "Puesta en marcha de",
    "Launching": "Puesta en marcha de",
    "Visiting the": "Visita a",
    "Celebration of": "Celebración de",
    "Celebrations marking": "Festejos con motivo de",
    "Launch of the": "Puesta en marcha de",
    "Launch of": "Puesta en marcha de",
    "Gala evening celebrating": "Gala en homenaje a",
    "Gala evening marking": "Gala con motivo de",
    "Gala evening": "Gala",
    "Gala concert marking": "Concierto de gala con motivo de",
    "Gala concert honouring": "Concierto de gala en homenaje a",
    "Gala concert": "Concierto de gala",
    "Gala reception marking": "Recepción de gala con motivo de",
    "Gala reception": "Recepción de gala",
    "Reception marking": "Recepción con motivo de",
    "Reception to celebrate": "Recepción en homenaje a",
    "Reception celebrating": "Recepción en homenaje a",
    "Reception in honour of": "Recepción en honor a",
    "Reception to mark": "Recepción con motivo de",
    "Reception for": "Recepción para",
    "Memorial service for": "Servicio funerario por",
    "Wreath-laying ceremony at": "Ceremonia de ofrenda floral en",
    "Monument to": "Monumento a",
    "Military parade": "Desfile militar",
    "Plenary session of the": "Sesión plenaria de",
    "Plenary session of": "Sesión plenaria de",
    "Plenary session": "Sesión plenaria",
    "Plenary meeting of": "Sesión plenaria de",
    "Visit to the": "Visita a",
    "Visit to": "Visita a",
    "Visiting": "Visita a",
    "Trip to": "Viaje a",
    "Tour of the": "Recorrida por",
    "Tour of": "Recorrida por",
    "Congress of the": "Congreso de",
    "Congress of": "Congreso de",
    "Session of the": "Sesión de",
    "Session of": "Sesión de",
    "State decorations": "Condecoraciones estatales",
    "The President": "El Presidente",
    "The Government": "El Gobierno",
}


# ---------------------------------------------------------------------------
# 2. Vocabulario: frases y palabras del resto del título
# ---------------------------------------------------------------------------

# Palabras funcionales (no cuentan como sustantivo para la concordancia).
FUNCIONALES: dict[str, str] = {
    # "the State of X" es el nombre largo de un país ("the State of
    # Palestine", "the State of Brunei Darussalam"). Sin esta frase, "state"
    # caía en la tabla de adjetivos ("estatal") y salía "Sultán de estatal de
    # Brunei". Va acá, entre las palabras funcionales y no entre los
    # sustantivos, porque termina en preposición: si fuera un sustantivo,
    # `_componer_nominales` lo tomaría por el núcleo de la frase y daría
    # vuelta el orden ("Brunéi Darussalam del Estado de"). Lleva el "the"
    # adentro para no pisar a "State Council" ni a "State Duma", que son otra
    # cosa, y la frase más larga "state of the nation address" le sigue
    # ganando porque el buscador prueba primero las frases largas.
    "the state of": "el Estado de",
    "of": "de",
    "with": "con",
    "and": "y",
    "on": "sobre",
    "to": "a",
    "for": "para",
    "in": "en",
    "at": "en",
    "by": "por",
    "from": "de",
    "between": "entre",
    "about": "sobre",
    "over": "por",
    "during": "durante",
    "during which": "en la que",
    "following": "tras",
    "after": "tras",
    "ahead of": "antes de",
    "prior to": "antes de",
    "before": "antes de",
    "on the eve of": "en la víspera de",
    "on the occasion of": "con motivo de",
    "on occasion of": "con motivo de",
    "as part of": "en el marco de",
    "within the framework of": "en el marco de",
    "in honour of": "en honor a",
    "in honor of": "en honor a",
    "in memory of": "en memoria de",
    "in connection with": "en relación con",
    "dedicated to": "dedicado a",
    "devoted to": "dedicado a",
    "marking": "con motivo de",
    "to mark": "con motivo de",
    "to celebrate": "en homenaje a",
    "honouring": "en homenaje a",
    "honoring": "en homenaje a",
    "celebrating": "en homenaje a",
    "together with": "junto con",
    "as well as": "y",
    "began with": "comenzó con",
    "took place": "se realizó",
    "took part in": "participó en",
    "hosted by": "que ofreció",
    "completed": "terminado",
    "killed": "muertos",
    "restored": "restaurado",
    "resolving": "la resolución de",
    "most": "los más",
    "entered": "entró",
    "calling": "el llamado a",
    "settling": "el arreglo de",
    "starts": "comienza",
    "concerning": "sobre",
    "toward": "hacia",
    "towards": "hacia",
    "capturing": "capturar",
    "commemorating": "en recuerdo de",
    "shown": "mostrado",
    "established": "creado",
    "supported": "apoyó",
    "proposed": "propuso",
    "answering": "respuestas a",
    "examining": "el examen de",
    "being built": "en construcción",
    "cleaning up": "la limpieza de",
    "won": "ganó",
    "cast": "emitió",
    "gone": "ido",
    "returned": "devuelto",
    "print": "prensa escrita",
    "has begun": "comenzó",
    "has taken place": "se realizó",
    "has been launched": "se puso en marcha",
    "has been": "fue",
    "begun": "comenzado",
    "has passed": "pasó",
    "passed": "pasó",
    "posted": "publiqué",
    "i": "yo",
    "my": "mi",
    "as": "como",
    "started": "comenzó",
    "boost": "impulso",
    "entering": "el ingreso a",
    "regulating": "la regulación de",
    "published": "publicó",
    "arising": "que surgen",
    "hit": "golpeó",
    "brought": "llevó",
    "inaugurating": "la inauguración de",
    "inaugurated": "inauguró",
    "providing": "la provisión de",
    "entitled": "titulado",
    "reported": "informó",
    "destroying": "la destrucción de",
    "left": "dejó",
    "transferring": "la transferencia de",
    "checked out": "revisó",
    "adopted": "adoptó",
    "decorating": "la condecoración de",
    "meets": "se reúne con",
    "ensure": "garantizar",
    "ensuring reliable": "la garantía de un confiable",
    "supplying": "el suministro de",
    "scouting": "exploración",
    "reach": "alcanzar",
    "passing": "el paso de",
    "dedicated": "dedicado",
    "deployed": "desplegado",
    "resettling": "el traslado de",
    "fulfilling": "el cumplimiento de",
    "attending": "asistencia a",
    "reviewed": "revisó",
    "declared": "declarado",
    "celebrating": "en homenaje a",
    "honouring": "en homenaje a",
    "regarding": "sobre",
    "aboard": "a bordo de",
    "across": "por",
    "above": "sobre",
    "several": "varios",
    "around": "alrededor de",
    "properly": "correctamente",
    "absolutely": "absolutamente",
    "posthumously": "póstumamente",
    "internationally": "internacionalmente",
    "officially": "oficialmente",
    "seven": "siete",
    "four": "cuatro",
    "five": "cinco",
    "six": "seis",
    "eight": "ocho",
    "nine": "nueve",
    "ten": "diez",
    "us": "nos",
    "him": "él",
    "be": "ser",
    "do": "hacer",
    "just": "solo",
    "top": "principal",
    "lead": "principal",
    "out": "",
    "injured": "heridos",
    "took": "tomó",
    "taken": "tomado",
    "took place": "se realizó",
    "discuss": "debatir",
    "discussed": "debatió",
    "implement": "implementar",
    "going": "en marcha",
    "via": "por",
    "near": "cerca de",
    "celebrates": "celebra",
    "wrapped up": "concluyó",
    "come to an end": "llegar a su fin",
    "optimising": "la optimización de",
    "optimizing": "la optimización de",
    "decentralising": "la descentralización de",
    "met with": "se reunió con",
    "met": "se reunió con",
    "visited": "visitó",
    "received": "recibió",
    "presented": "entregó",
    "signed": "firmó",
    "congratulated": "felicitó",
    "appointed": "designó",
    "launched": "puso en marcha",
    "attended": "asistió a",
    "chaired": "presidió",
    "held": "mantuvo",
    "awarded": "condecoró",
    "spoke at": "habló en",
    "is": "es",
    "are": "son",
    "has": "tiene",
    "will": "va a",
    "must": "debe",
    "who": "que",
    "their": "su",
    "his": "su",
    "its": "su",
    "no.": "n.º",
}

# Sustantivos y frases nominales.
VOCABULARIO: dict[str, str] = {
    # tipos de acto
    "meeting": "reunión",
    "meetings": "reuniones",
    "working meeting": "reunión de trabajo",
    "talks": "conversaciones",
    "negotiations": "negociaciones",
    "conversation": "conversación",
    "speech": "discurso",
    "speeches": "discursos",
    "remarks": "palabras",
    "opening remarks": "palabras de apertura",
    "address": "mensaje",
    "addresses": "mensajes",
    "video address": "mensaje en video",
    "statement": "declaración",
    "statements": "declaraciones",
    "news conference": "conferencia de prensa",
    "press conference": "conferencia de prensa",
    "conference": "conferencia",
    "conference call": "videoconferencia",
    "videoconference": "videoconferencia",
    "video linkup": "videoconferencia",
    "interview": "entrevista",
    "article": "artículo",
    "greetings": "saludo",
    "greeting": "saludo",
    "congratulations": "felicitaciones",
    "condolences": "condolencias",
    "session": "sesión",
    "plenary session": "sesión plenaria",
    "summit": "cumbre",
    "forum": "foro",
    "congress": "congreso",
    "ceremony": "ceremonia",
    "awards ceremony": "ceremonia de premiación",
    "awards": "premios",
    "award": "premio",
    "prize": "premio",
    "prizes": "premios",
    "decoration": "condecoración",
    "decorations": "condecoraciones",
    "state decorations": "condecoraciones estatales",
    "state awards": "condecoraciones estatales",
    "order": "orden",
    "orders": "órdenes",
    "medal": "medalla",
    "visit": "visita",
    "trip": "viaje",
    "working trip": "viaje de trabajo",
    "reception": "recepción",
    "concert": "concierto",
    "festival": "festival",
    "exhibition": "exposición",
    "contest": "concurso",
    "competition": "competencia",
    "games": "juegos",
    "olympics": "juegos olímpicos",
    "world cup": "Copa del Mundo",
    "cup": "copa",
    "championship": "campeonato",
    "parade": "desfile",
    "memorial service": "servicio funerario",
    "funeral": "funeral",
    "excerpts": "extractos",
    "transcript": "transcripción",
    "questions": "preguntas",
    "question": "pregunta",
    "answers": "respuestas",
    "answer": "respuesta",
    "comment": "comentario",
    "comments": "comentarios",
    "interviews": "entrevistas",
    "briefing": "sesión informativa",
    "linkup": "enlace",
    "event": "acto",
    "events": "actos",
    "celebrations": "festejos",
    "anniversary": "aniversario",
    "occasion": "ocasión",
    "memory": "memoria",
    "honour": "honor",
    "honor": "honor",
    "presentation": "entrega",
    "launch": "puesta en marcha",
    "opening": "inauguración",
    "signing": "firma",
    "results": "resultados",
    "outcome": "resultado",
    "outcomes": "resultados",
    "agenda": "agenda",
    "proposal": "propuesta",
    "proposals": "propuestas",
    "agreement": "acuerdo",
    "agreements": "acuerdos",
    "treaty": "tratado",
    "decree": "decreto",
    "law": "ley",
    "draft law": "proyecto de ley",
    "bill": "proyecto de ley",
    "budget": "presupuesto",
    "draft federal budget": "proyecto de presupuesto federal",
    "report": "informe",
    "letters of credence": "cartas credenciales",
    "letters of credentials": "cartas credenciales",
    "letters": "cartas",
    "ambassadors": "embajadores",
    "credentials": "credenciales",
    # personas, cargos
    "president": "Presidente",
    "presidents": "Presidentes",
    "vice president": "Vicepresidente",
    "prime minister": "Primer Ministro",
    "acting prime minister": "Primer Ministro interino",
    "deputy prime minister": "Viceprimer Ministro",
    "deputy prime ministers": "viceprimeros ministros",
    "prime ministers": "Primeros Ministros",
    "deputy ministers": "viceministros",
    "deputy chairmen": "vicepresidentes",
    "acting governors": "gobernadores interinos",
    "first deputy prime minister": "Primer Viceprimer Ministro",
    "premier": "Primer Ministro",
    "vice premier": "Viceprimer Ministro",
    "first vice premier": "Primer Viceprimer Ministro",
    "chancellor": "Canciller",
    "federal chancellor": "Canciller Federal",
    "minister": "Ministro",
    "ministers": "Ministros",
    "foreign minister": "Ministro de Relaciones Exteriores",
    "foreign ministers": "Ministros de Relaciones Exteriores",
    "defence minister": "Ministro de Defensa",
    "defense minister": "Ministro de Defensa",
    "defence ministers": "Ministros de Defensa",
    "interior minister": "Ministro del Interior",
    "finance minister": "Ministro de Finanzas",
    "energy minister": "Ministro de Energía",
    "health minister": "Ministro de Salud",
    "education minister": "Ministro de Educación",
    "culture minister": "Ministro de Cultura",
    "transport minister": "Ministro de Transporte",
    "agriculture minister": "Ministro de Agricultura",
    "emergencies minister": "Ministro de Emergencias",
    "justice minister": "Ministro de Justicia",
    "sports minister": "Ministro de Deportes",
    "deputy minister": "Viceministro",
    "minister of defence": "Ministro de Defensa",
    "minister of foreign affairs": "Ministro de Relaciones Exteriores",
    "minister of internal affairs": "Ministro del Interior",
    "minister of economic development": "Ministro de Desarrollo Económico",
    "minister of industry and trade": "Ministro de Industria y Comercio",
    "minister of regional development": "Ministro de Desarrollo Regional",
    "minister of finance": "Ministro de Finanzas",
    "minister of energy": "Ministro de Energía",
    "minister of agriculture": "Ministro de Agricultura",
    "minister of healthcare": "Ministro de Salud",
    "minister of health": "Ministro de Salud",
    "minister of education": "Ministro de Educación",
    "minister of culture": "Ministro de Cultura",
    "minister of transport": "Ministro de Transporte",
    "minister of justice": "Ministro de Justicia",
    "minister of labour": "Ministro de Trabajo",
    "minister of sport": "Ministro de Deportes",
    "minister of construction": "Ministro de Construcción",
    "minister of civil defence": "Ministro de Defensa Civil",
    "minister of emergency situations": "Ministro de Emergencias",
    "chairman": "Presidente",
    "chairperson": "Presidenta",
    "chairwoman": "Presidenta",
    "vice chairman": "Vicepresidente",
    "deputy chairman": "Vicepresidente",
    "speaker": "Presidente",
    "head": "Jefe",
    "heads": "jefes",
    "head of state": "Jefe de Estado",
    "heads of state": "Jefes de Estado",
    "heads of government": "Jefes de Gobierno",
    "acting head": "Jefe interino",
    "deputy head": "Jefe adjunto",
    "governor": "Gobernador",
    "governors": "Gobernadores",
    "acting governor": "Gobernador interino",
    "mayor": "Alcalde",
    "ambassador": "Embajador",
    "ambassadors": "embajadores",
    "secretary": "Secretario",
    "secretary general": "Secretario General",
    "secretary-general": "Secretario General",
    "un secretary-general": "Secretario General de la ONU",
    "state secretary": "Secretario de Estado",
    "press secretary": "Vocero",
    "director": "Director",
    "director general": "Director General",
    "director-general": "Director General",
    "secretary-general": "Secretario General",
    "who director-general": "Director General de la OMS",
    "un secretary-general": "Secretario General de la ONU",
    "general director": "Director General",
    "ceo": "Director General",
    "ceos": "Directores Generales",
    "rector": "Rector",
    "prosecutor general": "Fiscal General",
    "commissioner": "Comisionado",
    "commissioner for human rights": "Comisionado de Derechos Humanos",
    "human rights commissioner": "Comisionado de Derechos Humanos",
    "children's rights commissioner": "Comisionado de Derechos del Niño",
    "business ombudsman": "Defensor del Empresario",
    "plenipotentiary": "Representante Plenipotenciario",
    "presidential plenipotentiary envoy": (
        "Representante Plenipotenciario del Presidente"
    ),
    "plenipotentiary envoy": "Representante Plenipotenciario",
    "envoy": "Enviado",
    "special envoy": "Enviado Especial",
    "presidential aide": "Asesor Presidencial",
    "aide": "Asesor",
    "adviser": "Asesor",
    "advisor": "Asesor",
    "chief of staff": "Jefe de Gabinete",
    "patriarch": "Patriarca",
    "patriarch kirill": "Patriarca Kirill",
    "grand mufti": "Gran Muftí",
    "chief rabbi": "Gran Rabino",
    "king": "Rey",
    "queen": "Reina",
    "emir": "Emir",
    "crown prince": "Príncipe Heredero",
    "prince": "Príncipe",
    "sultan": "Sultán",
    "pope": "Papa",
    "supreme commander-in-chief": "Comandante en Jefe Supremo",
    "commander-in-chief": "Comandante en Jefe",
    "commander": "Comandante",
    "chief of the general staff": "Jefe del Estado Mayor General",
    "member": "miembro",
    "members": "miembros",
    "participants": "participantes",
    "representatives": "representantes",
    "representative": "representante",
    "leaders": "líderes",
    "leader": "líder",
    "leadership": "dirección",
    "officials": "funcionarios",
    "senior officials": "altos funcionarios",
    "staff": "personal",
    "personnel": "personal",
    "service personnel": "militares",
    "officers": "oficiales",
    "winners": "ganadores",
    "laureates": "laureados",
    "graduates": "egresados",
    "students": "estudiantes",
    "schoolchildren": "escolares",
    "teachers": "docentes",
    "scientists": "científicos",
    "young scientists": "científicos jóvenes",
    "journalists": "periodistas",
    "businesspeople": "empresarios",
    "business community": "comunidad empresarial",
    "entrepreneurs": "emprendedores",
    "industrialists": "industriales",
    "workers": "trabajadores",
    "veterans": "veteranos",
    "residents": "habitantes",
    "citizens": "ciudadanos",
    "public": "público",
    "community": "comunidad",
    "youth": "juventud",
    "young people": "jóvenes",
    "children": "niños",
    "families": "familias",
    "volunteers": "voluntarios",
    "athletes": "deportistas",
    "team": "equipo",
    "national team": "selección nacional",
    "olympic team": "equipo olímpico",
    "doctors": "médicos",
    "professionals": "profesionales",
    "experts": "expertos",
    "designers": "diseñadores",
    "actor": "actor",
    "activists": "activistas",
    "guests": "invitados",
    "victims": "víctimas",
    "flood victims": "víctimas de la inundación",
    "heroes": "héroes",
    "hero": "héroe",
    "hero of labour": "Héroe del Trabajo",
    "deputies": "diputados",
    "senators": "senadores",
    "legislators": "legisladores",
    "mothers": "madres",
    "nuns": "monjas",
    "trusted representatives": "representantes de confianza",
    # instituciones rusas
    "security council": "Consejo de Seguridad",
    "state council": "Consejo de Estado",
    "state council presidium": "Presidium del Consejo de Estado",
    "presidium": "Presidium",
    "federal assembly": "Asamblea Federal",
    "state duma": "Duma Estatal",
    "duma": "Duma",
    "federation council": "Consejo de la Federación",
    "government": "Gobierno",
    "cabinet": "Gabinete",
    "supreme court": "Corte Suprema",
    "constitutional court": "Tribunal Constitucional",
    "court": "tribunal",
    "central bank": "Banco Central",
    "bank": "banco",
    "ministry": "Ministerio",
    "defence ministry": "Ministerio de Defensa",
    "defense ministry": "Ministerio de Defensa",
    "interior ministry": "Ministerio del Interior",
    "foreign ministry": "Ministerio de Relaciones Exteriores",
    "emergencies ministry": "Ministerio de Emergencias",
    "finance ministry": "Ministerio de Finanzas",
    "health ministry": "Ministerio de Salud",
    "education ministry": "Ministerio de Educación",
    "energy ministry": "Ministerio de Energía",
    "ministry of defence": "Ministerio de Defensa",
    "ministry of foreign affairs": "Ministerio de Relaciones Exteriores",
    "ministry of internal affairs": "Ministerio del Interior",
    "general staff": "Estado Mayor General",
    "federal security service": "Servicio Federal de Seguridad",
    # El organismo recaudador ruso. En inglés el modificador va adelante
    # ("Taxation Service"), en español el nombre oficial lo lleva detrás,
    # así que la frase entera va en la tabla y no se arma por palabras.
    "federal taxation service": "Servicio Federal de Impuestos",
    "federal tax service": "Servicio Federal de Impuestos",
    "taxation service": "Servicio de Impuestos",
    "taxation": "impuestos",
    "foreign intelligence service": "Servicio de Inteligencia Exterior",
    "federal service": "Servicio Federal",
    "federal agency": "Agencia Federal",
    "service": "servicio",
    "agency": "agencia",
    "news agency": "agencia de noticias",
    "accounts chamber": "Cámara de Cuentas",
    "public chamber": "Cámara Cívica",
    "chamber": "cámara",
    "chamber of commerce": "Cámara de Comercio",
    "presidential council": "Consejo Presidencial",
    "presidential executive office": "Administración Presidencial",
    "executive office": "Administración",
    "presidential administration": "Administración Presidencial",
    "council": "Consejo",
    "councils": "Consejos",
    "commission": "Comisión",
    "committee": "Comité",
    "investigative committee": "Comité de Investigación",
    "central election commission": "Comisión Electoral Central",
    "military-industrial commission": "Comisión Militar-Industrial",
    "council of legislators": "Consejo de Legisladores",
    "board": "junta",
    "board of trustees": "Consejo de Administración",
    "board of directors": "Consejo de Administración",
    "supervisory council": "Consejo de Supervisión",
    "supervisory board": "Consejo de Supervisión",
    "prosecutor general's office": "Fiscalía General",
    "prosecutor's office": "Fiscalía",
    "armed forces": "Fuerzas Armadas",
    "russian armed forces": "Fuerzas Armadas de Rusia",
    "army": "Ejército",
    "navy": "Armada",
    "air force": "Fuerza Aérea",
    "national guard": "Guardia Nacional",
    "border guards": "Guardias Fronterizos",
    "academy of sciences": "Academia de Ciencias",
    "russian academy of sciences": "Academia de Ciencias de Rusia",
    "academy": "Academia",
    "university": "Universidad",
    "state university": "Universidad Estatal",
    "institute": "Instituto",
    "school": "escuela",
    "centre": "centro",
    "center": "centro",
    "research centre": "centro de investigación",
    "fund": "fondo",
    "foundation": "fundación",
    "society": "Sociedad",
    "russian geographical society": "Sociedad Geográfica Rusa",
    "union": "Unión",
    "federation": "Federación",
    "russian federation": "Federación de Rusia",
    "association": "Asociación",
    "organisation": "Organización",
    "organization": "Organización",
    "organisations": "organizaciones",
    "party": "partido",
    "united russia": "Rusia Unida",
    "russian popular front": "Frente Popular de Rusia",
    "popular front": "Frente Popular",
    "trade unions": "sindicatos",
    "corporation": "Corporación",
    "company": "empresa",
    "companies": "empresas",
    "plant": "planta",
    "factory": "fábrica",
    "theatre": "Teatro",
    "bolshoi theatre": "Teatro Bolshói",
    "kremlin": "Kremlin",
    "state of the nation address": "Mensaje sobre el estado de la nación",
    "direct line": "Línea Directa",
    # organismos internacionales
    "un": "ONU",
    "united nations": "Naciones Unidas",
    "un security council": "Consejo de Seguridad de la ONU",
    "un general assembly": "Asamblea General de la ONU",
    "general assembly": "Asamblea General",
    "cis": "CEI",
    "csto": "OTSC",
    "eaeu": "UEEA",
    "sco": "OCS",
    "brics": "BRICS",
    "g20": "G20",
    "g8": "G8",
    "apec": "APEC",
    "opec": "OPEP",
    "nato": "OTAN",
    "eu": "UE",
    "european union": "Unión Europea",
    "imf": "FMI",
    "wto": "OMC",
    "who": "OMS",
    "asean": "ASEAN",
    "iaea": "OIEA",
    "unesco": "UNESCO",
    "interpol": "Interpol",
    "ioc": "COI",
    "international olympic committee": "Comité Olímpico Internacional",
    "fifa": "FIFA",
    "eurasec": "EurAsEC",
    "african union": "Unión Africana",
    "arab league": "Liga Árabe",
    "eurasian economic union": "Unión Económica Euroasiática",
    "supreme eurasian economic council": (
        "Consejo Económico Supremo Euroasiático"
    ),
    "eurasian economic commission": "Comisión Económica Euroasiática",
    "collective security council": "Consejo de Seguridad Colectiva",
    "csto collective security council": (
        "Consejo de Seguridad Colectiva de la OTSC"
    ),
    "council of heads of state": "Consejo de Jefes de Estado",
    "heads of state council": "Consejo de Jefes de Estado",
    "council of heads of government": "Consejo de Jefes de Gobierno",
    "interstate council": "Consejo Interestatal",
    "parliamentary assembly": "Asamblea Parlamentaria",
    "international monetary fund": "Fondo Monetario Internacional",
    "world bank": "Banco Mundial",
    "red cross": "Cruz Roja",
    "olympic committee": "Comité Olímpico",
    "paralympic committee": "Comité Paralímpico",
    # temas
    "development": "desarrollo",
    "developing": "el desarrollo de",
    "socioeconomic development": "desarrollo socioeconómico",
    "socio-economic development": "desarrollo socioeconómico",
    "implementation": "implementación",
    "implementing": "la implementación de",
    "improving": "la mejora de",
    "improvement": "mejora",
    "modernisation": "modernización",
    "modernization": "modernización",
    "modernising": "la modernización de",
    "modernizing": "la modernización de",
    "supporting": "el apoyo a",
    "support": "apoyo",
    "support measures": "medidas de apoyo",
    "strengthening": "el fortalecimiento de",
    "establishment": "la creación de",
    "establishing": "la creación de",
    "creating": "la creación de",
    "creation": "creación",
    "building": "la construcción de",
    "construction": "construcción",
    "countering": "el combate a",
    "combating": "el combate a",
    "fighting": "el combate a",
    "ensuring": "la garantía de",
    "promoting": "la promoción de",
    "using": "el uso de",
    "use": "uso",
    "increasing": "el aumento de",
    "boosting": "el impulso a",
    "drafting": "la elaboración de",
    "enhancing": "la mejora de",
    "upgrading": "la modernización de",
    "preparations for": "los preparativos de",
    "preparing for": "los preparativos de",
    "awarding": "la entrega de",
    "presenting": "la entrega de",
    "unveiling": "la inauguración de",
    "eliminating": "la eliminación de",
    "restoring": "la restauración de",
    "relief": "asistencia",
    "relief efforts": "tareas de asistencia",
    "relief measures": "medidas de asistencia",
    "clean-up": "limpieza",
    "measures": "medidas",
    "measure": "medida",
    "issues": "cuestiones",
    "issue": "cuestión",
    "problems": "problemas",
    "situation": "situación",
    "prospects": "perspectivas",
    "priorities": "prioridades",
    "plan": "plan",
    "plans": "planes",
    "programme": "programa",
    "program": "programa",
    "project": "proyecto",
    "projects": "proyectos",
    "national projects": "proyectos nacionales",
    "strategy": "estrategia",
    "policy": "política",
    "reform": "reforma",
    "economy": "economía",
    "industry": "industria",
    "sector": "sector",
    "market": "mercado",
    "business": "negocios",
    "investment": "inversión",
    "finance": "finanzas",
    "taxes": "impuestos",
    "trade": "comercio",
    "energy": "energía",
    "gas": "gas",
    "oil": "petróleo",
    "oil industry": "industria petrolera",
    "coal": "carbón",
    "electricity": "electricidad",
    "nuclear power": "energía nuclear",
    "agriculture": "agricultura",
    "farm work": "trabajo agrícola",
    "fishing": "pesca",
    "transport": "transporte",
    "transportation": "transporte",
    "infrastructure": "infraestructura",
    "housing": "vivienda",
    "healthcare": "salud",
    "health": "salud",
    "medicine": "medicina",
    "education": "educación",
    "vocational education": "educación técnica",
    "science": "ciencia",
    "sciences": "ciencias",
    "innovation": "innovación",
    "technology": "tecnología",
    "technologies": "tecnologías",
    "digital technology": "tecnología digital",
    "microelectronics": "microelectrónica",
    "space": "espacio",
    "culture": "cultura",
    "arts": "artes",
    "art": "arte",
    "sport": "deporte",
    "sports": "deportes",
    "media": "prensa",
    "press": "prensa",
    "television": "televisión",
    "tv": "TV",
    "tv channel": "canal de TV",
    "channel": "canal",
    "newspaper": "diario",
    "security": "seguridad",
    "defence": "defensa",
    "defense": "defensa",
    "state defence order": "pedido estatal de defensa",
    "army games": "Juegos del Ejército",
    "war": "guerra",
    "peace": "paz",
    "peace plan": "plan de paz",
    "foreign policy": "política exterior",
    "human rights": "derechos humanos",
    "rights": "derechos",
    "civil society": "sociedad civil",
    "demography": "demografía",
    "demographic policy": "política demográfica",
    "employment": "empleo",
    "labour": "trabajo",
    "pensions": "jubilaciones",
    "wages": "salarios",
    "environment": "medio ambiente",
    "ecology": "ecología",
    "climate": "clima",
    "water resources": "recursos hídricos",
    "forests": "bosques",
    "wildfires": "incendios forestales",
    "wildfire": "incendio forestal",
    "fires": "incendios",
    "fire": "incendio",
    "flood": "inundación",
    "flooding": "inundaciones",
    "earthquake": "terremoto",
    "emergency": "emergencia",
    "emergencies": "emergencias",
    "terrorist attack": "atentado terrorista",
    "crash": "accidente",
    "plane crash": "accidente aéreo",
    "pandemic": "pandemia",
    "coronavirus": "coronavirus",
    "vaccine": "vacuna",
    "corruption": "corrupción",
    "crime": "delito",
    "migration": "migración",
    "tourism": "turismo",
    "regions": "regiones",
    "region": "región",
    "territory": "territorio",
    "district": "distrito",
    "federal district": "distrito federal",
    "republic": "República",
    "area": "área",
    "autonomous area": "distrito autónomo",
    "city": "ciudad",
    "town": "ciudad",
    "towns": "ciudades",
    "village": "pueblo",
    "port": "puerto",
    "ports": "puertos",
    "facilities": "instalaciones",
    "facility": "instalación",
    "hospital": "hospital",
    "clinic": "clínica",
    "monument": "monumento",
    "cathedral": "catedral",
    "church": "Iglesia",
    "mosque": "mezquita",
    "exercise": "ejercicio",
    "exercises": "ejercicios",
    "drills": "ejercicios",
    "weapons": "armas",
    "arms": "armamento",
    "equipment": "equipamiento",
    "ships": "buques",
    "ship": "buque",
    "submarine": "submarino",
    "submarines": "submarinos",
    # "grouping" es la palabra que kremlin.ru usa para la agrupación de
    # fuerzas (una formación militar), no para un agrupamiento cualquiera.
    "grouping": "agrupación",
    "groupings": "agrupaciones",
    # Las frases largas van además de las palabras sueltas porque el español
    # pluraliza el sustantivo modificador: "submarine grouping" no es
    # "agrupación de submarino" sino "agrupación de submarinos", y los
    # adjetivos que vienen delante en inglés son de los submarinos, no de la
    # agrupación, así que concuerdan en masculino plural y no en femenino
    # singular. Eso no se deduce palabra por palabra: va en la tabla.
    "submarine grouping": "agrupación de submarinos",
    "submarine groupings": "agrupaciones de submarinos",
    "nuclear-powered submarine grouping": (
        "agrupación de submarinos de propulsión nuclear"
    ),
    "multipurpose nuclear-powered submarine grouping": (
        "agrupación de submarinos polivalentes de propulsión nuclear"
    ),
    "aircraft": "aviones",
    "satellite": "satélite",
    "railway": "ferrocarril",
    "road": "ruta",
    "roads": "rutas",
    "bridge": "puente",
    "pipeline": "gasoducto",
    "power plant": "central eléctrica",
    "nuclear power plant": "central nuclear",
    # efemérides
    "victory day": "Día de la Victoria",
    "navy day": "Día de la Armada",
    "russian navy day": "Día de la Armada de Rusia",
    "defender of the fatherland day": "Día del Defensor de la Patria",
    "heroes of fatherland day": "Día de los Héroes de la Patria",
    "heroes of the fatherland day": "Día de los Héroes de la Patria",
    "russia day": "Día de Rusia",
    "teacher's day": "Día del Maestro",
    "teachers' day": "Día del Maestro",
    "knowledge day": "Día del Conocimiento",
    "national unity day": "Día de la Unidad Nacional",
    "unity day": "Día de la Unidad",
    "international women's day": "Día Internacional de la Mujer",
    "border guards day": "Día de los Guardias Fronterizos",
    "cosmonautics day": "Día de la Cosmonáutica",
    "city day": "Día de la Ciudad",
    "moscow city day": "Día de la Ciudad de Moscú",
    "railway workers' day": "Día de los Ferroviarios",
    "railway worker's day": "Día de los Ferroviarios",
    "miners' day": "Día del Minero",
    "rescuer's day": "Día del Rescatista",
    "rescuers' day": "Día del Rescatista",
    "rescue worker's day": "Día del Rescatista",
    "national guard day": "Día de la Guardia Nacional",
    "national guards' day": "Día de la Guardia Nacional",
    "interior ministry personnel day": (
        "Día del Personal del Ministerio del Interior"
    ),
    "security agency worker's day": (
        "Día del Trabajador de los Servicios de Seguridad"
    ),
    "investigation officers' day": "Día de los Investigadores",
    "senior citizens' day": "Día de los Adultos Mayores",
    "harvest day": "Día de la Cosecha",
    "name day": "Día del Santo",
    "day": "Día",
    "new year": "Año Nuevo",
    "new year's": "de Año Nuevo",
    "christmas": "Navidad",
    "easter": "Pascua",
    "great patriotic war": "Gran Guerra Patria",
    "world war ii": "Segunda Guerra Mundial",
    "battle of stalingrad": "Batalla de Stalingrado",
    "siege of leningrad": "Sitio de Leningrado",
    "liberation": "liberación",
    "year": "año",
    "years": "años",
    "century": "siglo",
    # fórmulas sueltas
    "journalists' questions": "las preguntas de los periodistas",
    "journalists' question": "la pregunta de un periodista",
    "media questions": "las preguntas de la prensa",
    "on the sidelines of": "al margen de",
    "in the format of": "en el formato de",
    "format": "formato",
    "restricted attendance": "en formato reducido",
    "restricted-attendance": "en formato reducido",
    "via videoconference": "por videoconferencia",
    "by videoconference": "por videoconferencia",
    "video": "video",
    "part": "parte",
    "zone": "zona",
    "special military operation": "operación militar especial",
    # agregados a partir de las palabras que quedaban sin traducir
    "agencies": "organismos",
    "law enforcement agencies": "organismos de seguridad",
    "law enforcement": "seguridad pública",
    "system": "sistema",
    "systems": "sistemas",
    "group": "grupo",
    "groups": "grupos",
    "working group": "grupo de trabajo",
    "parties": "partidos",
    "political parties": "partidos políticos",
    "states": "Estados",
    "countries": "países",
    "country": "país",
    "people": "pueblo",
    "operation": "operación",
    "operations": "operaciones",
    "consultations": "consultas",
    "aviation": "aviación",
    "election": "elección",
    "elections": "elecciones",
    "field": "ámbito",
    "stage": "etapa",
    "tournament": "torneo",
    "cooperation": "cooperación",
    "relations": "relaciones",
    "ties": "vínculos",
    "positions": "posiciones",
    "delegations": "delegaciones",
    "delegation": "delegación",
    "enterprises": "empresas",
    "enterprise": "empresa",
    "universities": "universidades",
    "schools": "escuelas",
    "higher education": "educación superior",
    "commanders": "comandantes",
    "command": "comando",
    "judges": "jueces",
    "courts": "tribunales",
    "communities": "comunidades",
    "associations": "asociaciones",
    "centres": "centros",
    "centers": "centros",
    "districts": "distritos",
    "units": "unidades",
    "unit": "unidad",
    "work": "trabajo",
    "combat": "combate",
    "cruiser": "crucero",
    "icebreaker": "rompehielos",
    "birthday": "cumpleaños",
    "holiday": "feriado",
    "floods": "inundaciones",
    "banner": "estandarte",
    "medals": "medallas",
    "medallists": "medallistas",
    "finalists": "finalistas",
    "complex": "complejo",
    "intelligence": "inteligencia",
    "missile": "misil",
    "missiles": "misiles",
    "production": "producción",
    "manufacturing": "fabricación",
    "shipbuilding": "construcción naval",
    "fuel": "combustible",
    "section": "sección",
    "news": "noticias",
    "employees": "empleados",
    "instructions": "instrucciones",
    "progress": "avance",
    "response": "respuesta",
    "start": "comienzo",
    "women": "mujeres",
    "men": "hombres",
    "title": "título",
    "hockey": "hockey",
    "ice hockey": "hockey sobre hielo",
    "football": "fútbol",
    "basketball": "básquet",
    "chess": "ajedrez",
    "victory": "Victoria",
    "day of memory and sorrow": "Día de la Memoria y el Dolor",
    "memory and sorrow": "memoria y dolor",
    "narrow format": "formato reducido",
    "restricted format": "formato reducido",
    "restricted-attendance format": "formato reducido",
    "expanded format": "formato ampliado",
    "review of the year": "Balance del año",
    "review": "balance",
    "lending": "crédito",
    "loan": "crédito",
    "deposit": "depósito",
    "single-industry towns": "ciudades monoindustriales",
    "metropolitan area": "área metropolitana",
    "waste treatment": "tratamiento de residuos",
    "recycling": "reciclado",
    "satellite group": "constelación satelital",
    "insurance market": "mercado de seguros",
    "insurance": "seguros",
    "oil industry": "industria petrolera",
    "gas industry": "industria del gas",
    "automobile industry": "industria automotriz",
    "transport industry": "industria del transporte",
    "aircraft manufacturing": "fabricación de aviones",
    "engine manufacturing": "fabricación de motores",
    "helicopter manufacturing": "fabricación de helicópteros",
    "air transport": "transporte aéreo",
    "legislative support": "respaldo legislativo",
    "state defence order implementation": (
        "implementación del pedido estatal de defensa"
    ),
    "fire-fighting efforts": "tareas de extinción de incendios",
    "efforts": "tareas",
    "spring flood": "crecida de primavera",
    "autumn farm work": "trabajo agrícola de otoño",
    "gold star": "Estrella de Oro",
    "mother heroine": "Madre Heroína",
    "parental glory": "Gloria Parental",
    "military glory": "Gloria Militar",
    "glory": "gloria",
    "fatherland": "Patria",
    "homeland": "Patria",
    "labour": "Trabajo",
    "science and innovation": "Ciencia e Innovación",
    "physical culture": "cultura física",
    "interethnic relations": "relaciones interétnicas",
    "civil society and human rights": "sociedad civil y derechos humanos",
    "strategic development": "desarrollo estratégico",
    "technological development": "desarrollo tecnológico",
    "priority national projects": "proyectos nacionales prioritarios",
    "open government": "Gobierno Abierto",
    "union state": "Estado de la Unión",
    "space station": "estación espacial",
    "international space station": "Estación Espacial Internacional",
    "world youth festival": "Festival Mundial de la Juventud",
    "youth festival": "Festival de la Juventud",
    "army games": "Juegos del Ejército",
    "universiade": "Universiada",
    "paralympic games": "Juegos Paralímpicos",
    "olympic games": "Juegos Olímpicos",
    "winter olympics": "Juegos Olímpicos de Invierno",
    "nanotechnology": "nanotecnología",
    "military technical forum": "Foro Militar-Técnico",
    "headquarters": "sede",
    "administration": "administración",
    "public administration": "administración pública",
    "national economy": "economía nacional",
    "office": "oficina",
    "prosecutor general's office board": "Junta de la Fiscalía General",
    "celebratory evening": "velada de gala",
    "evening": "velada",
    "celebration": "celebración",
    "celebrations": "festejos",
    "researchers": "investigadores",
    "specialists": "especialistas",
    "spheres": "ámbitos",
    "sphere": "ámbito",
    "choice": "opción",
    "pupils": "alumnos",
    "nominees": "nominados",
    "builders": "constructores",
    "farmers": "productores agrarios",
    "diplomats": "diplomáticos",
    "clergy": "clero",
    "crew": "tripulación",
    "cosmonauts": "cosmonautas",
    "firefighters": "bomberos",
    "rescuers": "rescatistas",
    "soldiers": "soldados",
    "troops": "tropas",
    "families": "familias",
    "family": "familia",
    "mother": "madre",
    "entrepreneurship": "emprendedurismo",
    "small business": "pequeñas empresas",
    "monetary policy": "política monetaria",
    "tax policy": "política tributaria",
    "social policy": "política social",
    "migration policy": "política migratoria",
    "youth policy": "política de juventud",
    "state programme": "programa estatal",
    "federal programme": "programa federal",
    "action plan": "plan de acción",
    # Estados Unidos: "US" solo como parte de una frase, para no confundirlo
    # con el pronombre "us"
    "us president": "Presidente de Estados Unidos",
    "us vice president": "Vicepresidente de Estados Unidos",
    "us secretary of state": "Secretario de Estado de Estados Unidos",
    "us congress": "Congreso de Estados Unidos",
    "us administration": "Gobierno de Estados Unidos",
    "us side": "parte estadounidense",
    "us delegation": "delegación de Estados Unidos",
    "tunnel": "túnel",
    "power station": "central eléctrica",
    "solar power station": "central solar",
    "power grid": "red eléctrica",
    "power supply": "suministro eléctrico",
    "power unit": "unidad de generación",
    "power units": "unidades de generación",
    "traffic": "tránsito",
    "rail traffic": "tránsito ferroviario",
    "motorway": "autopista",
    "highway": "autopista",
    "hub": "centro",
    "heating season": "temporada de calefacción",
    "season": "temporada",
    "textbooks": "libros de texto",
    "textbook": "libro de texto",
    "editors": "editores",
    "history": "historia",
    "extremism": "extremismo",
    "terrorism": "terrorismo",
    "preventing": "la prevención de",
    "prevention": "prevención",
    "safety": "seguridad",
    "standards": "normas",
    "asset management": "gestión de activos",
    "management": "gestión",
    "efficacy": "eficacia",
    "efficiency": "eficiencia",
    "national wealth fund": "Fondo Nacional de Riqueza",
    "wealth fund": "Fondo de Riqueza",
    "allocating": "la asignación de",
    "league": "Liga",
    "match": "partido",
    "gala match": "partido de gala",
    "attention": "atención",
    "adjustment": "ajuste",
    "tribute": "homenaje",
    "street": "calle",
    "house": "casa",
    "frontier": "frontera",
    "motherland": "Patria",
    "resources": "recursos",
    "subordination": "subordinación",
    "forestry": "forestal",
    "concept": "concepto",
    "monument to": "monumento a",
    "capital": "capital",
    "ties and cooperation": "vínculos y cooperación",
    # vocabulario de los títulos de 1999-2010 y agujeros que aparecieron al
    # revisar los títulos de menor confianza
    # cola larga de los títulos de menor confianza
    "post": "puesto",
    "journey": "travesía",
    "middle class": "clase media",
    "incomes": "ingresos",
    "naval exercise": "ejercicio naval",
    "volunteer": "voluntario",
    "volunteers forum": "foro de voluntarios",
    "phase": "fase",
    "memory watch": "Guardia de la Memoria",
    "regatta": "regata",
    "rowing": "remo",
    "cross-subsidisation": "subvención cruzada",
    "cross-subsidization": "subvención cruzada",
    "economies": "economías",
    "member economies": "economías miembro",
    "non-black earth": "de tierras no negras",
    "peacekeeping": "de paz",
    "peacekeeping mission": "misión de paz",
    "sinter plant": "planta de sinterizado",
    "exports": "exportaciones",
    "export": "exportación",
    "route": "ruta",
    "refining": "refinación",
    "oil refining": "refinación de petróleo",
    "residential": "residencial",
    "residential infrastructure": "infraestructura residencial",
    "assembly shop": "taller de montaje",
    "delivery": "entrega",
    "spatial development": "desarrollo territorial",
    "planners": "planificadores",
    "pursuing": "que siguen",
    "careers": "carreras",
    "teaching careers": "carreras docentes",
    "closed administrative territorial units": (
        "unidades territoriales administrativas cerradas"
    ),
    "administrative": "administrativo",
    "territorial": "territorial",
    "proposal-drafting": "de redacción de propuestas",
    "working group": "grupo de trabajo",
    "combined": "combinado",
    "police": "policía",
    "police force": "fuerza policial",
    "enforcement": "aplicación",
    "alternative": "alternativa",
    "contingent": "contingente",
    "peace-keeping contingent": "contingente de paz",
    "peacekeeping contingent": "contingente de paz",
    "inauguration": "toma de posesión",
    "inauguration ceremony": "ceremonia de toma de posesión",
    "model": "modelo",
    "integration": "integración",
    "letter": "carta",
    "voters": "votantes",
    "vote": "voto",
    "excursion": "recorrida",
    "message": "mensaje",
    "deals": "acuerdos",
    "tour": "recorrida",
    "stadium": "estadio",
    "site": "obra",
    "construction site": "obra en construcción",
    "conflict": "conflicto",
    "academics": "académicos",
    "completion": "finalización",
    "repair": "reparación",
    "station": "estación",
    "remembrance": "recuerdo",
    "holocaust remembrance": "recuerdo del Holocausto",
    "jubilee": "jubileo",
    "senate": "Senado",
    "problem": "problema",
    "genocide": "genocidio",
    "indicators": "indicadores",
    "guest": "invitado",
    "guests": "invitados",
    "draw": "sorteo",
    "fisheries": "pesquerías",
    "olympians": "olímpicos",
    "interests": "intereses",
    "airliner": "avión de pasajeros",
    "engineers": "ingenieros",
    "finals": "finales",
    "envoys": "enviados",
    "waterways": "vías navegables",
    "oilfield": "yacimiento petrolero",
    "types": "tipos",
    "animators": "animadores",
    "image": "imagen",
    "panel": "panel",
    "panel session": "sesión de panel",
    "exchange": "intercambio",
    "republics": "repúblicas",
    "resource": "recurso",
    "refurbishment": "renovación",
    "churches": "iglesias",
    "businesses": "empresas",
    "muftis": "muftíes",
    "legends": "leyendas",
    "hands": "manos",
    "complexes": "complejos",
    "capitals": "capitales",
    "masterpieces": "obras maestras",
    "collections": "colecciones",
    "diamond": "diamante",
    "periodicals": "publicaciones periódicas",
    "siege": "sitio",
    "iron works": "planta siderúrgica",
    "bike show": "encuentro de motos",
    "flash": "flash",
    "mega-grant": "mega-subsidio",
    "grant": "subsidio",
    "diesel": "diésel",
    "diesel fuel": "combustible diésel",
    "leak": "derrame",
    "time": "tiempo",
    "reserve": "reserva",
    "goals": "metas",
    "actions": "acciones",
    "marshal": "mariscal",
    "master plan": "plan maestro",
    "boxing": "boxeo",
    "boxing tournament": "torneo de boxeo",
    "aircrew": "tripulación de vuelo",
    "airlines": "aerolíneas",
    "sentiment": "ánimo",
    "public sentiment": "ánimo social",
    "plans": "planes",
    "agriculture in": "la agricultura en",
    "wildfire relief": "asistencia por incendios forestales",
    "fire relief": "asistencia por incendios",
    "wintering complex": "complejo de invernada",
    "command-and-staff exercise": "ejercicio de mando y estado mayor",
    "serial production": "producción en serie",
    "rare-earth metals": "tierras raras",
    "expedition": "expedición",
    "start-ups": "empresas emergentes",
    "startups": "empresas emergentes",
    "trade union": "sindicato",
    "trade unions": "sindicatos",
    "bandy": "bandy",
    "television company": "canal de televisión",
    "oil drilling": "perforación petrolera",
    "booster": "impulsor",
    "cars": "autos",
    "car": "auto",
    "car plant": "planta automotriz",
    "truck": "camión",
    "stage": "etapa",
    "field": "yacimiento",
    "commissions": "pone en servicio",
    "gas processing plant": "planta de procesamiento de gas",
    "gas pipeline": "gasoducto",
    "oil pipeline": "oleoducto",
    "command post": "puesto de mando",
    "gala": "gala",
    "relay": "posta",
    "condensate": "condensado",
    "gas condensate": "condensado de gas",
    "gold": "oro",
    "gold medal": "medalla de oro",
    "game": "juego",
    "class": "clase",
    "birth": "nacimiento",
    "host": "anfitrión",
    "chairmen": "presidentes",
    "prayer": "oración",
    "earth": "tierra",
    "metals": "metales",
    "figures": "figuras",
    "public figures": "figuras públicas",
    "spring": "primavera",
    "prisoner": "prisionero",
    "prisoners": "prisioneros",
    "veteran": "veterano",
    "supply": "suministro",
    "marathon": "maratón",
    "sections": "secciones",
    "entities": "entidades",
    "constituent entities": "entidades constitutivas",
    "bypass": "circunvalación",
    "flags": "banderas",
    "tennis": "tenis",
    "teams": "equipos",
    "approach": "enfoque",
    "threat": "amenaza",
    "threats": "amenazas",
    "change": "cambio",
    "climate change": "cambio climático",
    "fact": "hecho",
    "effectiveness": "eficacia",
    "force": "fuerza",
    "code": "código",
    "criminal code": "Código Penal",
    "tax code": "Código Tributario",
    "prizewinners": "premiados",
    "base": "base",
    "icon": "icono",
    "gate": "puerta",
    "analysts": "analistas",
    "readers": "lectores",
    "militant": "militante",
    "militants": "militantes",
    "loss": "pérdida",
    "democracy": "democracia",
    "act": "acto",
    "act of terror": "acto de terrorismo",
    "terror": "terrorismo",
    "grief": "dolor",
    "sailor": "marinero",
    "sailors": "marineros",
    "holidays": "feriados",
    "homes": "hogares",
    "boarding school": "internado",
    "photo": "foto",
    "welfare": "bienestar",
    "channels": "canales",
    "utility": "servicio público",
    "supporters": "simpatizantes",
    "candidate": "candidato",
    "candidates": "candidatos",
    "banners": "estandartes",
    "societies": "sociedades",
    "players": "jugadores",
    "deployment": "despliegue",
    "test range": "polígono de pruebas",
    "challenges": "desafíos",
    "hospice": "hospicio",
    "steel": "acero",
    "campus": "campus",
    "harvesting": "cosecha",
    "pension": "jubilación",
    "pensions system": "sistema de jubilaciones",
    "pension system": "sistema de jubilaciones",
    "budgets": "presupuestos",
    "stock market": "mercado de valores",
    "raw materials": "materias primas",
    "grid": "red",
    "figure skating": "patinaje artístico",
    "skating": "patinaje",
    "shareholders": "accionistas",
    "clubs": "clubes",
    "haematology": "hematología",
    "oncology": "oncología",
    "immunology": "inmunología",
    "targets": "metas",
    "relationship": "relación",
    "sister cities": "ciudades hermanas",
    "drilling": "perforación",
    "fountain": "fuente",
    "voting": "votación",
    "flame": "llama",
    "olympic flame": "llama olímpica",
    "millennium": "milenio",
    "help": "ayuda",
    "motherhood": "maternidad",
    "childhood": "infancia",
    "warships": "buques de guerra",
    "warship": "buque de guerra",
    "jazz": "jazz",
    "jazz festival": "festival de jazz",
    "embassy": "embajada",
    "investor": "inversor",
    "investor community": "comunidad inversora",
    "skills": "habilidades",
    "vocational skills": "habilidades técnicas",
    "manoeuvres": "maniobras",
    "maneuvers": "maniobras",
    "exercises": "ejercicios",
    "operations exercises": "ejercicios operativos",
    "metallurgical complex": "complejo metalúrgico",
    "artificial intelligence": "inteligencia artificial",
    "aerospace defence": "defensa aeroespacial",
    "pharmaceutical production": "producción farmacéutica",
    "cross years": "años cruzados",
    "power": "energía",
    "power industry": "industria energética",
    "power engineering": "ingeniería energética",
    "engineering": "ingeniería",
    "potential": "potencial",
    "blog": "blog",
    "video blog": "videoblog",
    "civilian": "civil",
    "civilians": "civiles",
    "lng": "GNL",
    "npp": "central nuclear",
    "unmanned": "no tripulado",
    "unmanned aerial vehicles": "drones",
    "academic": "académico",
    "journal": "revista",
    "magazine": "revista",
    "wall street journal": "Wall Street Journal",
    "entry": "entrada",
    "intergovernmental commission": "Comisión Intergubernamental",
    "flag": "bandera",
    "broadcasting": "radiodifusión",
    "broadcasting company": "empresa de radiodifusión",
    "cruise": "crucero",
    "cruise missile": "misil de crucero",
    "plane": "avión",
    "faction": "bancada",
    "paratroopers": "paracaidistas",
    "procurement": "compras",
    "state procurement": "compras estatales",
    "planning": "planificación",
    "achievements": "logros",
    "charity": "beneficencia",
    "tanker": "buque tanque",
    "plants": "plantas",
    "sanitary": "sanitario",
    "metro": "subte",
    "metro station": "estación de subte",
    "fight": "lucha",
    "place": "lugar",
    "honorary": "honorario",
    "funds": "fondos",
    "champions": "campeones",
    "food": "alimentos",
    "food market": "mercado de alimentos",
    "products": "productos",
    "non-governmental organisations": "organizaciones no gubernamentales",
    "non-governmental": "no gubernamental",
    "sinking": "hundimiento",
    "river": "río",
    "directors": "directores",
    "ice": "hielo",
    "list": "lista",
    "consumer": "consumidor",
    "consumer rights": "derechos del consumidor",
    "supplies": "suministros",
    "gas supplies": "suministros de gas",
    "action": "acción",
    "engine": "motor",
    "care": "atención",
    "healthcare system": "sistema de salud",
    "medical care": "atención médica",
    "assembly": "asamblea",
    "legislative assembly": "Asamblea Legislativa",
    "national assembly": "Asamblea Nacional",
    "trustees": "fideicomisarios",
    "drug control": "control de drogas",
    "drugs": "drogas",
    "drug": "droga",
    "monitoring": "monitoreo",
    "financial monitoring": "monitoreo financiero",
    "directorate": "dirección",
    "control directorate": "Dirección de Control",
    "guards": "guardias",
    "guard": "guardia",
    "timber": "madera",
    "timber industry": "industria maderera",
    "fleet": "flota",
    "pacific fleet": "Flota del Pacífico",
    "northern fleet": "Flota del Norte",
    "black sea fleet": "Flota del Mar Negro",
    "level": "nivel",
    "high level": "alto nivel",
    "judo": "judo",
    "sambo": "sambo",
    "paralympics": "Juegos Paralímpicos",
    "initiatives": "iniciativas",
    "initiative": "iniciativa",
    "speed": "velocidad",
    "high-speed": "de alta velocidad",
    "language": "idioma",
    "russian language": "idioma ruso",
    "servicemen": "militares",
    "serviceman": "militar",
    "discussion": "debate",
    "discussions": "debates",
    "round-table discussions": "mesas redondas",
    "round table": "mesa redonda",
    "discussion club": "club de debate",
    "border": "frontera",
    "border service": "Servicio de Fronteras",
    "bodies": "organismos",
    "law enforcement bodies": "organismos de seguridad",
    "control": "control",
    "regiment": "regimiento",
    "air": "aire",
    "air force": "Fuerza Aérea",
    "airborne": "aerotransportado",
    "airborne forces": "Fuerzas Aerotransportadas",
    "times": "veces",
    "museum": "museo",
    "bureau": "oficina",
    "processing": "procesamiento",
    "processing industry": "industria procesadora",
    "documents": "documentos",
    "document": "documento",
    "online": "en línea",
    "night": "noche",
    "cities": "ciudades",
    "parliament": "Parlamento",
    "dialogue": "diálogo",
    "judicial": "judicial",
    "judicial system": "sistema judicial",
    "advisory council": "consejo asesor",
    "radio": "radio",
    "internet": "Internet",
    "communist party": "Partido Comunista",
    "film": "cine",
    # Sin la frase, "film director" salía "cine Director": el español no
    # apila sustantivos, necesita la preposición y el orden al revés.
    "film director": "director de cine",
    "film directors": "directores de cine",
    "film industry": "industria del cine",
    "cinema": "cine",
    "documentary": "documental",
    "institutions": "instituciones",
    "institution": "institución",
    "division": "división",
    "muslim": "musulmán",
    "spiritual": "espiritual",
    "unity": "unidad",
    "mission": "misión",
    "lesson": "clase",
    "open lesson": "clase abierta",
    "club": "club",
    "monastery": "monasterio",
    "crisis": "crisis",
    "matters": "asuntos",
    "consumers": "consumidores",
    "recording": "grabación",
    "information": "información",
    "information security": "seguridad de la información",
    "information technology": "tecnología de la información",
    "deterrence": "disuasión",
    "nuclear deterrence": "disuasión nuclear",
    "standing conference": "conferencia permanente",
    "aquatics": "deportes acuáticos",
    "exhibitions": "exposiciones",
    "party congress": "congreso del partido",
    "search": "búsqueda",
    "transcripts": "transcripciones",
    "delegates": "delegados",
    "ranks": "rangos",
    "military ranks": "rangos militares",
    "top officers": "altos oficiales",
    "fighters": "combatientes",
    "militia": "milicia",
    "hostilities": "hostilidades",
    "career guidance": "orientación laboral",
    "singer": "cantante",
    "band": "banda",
    "fair": "feria",
    "trade fair": "feria comercial",
    "ground-breaking ceremony": "ceremonia de inicio de obras",
    "mourning": "duelo",
    "day of mourning": "día de duelo",
    "battery": "batería",
    "facility": "instalación",
    "cosmodrome": "cosmódromo",
    "spaceport": "cosmódromo",
    "shipyard": "astillero",
    "refinery": "refinería",
    "mine": "mina",
    "coal mine": "mina de carbón",
    "hostages": "rehenes",
    "terrorists": "terroristas",
    "tragedy": "tragedia",
    "sanctions": "sanciones",
    "oligarchs": "oligarcas",
    "privatisation": "privatización",
    "privatization": "privatización",
    "pension reform": "reforma de las jubilaciones",
    "housing and utilities": "vivienda y servicios públicos",
    "utilities": "servicios públicos",
    "monetisation": "monetización",
    "benefits": "beneficios",
    "subsidies": "subsidios",
    "tariffs": "tarifas",
    "inflation": "inflación",
    "rouble": "rublo",
    "ruble": "rublo",
    "debt": "deuda",
    "default": "cesación de pagos",
    "customs union": "Unión Aduanera",
    "accession": "adhesión",
    "wto accession": "adhesión a la OMC",
    "hostage": "rehén",
    "submarine fleet": "flota de submarinos",
    "disaster relief": "asistencia por catástrofe",
    "peacekeepers": "fuerzas de paz",
    "ceasefire": "alto el fuego",
    "settlement process": "proceso de arreglo",
    "constitution": "Constitución",
    "referendum": "referéndum",
    "amendments": "enmiendas",
    "radio station": "radio",
    "television channel": "canal de televisión",
    "terminal": "terminal",
    "disarmament": "desarme",
    "park": "parque",
    "manager": "gerente",
    "number": "cantidad",
    "civil servants": "empleados públicos",
    "powers": "competencias",
    "recipients": "beneficiarios",
    "mortgage": "hipoteca",
    "shop": "taller",
    "period": "período",
    "tension": "tensión",
    "end": "fin",
    "affairs": "asuntos",
    "state affairs": "Asuntos de Estado",
    "dprk": "RPDC",
    "mayors": "alcaldes",
    "seminar": "seminario",
    "legislation": "legislación",
    "control centre": "centro de control",
    "national defence": "defensa nacional",
    "networks": "cadenas",
    "tv networks": "cadenas de TV",
    "tv channels": "canales de TV",
    "opening ceremony": "ceremonia de apertura",
    "closing ceremony": "ceremonia de clausura",
    "sports games": "juegos deportivos",
    "culture days": "Días de la Cultura",
    "days": "días",
    "land of opportunity": "País de Oportunidades",
    "grain": "cereales",
    "grain market": "mercado de cereales",
    "stabilisation": "estabilización",
    "stabilization": "estabilización",
    "managing director": "Director Ejecutivo",
    "executive director": "Director Ejecutivo",
    "breakfast": "desayuno",
    "lunch": "almuerzo",
    "business council": "Consejo Empresarial",
    "business leaders": "líderes empresariales",
    "automobile plant": "planta automotriz",
    "producers": "productores",
    "fertiliser": "fertilizantes",
    "historians": "historiadores",
    "religions": "religiones",
    "parents": "padres",
    "campuses": "campus",
    "conclusion": "conclusión",
    "flag-raising": "izamiento de bandera",
    "oil field": "yacimiento petrolero",
    "gas field": "yacimiento de gas",
    "in the field of": "en el ámbito de",
    "order of parental glory": "Orden de Gloria Parental",
    "order of courage": "Orden al Coraje",
    "order of merit": "Orden al Mérito",
    "january": "enero",
    "february": "febrero",
    "march": "marzo",
    "april": "abril",
    "may": "mayo",
    "june": "junio",
    "july": "julio",
    "august": "agosto",
    "september": "septiembre",
    "october": "octubre",
    "november": "noviembre",
    "december": "diciembre",
    "authority": "autoridad",
    "palestinian national authority": "Autoridad Nacional Palestina",
    "chechen republic": "República de Chechenia",
    "altai republic": "República de Altái",
    "donetsk people's republic": "República Popular de Donetsk",
    "lugansk people's republic": "República Popular de Lugansk",
    "people's republic of china": "República Popular China",
    # Suelta hace falta igual: es la que mira el freno del pre-paso de los
    # posesivos. Sin ella, "People's Republic of China" se da vuelta a
    # "Republic of People" antes de que nadie busque el nombre entero, y
    # termina en "República del pueblo de China".
    "people's republic": "República Popular",
    # El parlamento chino: su nombre en español no se arma palabra por
    # palabra ("congreso del pueblo nacional"), es el nombre oficial.
    "national people's congress": "Asamblea Popular Nacional",
    "people's congress": "Asamblea Popular",
    # Nombre oficial de Laos: tampoco se arma palabra por palabra.
    "lao people's democratic republic": "República Democrática Popular Lao",
    # Corea del Norte y el parlamento norcoreano. Van enteros por el mismo
    # motivo que los de arriba, y además porque sin ellos el pre-paso que
    # da vuelta los posesivos agarra "Democratic People's Republic" y lo
    # deja en "República de Corea de pueblo democrático".
    "democratic people's republic of korea":
        "República Popular Democrática de Corea",
    "supreme people's assembly": "Asamblea Popular Suprema",
    # El congreso de la Iglesia ortodoxa rusa, que tampoco se arma palabra
    # por palabra ("Consejo de pueblo ruso mundial").
    "world russian people's council": "Consejo Popular Ruso Mundial",
    # Hace falta para que el pre-paso que convierte "X Republic" en "Republic
    # of X" no parta "Democratic Republic" al medio: `_guardar` respeta lo que
    # ya está en el vocabulario.
    "democratic republic": "República Democrática",
    "republic of belarus": "República de Bielorrusia",
    "republic of kazakhstan": "República de Kazajistán",
    "republic of dagestan": "República de Daguestán",
    "republic of tatarstan": "República de Tartaristán",
    "movement": "movimiento",
    "movements": "movimientos",
    "brigade": "brigada",
    "ecologists": "ecologistas",
    "animal protection": "protección animal",
    "protection": "protección",
    "teacher": "docente",
    "competitions": "concursos",
    "cultural heritage": "patrimonio cultural",
    "heritage": "patrimonio",
    "monuments": "monumentos",
    "volunteer movements": "movimientos de voluntarios",
    "discussing": "el debate de",
    "parameters": "parámetros",
    "draft": "proyecto de",
    "armament": "armamento",
    "state armament programme": "programa estatal de armamento",
    "reconstruction": "reconstrucción",
    "expanding": "la ampliación de",
    "boundaries": "límites",
    "harvest": "cosecha",
    "outlook": "perspectiva",
    "championships": "campeonatos",
    "world championships": "campeonatos mundiales",
    "drilling platform": "plataforma de perforación",
    "platform": "plataforma",
    "booster rocket": "cohete portador",
    "rocket": "cohete",
    "goods": "bienes",
    "commissioning": "puesta en servicio",
    "financing": "el financiamiento de",
    "graduating class": "promoción",
    "ways": "maneras",
    "ways to improve": "maneras de mejorar",
    "horizons": "horizontes",
    "partnership": "asociación",
    "strategic partnership": "asociación estratégica",
    "campaign": "campaña",
    "election campaign": "campaña electoral",
    "forces": "fuerzas",
    "reunification": "reunificación",
    "memorial": "memorial",
    "dinner": "cena",
    "working dinner": "cena de trabajo",
    "settlement": "arreglo",
    "conferring": "la entrega de",
    "cluster": "clúster",
    "disaster": "catástrofe",
    "journalist": "periodista",
    "nation": "nación",
    "academies": "academias",
    "commissions": "comisiones",
    "arbitration": "arbitraje",
    "network": "red",
    "investors": "inversores",
    "interbudgetary relations": "relaciones interpresupuestarias",
    "nuclear industry": "industria nuclear",
    "rail transport": "transporte ferroviario",
    "student": "estudiantil",
    "railways": "ferrocarriles",
    "connecting": "que conecta",
    "all russia": "toda Rusia",
    "all georgia": "toda Georgia",
    "moscow and all russia": "Moscú y toda Rusia",
    "economic forum": "Foro Económico",
    "investment forum": "Foro de Inversiones",
    "business forum": "Foro Empresarial",
    "media forum": "Foro de Medios",
    "youth forum": "Foro de la Juventud",
}

# Pronombres y nexos: aparecen en los títulos que son una oración entera
# ("Russia has no choice but to modernise its economy").
NEXOS: dict[str, str] = {
    "we": "nosotros",
    "our": "nuestro",
    "they": "ellos",
    "them": "ellos",
    "it": "ello",
    "this": "esto",
    "that": "ese",
    "these": "estos",
    "those": "aquellos",
    "all": "todos",
    "every": "cada",
    "each": "cada",
    "other": "otro",
    "others": "otros",
    "not": "no",
    "do not": "no",
    "does not": "no",
    "don't": "no",
    "no": "no",
    "more": "más",
    "most": "la mayoría de",
    "many": "muchos",
    "much": "mucho",
    "both": "ambos",
    "such": "tal",
    "very": "muy",
    "also": "también",
    "now": "ahora",
    "today": "hoy",
    "never": "nunca",
    "always": "siempre",
    "already": "ya",
    "through": "a través de",
    "under": "bajo",
    "against": "contra",
    "without": "sin",
    "among": "entre",
    "since": "desde",
    "until": "hasta",
    "while": "mientras",
    "when": "cuando",
    "where": "donde",
    "how": "cómo",
    "why": "por qué",
    "what": "qué",
    "if": "si",
    "because": "porque",
    "however": "sin embargo",
    "than": "que",
    "there": "allí",
    "but": "pero",
    "or": "o",
    "one": "uno",
    "two": "dos",
    "three": "tres",
    "into": "en",
    "out of": "de",
    "behalf": "nombre",
    "on behalf of": "en nombre de",
    "together": "juntos",
    "further": "más",
    "forward": "adelante",
    "should": "debe",
    "can": "puede",
    "may": "puede",
    "need": "necesita",
    "needs": "necesita",
    "require": "requiere",
    "requires": "requiere",
}

# Verbos y formas que aparecen en los títulos narrados
# ("Dmitry Medvedev met with...").
VERBOS: dict[str, str] = {
    "were": "fueron",
    "was": "fue",
    "been": "sido",
    "had": "tuvo",
    "have": "tienen",
    "answered": "respondió",
    "addressed": "se dirigió a",
    "made": "hizo",
    "hosted": "recibió a",
    "unveiled": "inauguró",
    "elected": "electo",
    "newly elected": "recién electo",
    "powered": "alimentado",
    "taking part in": "que participan en",
    "took part in": "participó en",
    "taking part": "que participan",
    "laying": "colocación de",
    "raising": "izamiento de",
    "writing": "redacción de",
    "launching": "puesta en marcha de",
    "began": "comenzó",
    "continued": "continuó",
    "arrived in": "llegó a",
    "spoke": "habló",
    "said": "dijo",
    "announced": "anunció",
    "approved": "aprobó",
    "instructed": "instruyó a",
    "inspected": "inspeccionó",
    "toured": "recorrió",
    "opened": "inauguró",
    "chaired a meeting": "presidió una reunión",
}

# Gentilicios: se usan solos ("Russian talks") y en compuestos
# ("Russian-Chinese talks" -> "conversaciones ruso-chinas").
GENTILICIOS: dict[str, str] = {
    "russian": "ruso",
    "soviet": "soviético",
    "chinese": "chino",
    "indian": "indio",
    "american": "estadounidense",
    "german": "alemán",
    "french": "francés",
    "italian": "italiano",
    "spanish": "español",
    "british": "británico",
    "english": "inglés",
    "japanese": "japonés",
    "korean": "coreano",
    "vietnamese": "vietnamita",
    "mongolian": "mongol",
    "turkish": "turco",
    "turkmenistani": "turcomano",
    "iranian": "iraní",
    "iraqi": "iraquí",
    "syrian": "sirio",
    "israeli": "israelí",
    "palestinian": "palestino",
    "egyptian": "egipcio",
    "libyan": "libio",
    "algerian": "argelino",
    "moroccan": "marroquí",
    "african": "africano",
    "brazilian": "brasileño",
    "argentine": "argentino",
    "argentinian": "argentino",
    "cuban": "cubano",
    "venezuelan": "venezolano",
    "mexican": "mexicano",
    "chilean": "chileno",
    "peruvian": "peruano",
    "canadian": "canadiense",
    "ukrainian": "ucraniano",
    "belarusian": "bielorruso",
    "belorussian": "bielorruso",
    "kazakhstani": "kazajo",
    "kazakh": "kazajo",
    "kyrgyz": "kirguís",
    "kyrgyzstani": "kirguís",
    "tajik": "tayiko",
    "tajikistani": "tayiko",
    "uzbek": "uzbeko",
    "uzbekistani": "uzbeko",
    "turkmen": "turcomano",
    "armenian": "armenio",
    "azerbaijani": "azerbaiyano",
    "georgian": "georgiano",
    "moldovan": "moldavo",
    "abkhazian": "abjasio",
    "ossetian": "osetio",
    "estonian": "estonio",
    "latvian": "letón",
    "lithuanian": "lituano",
    "polish": "polaco",
    "czech": "checo",
    "slovak": "eslovaco",
    "hungarian": "húngaro",
    "romanian": "rumano",
    "bulgarian": "búlgaro",
    "serbian": "serbio",
    "croatian": "croata",
    "slovenian": "esloveno",
    "greek": "griego",
    "cypriot": "chipriota",
    "austrian": "austríaco",
    "swiss": "suizo",
    "dutch": "neerlandés",
    "belgian": "belga",
    "danish": "danés",
    "swedish": "sueco",
    "norwegian": "noruego",
    "finnish": "finlandés",
    "icelandic": "islandés",
    "irish": "irlandés",
    "portuguese": "portugués",
    "indonesian": "indonesio",
    "malaysian": "malasio",
    "thai": "tailandés",
    "filipino": "filipino",
    "pakistani": "pakistaní",
    "bangladeshi": "bangladesí",
    "australian": "australiano",
    "qatari": "catarí",
    "saudi": "saudí",
    "emirati": "emiratí",
    "jordanian": "jordano",
    "lebanese": "libanés",
    "afghan": "afgano",
    # Los que faltaban y aparecen en kremlin.ru casi siempre dentro de un
    # gentilicio compuesto ("Russian-Bruneian talks", "Russian-Laotian
    # talks"): sin ellos el compuesto no se armaba y el título entero quedaba
    # en inglés, porque `_compuesto_nacional` necesita conocer las dos
    # mitades para animarse a traducir.
    "bruneian": "bruneano",
    "omani": "omaní",
    "laotian": "laosiano",
    "cuban-russian": "cubano-ruso",
    "european": "europeo",
    "asian": "asiático",
    "eurasian": "euroasiático",
    "latin american": "latinoamericano",
}

# Países y gentilicios en forma de sustantivo (no se declinan).
PAISES: dict[str, str] = {
    "russia": "Rusia",
    "china": "China",
    "india": "India",
    "united states": "Estados Unidos",
    "usa": "Estados Unidos",
    "germany": "Alemania",
    "france": "Francia",
    "italy": "Italia",
    "spain": "España",
    "united kingdom": "Reino Unido",
    "great britain": "Gran Bretaña",
    "japan": "Japón",
    "south korea": "Corea del Sur",
    "north korea": "Corea del Norte",
    "republic of korea": "República de Corea",
    "vietnam": "Vietnam",
    "mongolia": "Mongolia",
    "turkey": "Turquía",
    "turkiye": "Turquía",
    "iran": "Irán",
    "iraq": "Irak",
    "syria": "Siria",
    "israel": "Israel",
    "palestine": "Palestina",
    "egypt": "Egipto",
    "libya": "Libia",
    "algeria": "Argelia",
    "morocco": "Marruecos",
    "south africa": "Sudáfrica",
    "nigeria": "Nigeria",
    "angola": "Angola",
    "ethiopia": "Etiopía",
    "brazil": "Brasil",
    "argentina": "Argentina",
    "cuba": "Cuba",
    "venezuela": "Venezuela",
    "mexico": "México",
    "chile": "Chile",
    "peru": "Perú",
    "bolivia": "Bolivia",
    "nicaragua": "Nicaragua",
    "canada": "Canadá",
    "ukraine": "Ucrania",
    "moldova": "Moldavia",
    "armenia": "Armenia",
    "georgia": "Georgia",
    "estonia": "Estonia",
    "latvia": "Letonia",
    "lithuania": "Lituania",
    "poland": "Polonia",
    "czech republic": "República Checa",
    "slovakia": "Eslovaquia",
    "hungary": "Hungría",
    "romania": "Rumania",
    "bulgaria": "Bulgaria",
    "serbia": "Serbia",
    "croatia": "Croacia",
    "slovenia": "Eslovenia",
    "greece": "Grecia",
    "cyprus": "Chipre",
    "austria": "Austria",
    "switzerland": "Suiza",
    "netherlands": "Países Bajos",
    "belgium": "Bélgica",
    "denmark": "Dinamarca",
    "sweden": "Suecia",
    "norway": "Noruega",
    "finland": "Finlandia",
    "iceland": "Islandia",
    "ireland": "Irlanda",
    "portugal": "Portugal",
    "indonesia": "Indonesia",
    "malaysia": "Malasia",
    "thailand": "Tailandia",
    "philippines": "Filipinas",
    "pakistan": "Pakistán",
    "bangladesh": "Bangladés",
    "australia": "Australia",
    "new zealand": "Nueva Zelanda",
    "qatar": "Catar",
    "saudi arabia": "Arabia Saudita",
    "united arab emirates": "Emiratos Árabes Unidos",
    "jordan": "Jordania",
    "lebanon": "Líbano",
    "afghanistan": "Afganistán",
    "myanmar": "Myanmar",
    "laos": "Laos",
    # "Brunei Darussalam" es el nombre largo del país y así lo escribe
    # kremlin.ru; la frase larga va primero para que gane sobre "brunei".
    "brunei darussalam": "Brunéi Darussalam",
    "brunei": "Brunéi",
    "oman": "Omán",
    "cambodia": "Camboya",
    "singapore": "Singapur",
    "belarus": "Bielorrusia",
    "kazakhstan": "Kazajistán",
    "kyrgyzstan": "Kirguistán",
    "tajikistan": "Tayikistán",
    "uzbekistan": "Uzbekistán",
    "turkmenistan": "Turkmenistán",
    "azerbaijan": "Azerbaiyán",
    "abkhazia": "Abjasia",
    "south ossetia": "Osetia del Sur",
    "crimea": "Crimea",
    "sevastopol": "Sebastopol",
    "chechnya": "Chechenia",
    "donbass": "Donbás",
    # regiones y ciudades rusas que ya tienen forma fijada en español
    "kaliningrad": "Kaliningrado",
    "sakhalin": "Sajalín",
    "kamchatka": "Kamchatka",
    "krasnodar": "Krasnodar",
    "krasnoyarsk": "Krasnoyarsk",
    "rostov": "Rostov",
    "rostov-on-don": "Rostov del Don",
    "voronezh": "Vorónezh",
    "nizhny novgorod": "Nizhni Nóvgorod",
    "yekaterinburg": "Ekaterimburgo",
    "novosibirsk": "Novosibirsk",
    "vladivostok": "Vladivostok",
    "sochi": "Sochi",
    "kazan": "Kazán",
    "samara": "Samara",
    "saratov": "Sarátov",
    "volgograd": "Volgogrado",
    "murmansk": "Múrmansk",
    "arkhangelsk": "Arjánguelsk",
    "tyumen": "Tiumén",
    "chelyabinsk": "Cheliábinsk",
    "omsk": "Omsk",
    "tomsk": "Tomsk",
    "irkutsk": "Irkutsk",
    "khabarovsk": "Jabárovsk",
    "yakutia": "Yakutia",
    "buryatia": "Buriatia",
    "karelia": "Karelia",
    "bashkortostan": "Baskortostán",
    "tatarstan": "Tartaristán",
    "dagestan": "Daguestán",
    "ingushetia": "Ingusetia",
    "stavropol": "Stávropol",
    "belgorod": "Bélgorod",
    "bryansk": "Briansk",
    "kursk": "Kursk",
    "kemerovo": "Kémerovo",
    "smolensk": "Smolensk",
    "ryazan": "Riazán",
    "orenburg": "Oremburgo",
    "ulyanovsk": "Uliánovsk",
    "lugansk": "Lugansk",
    "donetsk": "Donetsk",
    "zaporozhye": "Zaporiyia",
    "kherson": "Jersón",
    "kiev": "Kiev",
    "kyiv": "Kiev",
    "burundi": "Burundi",
    "zimbabwe": "Zimbabue",
    "mali": "Malí",
    "sudan": "Sudán",
    "africa": "África",
    "europe": "Europa",
    "asia": "Asia",
    "america": "América",
    "latin america": "América Latina",
    "middle east": "Medio Oriente",
    "moscow": "Moscú",
    "st petersburg": "San Petersburgo",
    "saint petersburg": "San Petersburgo",
    "far east": "Lejano Oriente",
    "russian far east": "Lejano Oriente ruso",
    "arctic": "Ártico",
    "siberia": "Siberia",
    "caucasus": "Cáucaso",
    "north caucasus": "Cáucaso Norte",
    "urals": "Urales",
    "volga": "Volga",
    "black sea": "mar Negro",
    "baltic": "Báltico",
    "caspian": "Caspio",
}

# Adjetivos que en español van detrás del sustantivo.
ADJETIVOS: dict[str, str] = {
    "international": "internacional",
    "national": "nacional",
    "regional": "regional",
    "interregional": "interregional",
    "interethnic": "interétnico",
    "interstate": "interestatal",
    "federal": "federal",
    "state": "estatal",
    "public": "público",
    "civil": "civil",
    "military": "militar",
    "military-industrial": "militar-industrial",
    "economic": "económico",
    "socioeconomic": "socioeconómico",
    "socio-economic": "socioeconómico",
    "political": "político",
    "social": "social",
    "cultural": "cultural",
    "humanitarian": "humanitario",
    "scientific": "científico",
    "technological": "tecnológico",
    "technical": "técnico",
    "digital": "digital",
    "nuclear": "nuclear",
    "atomic": "atómico",
    "strategic": "estratégico",
    "energy": "energético",
    "financial": "financiero",
    "legislative": "legislativo",
    "legal": "jurídico",
    "parliamentary": "parlamentario",
    "presidential": "presidencial",
    "constitutional": "constitucional",
    "annual": "anual",
    "monthly": "mensual",
    "informal": "informal",
    "joint": "conjunto",
    "expanded": "ampliado",
    "enlarged": "ampliado",
    "plenary": "plenario",
    "open": "abierto",
    "new": "nuevo",
    "modern": "moderno",
    "current": "actual",
    "future": "futuro",
    "young": "joven",
    "olympic": "olímpico",
    "paralympic": "paralímpico",
    "orthodox": "ortodoxo",
    "supreme": "supremo",
    "acting": "interino",
    "special": "especial",
    "general": "general",
    "central": "central",
    "eastern": "oriental",
    "western": "occidental",
    "northern": "septentrional",
    "southern": "meridional",
    "northwestern": "noroccidental",
    "autonomous": "autónomo",
    "collective": "colectivo",
    "patriotic": "patrio",
    "winter": "de invierno",
    "summer": "de verano",
    "working": "de trabajo",
    "long-term": "de largo plazo",
    "high-precision": "de alta precisión",
    "high-tech": "de alta tecnología",
    "hi-tech": "de alta tecnología",
    "medical": "médico",
    "industrial": "industrial",
    "agricultural": "agrícola",
    "ecological": "ecológico",
    "environmental": "ambiental",
    "educational": "educativo",
    "historical": "histórico",
    "religious": "religioso",
    "interfaith": "interreligioso",
    "foreign": "extranjero",
    "domestic": "interno",
    "global": "global",
    "world": "mundial",
    "popular": "popular",
    "unregistered": "no registrado",
    "senior": "de alto rango",
    "leading": "principal",
    "major": "principal",
    "main": "principal",
    "best": "mejor",
    "permanent": "permanente",
    "professional": "profesional",
    "local": "local",
    "municipal": "municipal",
    "higher": "superior",
    "final": "final",
    "former": "ex",
    "comprehensive": "integral",
    "core": "central",
    "high": "alto",
    "low": "bajo",
    "large": "grande",
    "small": "pequeño",
    "metropolitan": "metropolitano",
    "naval": "naval",
    "space": "espacial",
    "orbital": "orbital",
    "satellite": "satelital",
    "electronic": "electrónico",
    "chemical": "químico",
    "biological": "biológico",
    "urban": "urbano",
    "rural": "rural",
    "maritime": "marítimo",
    "arctic": "ártico",
    "pacific": "del Pacífico",
    "trans-baikal": "transbaikal",
    "anti-monopoly": "antimonopolio",
    "petrochemical": "petroquímico",
    "intergovernmental": "intergubernamental",
    "supervisory": "de supervisión",
    "pressing": "urgente",
    "coal-mining": "carbonífero",
    "most pressing": "más urgente",
    "executive": "ejecutivo",
    "commemorative": "conmemorativo",
    "high-level": "de alto nivel",
    "electoral": "electoral",
    "martial": "marcial",
    "literary": "literario",
    "successful": "exitoso",
    "weekly": "semanal",
    "daily": "diario",
    "latest": "último",
    "efficient": "eficiente",
    "safe": "seguro",
    "real": "real",
    "equal": "igual",
    "mechanical": "mecánico",
    "internal": "interno",
    "rare": "escaso",
    "perinatal": "perinatal",
    "wild": "silvestre",
    "natural": "natural",
    "ministerial": "ministerial",
    "consultative": "consultivo",
    "amateur": "amateur",
    "anti-terrorist": "antiterrorista",
    "anti-drug": "antidrogas",
    "preliminary": "preliminar",
    "centralised": "centralizado",
    "centralized": "centralizado",
    "thermal": "térmico",
    "theatrical": "teatral",
    "military-patriotic": "militar-patriótico",
    "imperial": "imperial",
    "complete": "completo",
    "nazi": "nazi",
    "auxiliary": "auxiliar",
    "agro-industrial": "agroindustrial",
    "high-potential": "de alto potencial",
    "targeted": "focalizado",
    "female": "femenino",
    "newly": "recién",
    "some": "algunos",
    "exporting": "exportador",
    "offshore": "marino",
    "talented": "talentoso",
    "mayoral": "municipal",
    "artificial": "artificial",
    "epidemiological": "epidemiológico",
    "genetic": "genético",
    "pharmaceutical": "farmacéutico",
    "metallurgical": "metalúrgico",
    "aerospace": "aeroespacial",
    "counter-terrorist": "antiterrorista",
    "large-scale": "de gran escala",
    "state-owned": "estatal",
    "independent": "independiente",
    "barrier-free": "sin barreras",
    "disabled": "con discapacidad",
    "inter-budgetary": "interpresupuestario",
    "interbudgetary": "interpresupuestario",
    "merited": "destacado",
    "prosecutorial": "fiscal",
    "deep-water": "de aguas profundas",
    "symbolic": "simbólico",
    "reliable": "confiable",
    "stable": "estable",
    "crude": "crudo",
    "non-parliamentary": "no parlamentario",
    "guided-missile": "de misiles guiados",
    "crucial": "clave",
    "united": "unido",
    "prosperous": "próspero",
    "serious": "serio",
    "big": "grande",
    "direct": "directo",
    "different": "distinto",
    "dilapidated": "deteriorado",
    "environmentally friendly": "ecológico",
    "rail": "ferroviario",
    "entire": "entero",
    "certain": "cierto",
    "additional": "adicional",
    "light": "ligero",
    "electric": "eléctrico",
    "human": "humano",
    "common": "común",
    "great": "gran",
    "traditional": "tradicional",
    "trilateral": "trilateral",
    "bilateral": "bilateral",
    "up-to-date": "moderno",
    "nuclear-powered": "de propulsión nuclear",
    # "multipurpose" es el adjetivo con el que kremlin.ru describe a los
    # submarinos y a los buques que sirven para varias misiones: en español
    # militar es "polivalente", no "multipropósito".
    "multipurpose": "polivalente",
    "multi-purpose": "polivalente",
    "extended": "ampliado",
    "siberian": "siberiano",
    "crimean": "de Crimea",
    "jewish": "judío",
    "islamic": "islámico",
    "christian": "cristiano",
    "democratic": "democrático",
    "civic": "cívico",
    "diplomatic": "diplomático",
    "hydroelectric": "hidroeléctrico",
    "demographic": "demográfico",
    "criminal": "penal",
    "constituent": "constituyente",
    "expanded-format": "en formato ampliado",
    "restricted-format": "en formato reducido",
    "narrow-format": "en formato reducido",
    "active": "activo",
    "nationwide": "de alcance nacional",
    "charitable": "de beneficencia",
    "fundamental": "fundamental",
    "unified": "unificado",
    "official": "oficial",
    "key": "clave",
    "top-level": "de alto nivel",
    "socially oriented": "de orientación social",
    "universal": "universal",
    "sustainable": "sostenible",
    "innovative": "innovador",
    "creative": "creativo",
    "vocational": "técnico",
    "secondary": "secundario",
    "primary": "primario",
    "customs": "aduanero",
    "tax": "tributario",
    "banking": "bancario",
    "corporate": "corporativo",
    "private": "privado",
}

# Adjetivos que en español van delante del sustantivo.
ADJETIVOS_PRE: dict[str, str] = {
    "first": "primero",
    "second": "segundo",
    "third": "tercero",
    "fourth": "cuarto",
    "fifth": "quinto",
    "sixth": "sexto",
    "seventh": "séptimo",
    "eighth": "octavo",
    "ninth": "noveno",
    "tenth": "décimo",
    "last": "último",
    "next": "próximo",
    "all-russia": "panruso",
    "all-russian": "panruso",
}

# Genitivos sajones: se mueven detrás del sustantivo.
GENITIVOS: dict[str, str] = {
    "russia's": "de Rusia",
    "president's": "del Presidente",
    "country's": "del país",
    "world's": "del mundo",
    "government's": "del Gobierno",
    "people's": "del pueblo",
    "children's": "de niños",
    "women's": "de mujeres",
    "workers'": "de los trabajadores",
    "veterans'": "de los veteranos",
    "students'": "de los estudiantes",
    "journalists'": "de los periodistas",
    "nation's": "de la nación",
    "ministry's": "del Ministerio",
    "city's": "de la ciudad",
}

# Primeras palabras españolas que piden artículo cuando van detrás de
# preposición: cargos e instituciones.
_CARGOS = {
    "presidente", "presidenta", "presidentes", "primer", "ministro",
    "ministros", "viceministro", "viceprimer", "vicepresidente", "jefe",
    "jefes", "gobernador", "gobernadores", "canciller", "embajador",
    "embajadores", "director", "directores", "secretario", "patriarca",
    "alcalde", "rector", "fiscal", "comandante", "emir", "rey", "reina",
    "príncipe", "papa", "vocero", "comisionado", "representante",
    "enviado", "asesor", "líder", "líderes", "muftí", "rabino",
    "gran", "héroe", "sultán", "defensor",
}

_INSTITUCIONES = {
    "consejo", "consejos", "duma", "asamblea", "ministerio", "cámara",
    "academia", "gobierno", "gabinete", "administración", "comisión",
    "comité", "tribunal", "corte", "banco", "servicio", "agencia", "oficina",
    "fiscalía", "guardia", "armada", "ejército", "fuerza", "fuerzas",
    "universidad", "instituto", "fundación", "sociedad", "federación",
    "presidium", "junta", "parlamento", "senado", "iglesia", "teatro",
    "día", "aniversario", "victoria", "región", "territorio", "república",
    "conversaciones", "negociaciones", "cumbre", "foro", "sesión",
    "ceremonia", "congreso", "desfile", "concurso",
    # "agrupación" (de fuerzas) pide artículo detrás de preposición, igual
    # que "fuerza" o "armada": "el desarrollo de la agrupación", no "de
    # agrupación".
    "agrupación", "agrupaciones",
    "kremlin", "unión", "organización", "asociación", "corporación",
    "estado", "duma", "frente", "naciones", "onu", "otsc", "cei", "ueea",
    "ocs", "otan", "ue", "fmi", "omc", "oms", "oiea", "unesco", "coi",
    "opep",
}

# Género y número de las palabras españolas que produce el traductor
# (solo las que el heurístico de terminaciones erraría).
_GENERO: dict[str, tuple[str, str]] = {
    "día": ("m", "s"),
    "días": ("m", "p"),
    "programa": ("m", "s"),
    "programas": ("m", "p"),
    "sistema": ("m", "s"),
    "problema": ("m", "s"),
    "problemas": ("m", "p"),
    "tema": ("m", "s"),
    "clima": ("m", "s"),
    "presidente": ("m", "s"),
    "presidenta": ("f", "s"),
    "presidentes": ("m", "p"),
    "primer": ("m", "s"),
    "mapa": ("m", "s"),
    "planeta": ("m", "s"),
    "deporte": ("m", "s"),
    "deportes": ("m", "p"),
    "arte": ("m", "s"),
    "artes": ("f", "p"),
    "informe": ("m", "s"),
    "mensaje": ("m", "s"),
    "mensajes": ("m", "p"),
    "viaje": ("m", "s"),
    "paquete": ("m", "s"),
    "puente": ("m", "s"),
    "presidium": ("m", "s"),
    "foro": ("m", "s"),
    "kremlin": ("m", "s"),
    "video": ("m", "s"),
    "canal": ("m", "s"),
    "general": ("m", "s"),
    "ley": ("f", "s"),
    "leyes": ("f", "p"),
    "paz": ("f", "s"),
    "red": ("f", "s"),
    "cumbre": ("f", "s"),
    "cumbres": ("f", "p"),
    "ciudad": ("f", "s"),
    "ciudades": ("f", "p"),
    "juventud": ("f", "s"),
    "salud": ("f", "s"),
    "clase": ("f", "s"),
    "catedral": ("f", "s"),
    "capital": ("f", "s"),
    "señal": ("f", "s"),
    "calle": ("f", "s"),
    "base": ("f", "s"),
    "fuente": ("f", "s"),
    "gente": ("f", "s"),
    "muerte": ("f", "s"),
    "noche": ("f", "s"),
    "parte": ("f", "s"),
    "tarde": ("f", "s"),
    "torre": ("f", "s"),
    "nave": ("f", "s"),
    "llave": ("f", "s"),
    "nube": ("f", "s"),
    "sangre": ("f", "s"),
    "serie": ("f", "s"),
    "especie": ("f", "s"),
    "imagen": ("f", "s"),
    "madre": ("f", "s"),
    "flor": ("f", "s"),
    "labor": ("f", "s"),
    "crisis": ("f", "s"),
    "análisis": ("m", "s"),
    "país": ("m", "s"),
    "países": ("m", "p"),
    "interior": ("m", "s"),
    "mar": ("m", "s"),
    "gas": ("m", "s"),
    "petróleo": ("m", "s"),
    "carbón": ("m", "s"),
    "honor": ("m", "s"),
    "orden": ("f", "s"),
    "órdenes": ("f", "p"),
    "sector": ("m", "s"),
    "mercado": ("m", "s"),
    "equipo": ("m", "s"),
    "personal": ("m", "s"),
    "público": ("m", "s"),
    "estado": ("m", "s"),
    "frente": ("m", "s"),
    "año": ("m", "s"),
    "años": ("m", "p"),
    "aniversario": ("m", "s"),
    "siglo": ("m", "s"),
    "ejército": ("m", "s"),
    "lejano": ("m", "s"),
    "medio": ("m", "s"),
    "ártico": ("m", "s"),
    "cáucaso": ("m", "s"),
    "urales": ("m", "p"),
    "volga": ("m", "s"),
    "báltico": ("m", "s"),
    "caspio": ("m", "s"),
    "rusia": ("f", "s"),
    "china": ("f", "s"),
    "india": ("f", "s"),
    # siglas: el género es el de la palabra que encabeza el nombre completo
    "ue": ("f", "s"),
    "onu": ("f", "s"),
    "otan": ("f", "s"),
    "cei": ("f", "s"),
    "otsc": ("f", "s"),
    "ocs": ("f", "s"),
    "ueea": ("f", "s"),
    "opep": ("f", "s"),
    "omc": ("f", "s"),
    "oms": ("f", "s"),
    "fmi": ("m", "s"),
    "oiea": ("m", "s"),
    "coi": ("m", "s"),
    "brics": ("m", "p"),
    "g20": ("m", "s"),
    "apec": ("m", "s"),
    "asean": ("f", "s"),
    "tv": ("f", "s"),
    "rpdc": ("f", "s"),
}

# Siglas que solo se reconocen tal cual, en mayúscula: en minúscula son
# otra palabra ("us" el pronombre inglés, "un" el artículo español).
SIGLAS_EXACTAS: dict[str, str] = {
    "US": "Estados Unidos",
    "U.S.": "Estados Unidos",
    "USA": "Estados Unidos",
    "UK": "Reino Unido",
    "EU": "UE",
    "UN": "ONU",
    "USSR": "URSS",
    "CIS": "CEI",
    "RF": "Federación de Rusia",
    "PRC": "República Popular China",
    "DPRK": "RPDC",
    "NATO": "OTAN",
    "WTO": "OMC",
    "IMF": "FMI",
    "WHO": "OMS",
    "OPEC": "OPEP",
    "IAEA": "OIEA",
    "IOC": "COI",
    "UNESCO": "UNESCO",
    "EAEU": "UEEA",
    "CSTO": "OTSC",
    "SCO": "OCS",
}

# Partículas que forman parte de un nombre propio en varias palabras
# ("Vesti v Subbotu", "Mouvement pour la France", "Welt am Sonntag").
PARTICULAS = {
    "v", "de", "del", "della", "der", "den", "da", "di", "du", "la", "le",
    "les", "el", "al", "am", "bin", "ibn", "von", "van", "pour", "and",
    "of", "the", "for", "y", "e", "a", "in", "on", "zu", "ter",
}

# Nombres de pila frecuentes en el archivo: ayudan a reconocer que lo que
# sigue es un nombre propio y no una palabra sin traducir.
NOMBRES_DE_PILA = {
    "vladimir", "dmitry", "sergei", "alexander", "alexei", "andrei",
    "mikhail", "igor", "viktor", "yury", "nikolai", "boris", "maxim",
    "denis", "oleg", "valery", "yevgeny", "leonid", "vyacheslav",
    "kirill", "anton", "anatoly", "pavel", "roman", "ivan", "vladislav",
    "konstantin", "gennady", "ramzan", "rustam", "marat", "timur",
    "elvira", "valentina", "olga", "tatyana", "ella", "anna", "maria",
    "veronika", "svetlana", "angela", "emomali", "nursultan",
    "kassym-jomart", "shavkat", "ilham", "recep", "xi", "hu", "li",
    "emmanuel", "francois", "jacob", "mahmoud", "bashar", "benjamin",
    "shinzo", "abdel", "sauli", "serzh", "almazbek", "sadyr", "nikol",
    "aleksandar", "mark", "han", "zhang", "moon", "narendra", "antonio",
    "joao", "michelle", "cristina", "giuseppe", "rumen", "gudni",
    "berel", "rawil", "abdullah", "jean-claude", "ban", "ukhnaagiin",
    "alyaksandr", "petro", "viktar", "ilhan", "hassan", "tayyip",
}

# Nombres de personas que en español se escriben distinto. Van con la clase
# "eng" a propósito, no con la de los sustantivos: un nombre propio no es el
# núcleo de una frase nominal y no se le puede dar vuelta el orden. Si
# "Vladímir Putin" entrara como sustantivo, `_componer_nominales` leería
# "Presidente de Rusia Vladímir Putin" como dos sustantivos apilados y
# devolvería "el Presidente de Vladímir Putin de Rusia". Con la clase "eng"
# el nombre se queda quieto, igual que antes, y lo único que cambia es la
# tilde. De paso deja de contar como palabra sin resolver, así que no
# castiga la confianza de los cientos de títulos que lo traen.
NOMBRES_PROPIOS: dict[str, str] = {
    "vladimir putin": "Vladímir Putin",
    "putin": "Putin",
}


# ---------------------------------------------------------------------------
# 2 bis. Nombres propios intocables
# ---------------------------------------------------------------------------
# Hay nombres de eventos que son marcas registradas: el Kremlin los escribe
# en inglés incluso en sus propias versiones en otros idiomas, y traducirlos
# palabra por palabra da un disparate. "Russia Calling!" no es "Rusia el
# llamado a" y "AI Journey" no es "la travesía AI": son el nombre del foro de
# inversiones de VTB y el de la conferencia de inteligencia artificial de
# Sberbank, y así figuran en los programas y en las acreditaciones.
#
# Por eso se detectan ANTES de traducir por tokens: cada nombre se reemplaza
# por una marca de una sola palabra, el traductor la trata como un nombre
# propio inglés (la mueve detrás del sustantivo, que es lo que hace el
# español: "Foro de Inversiones Russia Calling!") y al final se vuelve a
# poner el nombre tal cual vino. Así el signo de admiración de adentro
# tampoco rompe la puntuación del resultado.
#
# Cada entrada es (nombre, guardia). La guardia es una condición extra que
# tiene que cumplirse justo después del nombre; sirve para los nombres de una
# sola palabra, que de otro modo se comerían la palabra común. "Army" es el
# caso típico: el foro militar se llama "Army 2020" o "Army International
# Military Technical Forum", pero en kremlin.ru "Army" aparece mucho más
# seguido dentro de "Red Army" o "All-Army Conference", donde hay que
# traducirlo. Sin la guardia, protegerlo empeoraría once títulos para
# arreglar uno.
# Dos nombres quedaron AFUERA a propósito, y conviene que esté anotado:
# "Eastern Economic Forum" y "St Petersburg International Economic Forum". No
# son marcas que haya que dejar en inglés: tienen nombre hecho en español
# ("Foro Económico Oriental", "Foro Económico Internacional de San
# Petersburgo"), es así como los nombra la prensa en castellano y el
# traductor ya los armaba bien. Dejarlos en inglés además empeoraba títulos
# como "Answers to questions from St Petersburg International Economic Forum
# participants", donde el nombre no va en aposición sino con "de".
NOMBRES_INTOCABLES: tuple[tuple[str, str | None], ...] = (
    ("Our Baptism. The Patriarch", None),
    ("Arctic — Territory of Dialogue", None),
    ("The Arctic — A Territory of Dialogue", None),
    ("Strong Ideas for New Times", None),
    ("Strong Ideas for a New Time", None),
    ("Russia Calling!", None),
    ("Primakov Readings", None),
    ("AI Journey", None),
    ("Army", r"\s*[-–—]?\s*(?:\d{4}\b|International Military|Games\b)"),
)

# Los nombres se escriben con el guion y los espacios que tengan, pero
# kremlin.ru alterna el guion corto, el medio y el largo, y mete espacios
# duros: el patrón los acepta todos. La comparación distingue mayúsculas,
# porque lo que marca al nombre propio es justamente la mayúscula.
def _patron_intocable(nombre: str, guardia: str | None) -> re.Pattern[str]:
    partes = [re.escape(p) for p in nombre.split(" ")]
    cuerpo = r"\s+".join(partes)
    cuerpo = re.sub(r"(?:\\-|\\–|\\—)", r"[-–—]", cuerpo)
    return re.compile(
        r"(?<![\w'-])" + cuerpo + (guardia or "") + r"(?![\w'-])"
    )


_INTOCABLES_ORD: list[tuple[re.Pattern[str], int]] = []

# La marca que ocupa el lugar del nombre mientras se traduce. Tiene que ser
# una sola palabra, en mayúsculas y sin guiones, por tres razones: el
# tokenizador la toma entera, `_acomodar_nombres_ingleses` la trata como una
# sigla y la pone en aposición (sin "de" adelante), y ninguna tabla la va a
# reconocer por accidente. "QQZX" no empieza ninguna palabra del inglés.
_MARCA_PREFIJO = "QQZX"
_MARCA = re.compile(_MARCA_PREFIJO + r"[A-Z]+")


def _esconder_intocables(texto: str) -> tuple[str, dict[str, str]]:
    """Cambia cada nombre intocable por una marca; devuelve el diccionario."""
    guardados: dict[str, str] = {}
    for patron, _ in _INTOCABLES_ORD:
        while True:
            m = patron.search(texto)
            if m is None:
                break
            marca = _MARCA_PREFIJO + _letras_de_indice(len(guardados))
            guardados[marca] = m.group(0)
            texto = texto[:m.start()] + marca + texto[m.end():]
    return texto, guardados


def _letras_de_indice(i: int) -> str:
    """0 -> A, 1 -> B, 26 -> AA: la marca queda siempre en mayúsculas."""
    letras = ""
    i += 1
    while i:
        i, resto = divmod(i - 1, 26)
        letras = chr(ord("A") + resto) + letras
    return letras


def _destapar_intocables(texto: str, guardados: dict[str, str]) -> str:
    if not guardados:
        return texto
    return _MARCA.sub(lambda m: guardados.get(m.group(0), m.group(0)), texto)


# ---------------------------------------------------------------------------
# 3. Preparación de las tablas
# ---------------------------------------------------------------------------

_CLASE_FRASE = "frase"

def _armar_frases() -> dict[str, tuple[str, str]]:
    """Junta todas las tablas en un solo diccionario de frases.

    Las construcciones entran también acá, en minúscula, para que se
    reconozcan en el medio del título y no solo al principio: "Excerpts from
    Transcript of Beginning of Joint Meeting of..." tiene "Beginning of" en
    la mitad.
    """
    frases: dict[str, tuple[str, str]] = {}
    for en, es in CONSTRUCCIONES.items():
        frases.setdefault(
            _norm_clave(en), (_CLASE_FRASE, es[:1].lower() + es[1:])
        )
    for tabla, clase in (
        (FUNCIONALES, "fun"),
        (VERBOS, "fun"),
        (NEXOS, "fun"),
        (VOCABULARIO, "txt"),
        (PAISES, "txt"),
        (ADJETIVOS, "adj"),
        (ADJETIVOS_PRE, "adjpre"),
        (GENTILICIOS, "gent"),
        (GENITIVOS, "gen"),
        (NOMBRES_PROPIOS, "eng"),
    ):
        for en, es in tabla.items():
            frases.setdefault(_norm_clave(en), (clase, es))
    # el glosario del programa, para que los títulos digan lo mismo que
    # el cuerpo de los discursos
    for en, es in GLOSARIO.items():
        frases.setdefault(_norm_clave(en), ("txt", es))
    return frases


def _norm_clave(texto: str) -> str:
    texto = texto.replace("’", "'").replace("‘", "'")
    return re.sub(r"\s+", " ", texto).strip().lower()


_FRASES = None  # se arma al final del módulo
_CONSTRUCCIONES_ORD: list[tuple[str, str, int]] = []


# ---------------------------------------------------------------------------
# 4. Normalización y pre-pasos
# ---------------------------------------------------------------------------

def normalizar(titulo: str) -> str:
    """Espacios duros, comillas tipográficas y espacios de más."""
    texto = titulo or ""
    for raro in ("\xa0", " ", " ", " ", "​", "\t"):
        texto = texto.replace(raro, " ")
    texto = texto.replace("’", "'").replace("‘", "'")
    texto = texto.replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", texto).strip()


_CARGOS_POSPUESTOS = (
    "CEO|Chairman|Chairperson|Chairwoman|Governor|Speaker|Managing Director|"
    "Executive Director|Director General|"
    "General Director|Secretary General|Head|Rector|Secretary|Director|"
    "Commissioner|Ombudsman|Leader|Chief|President|Minister"
)
_MODIFICADORES = {
    "managing", "executive", "general",
    "prime", "vice", "deputy", "first", "acting", "foreign", "defence",
    "defense", "interior", "energy", "finance", "general", "executive",
    "state", "the", "of", "and", "with", "to", "for", "in", "at",
}

# Pre-pasos sobre el inglés, para arreglar el orden de las palabras antes
# de traducir. El inglés pone el modificador adelante ("Samara Region
# Governor"), el español lo pone detrás ("Gobernador de la Región de
# Samara"), así que primero se reescribe al inglés "of".
_PREPASOS: list[tuple[re.Pattern[str], str]] = [
    # "Samara Region Governor Ivanov" -> "Governor of Samara Region Ivanov"
    (
        re.compile(
            r"\b([A-Z][\w'-]*(?:[ -][A-Z][\w'-]*)?) Region "
            r"(Governor|Acting Governor|Head|Acting Head)\b"
        ),
        r"\2 of \1 Region",
    ),
    (
        re.compile(
            r"\b([A-Z][\w'-]*(?:[ -][A-Z][\w'-]*)?) Territory "
            r"(Governor|Acting Governor|Head|Acting Head)\b"
        ),
        r"\2 of \1 Territory",
    ),
    # "Accounts Chamber Chairman Ivanov" -> "Chairman of Accounts Chamber ..."
    (
        re.compile(
            r"\b((?:[A-Z][\w'&.]*[ ]){0,3}?[A-Z][\w'&.]*) (" +
            _CARGOS_POSPUESTOS + r")\b(?![-\u2013])(?! of\b)"
        ),
        lambda m: (
            m.group(0)
            if (
                _norm_clave(m.group(1)).split()[-1] in _MODIFICADORES
                or _norm_clave(m.group(1)).split()[-1] in GENTILICIOS
                or _norm_clave(m.group(0)) in _FRASES
            )
            else f"{m.group(2)} of {m.group(1)}"
        ),
    ),
    # "Kaliningrad Region" -> "Region of Kaliningrad"
    (
        re.compile(r"\b([A-Z][\w'-]*(?:[ -][A-Z][\w'-]*)?) Region\b"),
        r"Region of \1",
    ),
    (
        re.compile(r"\b([A-Z][\w'-]*(?:[ -][A-Z][\w'-]*)?) Territory\b"),
        r"Territory of \1",
    ),
    (
        re.compile(r"\b([A-Z][\w'-]+) Republic\b"),
        r"Republic of \1",
    ),
    (
        re.compile(
            r"\b((?:[A-Z][\w'&.-]+ ){0,3}[A-Z][\w'&.-]+) "
            r"(Board|Collegium)\b(?! of\b)"
        ),
        r"\2 of \1",
    ),
    # "Russia-Kazakhstan Interregional Cooperation Forum": el par de países
    # se mueve al final
    (
        re.compile(
            r"\b(Russia-[A-Z][\w]+|[A-Z][\w]+-Russia) "
            r"((?:[A-Z][\w'-]+ ){0,3}"
            r"(?:Forum|Summit|Conference|Commission|Council|Meeting|Talks))\b"
        ),
        r"\2 \1",
    ),
]


_MESES_EN = (
    "January|February|March|April|May|June|July|August|September|October|"
    "November|December"
)
_PREPASOS.append(
    (re.compile(r"\b(" + _MESES_EN + r") (\d{1,2})\b"), r"\2 de \1")
)
_PREPASOS.append((re.compile(r"\bSt\.\s+"), "St "))


# ---------------------------------------------------------------------------
# El posesivo sajón: "X's Y" -> "Y of X"
# ---------------------------------------------------------------------------
# Es la fórmula más común de kremlin.ru después de "Meeting with": "Vladimir
# Putin's interview with...", "Russia's Security Council", "Mariinsky
# Theatre's Board of Trustees".
#
# POR QUÉ UN PRE-PASO Y NO UNA REGLA SOBRE LAS PIEZAS. El traductor ya sabía
# dar vuelta un posesivo de UNA palabra ("Gazprom's" -> "de Gazprom"), porque
# el apóstrofo viene pegado a esa palabra y el tokenizador la entrega entera.
# Pero cuando el poseedor son dos o más palabras ("Vladimir Putin's"), el
# apóstrofo solo marca la última: "Vladimir" quedaba suelto por un lado y
# "Putin's" se iba a buscar su sustantivo por el otro, y el resultado era
# "Vladimir entrevista con de Putin cine Director Emir Kusturica". El orden
# de las palabras hay que arreglarlo sobre el inglés, antes de traducir, que
# es lo mismo que ya hace el módulo con "Samara Region Governor".
#
# El apóstrofo recto (') y el tipográfico (’) llegan acá iguales: `normalizar`
# ya pasó el segundo al primero.
_PARADAS_POSESIVO = {
    "of", "with", "to", "in", "on", "at", "for", "and", "or", "from", "by",
    "after", "before", "following", "ahead", "during", "over", "about", "as",
    "into", "against", "between", "amid", "via", "under", "through", "per",
    "that", "which", "who", "a", "an", "the",
}

# El poseedor: hasta cuatro palabras, todas con mayúscula inicial, seguidas
# del apóstrofo + s. Pide dos palabras o más a propósito: con una sola, el
# camino viejo (`_genitivo`) ya funciona y además conserva el artículo
# español ("the Ministry's personnel" -> "el personal del Ministerio"),
# que este pre-paso perdería.
_POSESIVO = re.compile(
    r"(?<![\w'])((?:[A-Z][\w.&'-]*\s+){1,3}[A-Z][\w.&'-]*)'s(?=\s)"
)


def _dar_vuelta_posesivos(texto: str) -> str:
    """"Vladimir Putin's interview with X" -> "interview of Vladimir Putin with X"."""
    for _ in range(4):  # un título rara vez trae más de dos posesivos
        m = _POSESIVO.search(texto)
        if m is None:
            break
        prefijo, poseedor = _podar_poseedor(m.group(1))
        resto = texto[m.end():].lstrip()
        if not poseedor or not resto:
            break
        nucleo = _nucleo_posesivo(resto)
        if not nucleo:
            break
        # Si "X's Y" ya es una frase conocida, no se toca: hay nombres fijos
        # que llevan el posesivo adentro ("People's Congress", "New Year's
        # Address", "Security Agency Worker's Day").
        if _es_frase_con_posesivo(poseedor, nucleo):
            break
        if not _se_puede_dar_vuelta(nucleo):
            break
        largo = len(nucleo)
        texto = (
            texto[:m.start()]
            + prefijo + nucleo + " of " + poseedor
            + resto[largo:]
        )
    return texto


def _se_puede_dar_vuelta(nucleo: str) -> bool:
    """¿El "of" que se mete atrás del núcleo no va a desarmar nada?

    Hay sustantivos que con el "of" pegado forman una construcción entera
    ("presentation of" -> "entrega de", "session of" -> "sesión de"). Si el
    núcleo tiene más de una palabra y la última es una de esas, el buscador
    de construcciones se come las dos y la primera palabra queda colgada
    adelante: "Russian Geographical Society's award presentation" salía
    "Premio entrega de la Sociedad Geográfica Rusa". En ese caso no se da
    vuelta nada. Un núcleo de una sola palabra no tiene ese problema, porque
    no hay nada que quede colgado.

    Tampoco se da vuelta si el núcleo empieza con un paréntesis: ahí el
    paréntesis es una aclaración del poseedor, no el sustantivo poseído
    ("the Russian Popular Front's (ONF) interregional forum").
    """
    palabras = nucleo.split()
    if not palabras or palabras[0].startswith("("):
        return False
    if len(palabras) == 1:
        return True
    dato = _FRASES.get(_norm_clave(palabras[-1] + " of"))
    return dato is None or dato[0] != _CLASE_FRASE


def _podar_poseedor(poseedor: str) -> tuple[str, str]:
    """Separa el poseedor de lo que el patrón se comió de más.

    Los títulos de kremlin.ru van en Title Case, así que los verbos también
    llevan mayúscula y el patrón se los lleva puestos: en "Meeting on
    Developing Russia's Shipbuilding Industry" el poseedor parecía ser
    "Developing Russia", y el título salía "sobre industria de la
    construcción naval de Rusia del desarrollo de".

    Se podan de adelante los gerundios conocidos (que en la tabla son frases
    que terminan en preposición: "developing" -> "el desarrollo de") y las
    palabras funcionales. Lo podado se devuelve aparte para volver a ponerlo
    en su lugar, no para perderlo. Si lo que queda tiene menos de dos
    palabras, no se da vuelta nada: con un poseedor de una sola palabra el
    camino viejo (`_genitivo`) ya funciona bien y además conserva el artículo
    español.
    """
    palabras = poseedor.split()
    podadas: list[str] = []
    while palabras:
        bajo = _norm_clave(palabras[0])
        dato = _FRASES.get(bajo)
        conocida = dato is not None
        if (
            bajo in _PARADAS_POSESIVO
            or (bajo.endswith("ing") and conocida)
            or (conocida and dato[0] == "fun")
        ):
            podadas.append(palabras.pop(0))
            continue
        break
    if len(palabras) < 2:
        return "", ""
    prefijo = (" ".join(podadas) + " ") if podadas else ""
    return prefijo, " ".join(palabras)


def _nucleo_posesivo(resto: str) -> str:
    """El sustantivo poseído: lo que va desde el apóstrofo hasta la próxima
    preposición, conjunción, coma o nombre de persona.

    "interview with film director" -> "interview"; "COVID-19 medical centres"
    -> "COVID-19 medical centres"; "Board Viktor Khristenko" -> "Board", que
    es la parte poseída, porque Viktor Khristenko es la persona y en el
    título va al final y no adentro del nombre del organismo.

    Después de cortar, el núcleo se estira si al estirarlo forma una frase
    que el vocabulario ya conoce: "Board" corta en "of", pero "Board of
    Trustees" está en la tabla ("Consejo de Administración") y partirlo daría
    "la junta de la Sociedad Geográfica Rusa de fideicomisarios".
    """
    piezas = [p for p in resto.split(" ") if p]
    palabras: list[str] = []
    for indice, palabra in enumerate(piezas):
        limpia = _norm_clave(palabra.strip(",;:.()"))
        if palabras and limpia in _PARADAS_POSESIVO:
            break
        if palabras and _abre_nombre_de_persona(piezas, indice):
            break
        # un gerundio desconocido tampoco es parte del sustantivo poseído:
        # "News Conference Summarising a Meeting" -> "News Conference"
        if palabras and limpia.endswith("ing") and limpia not in _FRASES:
            break
        palabras.append(palabra)
        if palabra[-1] in ",;:" or len(palabras) == 3:
            break
    if not palabras:
        return ""
    # Si el núcleo no tiene ningún sustantivo que el traductor conozca, dar
    # vuelta el orden solo desordena inglés: "Bureya Hydropower Plant's First
    # Generating Unit" queda mejor entero, que es lo que ya hacía antes. Un
    # adjetivo suelto no alcanza: "First" solo no es el sustantivo poseído.
    if not any(
        (_FRASES.get(_norm_clave(p.strip(",;:.()"))) or ("", ""))[0]
        in ("txt", _CLASE_FRASE)
        for p in palabras
    ):
        return ""
    # una coma o un punto y coma cierran el núcleo pero no forman parte de él
    if palabras[-1][-1:] in ",;:":
        palabras[-1] = palabras[-1][:-1]
    if not palabras[-1]:
        return ""
    corto = len(palabras)
    largo = corto
    for fin in range(corto + 1, min(len(piezas), corto + 4) + 1):
        clave = _norm_clave(" ".join(piezas[:fin]))
        dato = _FRASES.get(clave)
        # Solo se estira hasta un sustantivo ("board of trustees"), nunca
        # hasta una construcción ni hasta algo que termine en preposición:
        # "interview with" también está en las tablas, pero estirar hasta ahí
        # dejaría el "con" colgado y el título patas para arriba.
        if dato is not None and dato[0] == "txt":
            if clave.split()[-1] not in _PARADAS_POSESIVO:
                largo = fin
    return " ".join(piezas[:largo]) if largo > corto else " ".join(palabras)


def _abre_nombre_de_persona(piezas: list[str], indice: int) -> bool:
    """¿Acá empieza el nombre de una persona y no sigue el del organismo?

    Dos pistas: la palabra es un nombre de pila conocido, o son dos palabras
    seguidas con mayúscula que no están en ninguna tabla (que es como se ve
    un "Nombre Apellido" desconocido).
    """
    palabra = piezas[indice]
    if not palabra[:1].isupper():
        return False
    bajo = _norm_clave(palabra)
    if bajo in NOMBRES_DE_PILA:
        return True
    if bajo in _FRASES or palabra.isupper():
        return False
    siguiente = piezas[indice + 1] if indice + 1 < len(piezas) else ""
    return bool(
        siguiente[:1].isupper() and _norm_clave(siguiente) not in _FRASES
    )


def _es_frase_con_posesivo(poseedor: str, nucleo: str) -> bool:
    """¿"X's Y" ya está en el vocabulario como una frase entera?

    Se prueban todos los finales del poseedor contra todos los principios del
    núcleo, porque la frase de la tabla puede empezar más atrás que la última
    palabra: "Security Agency Worker's Day" está entera en el vocabulario.
    """
    izquierda = poseedor.split()
    derecha = nucleo.split()
    for desde in range(len(izquierda)):
        cola = " ".join(izquierda[desde:])
        for hasta in range(len(derecha), 0, -1):
            frente = " ".join(derecha[:hasta])
            # con el apóstrofo ("worker's day") y sin él ("people congress"),
            # que es como pueden estar escritas las frases de la tabla
            if _norm_clave(f"{cola}'s {frente}") in _FRASES:
                return True
            if _norm_clave(f"{cola} {frente}") in _FRASES:
                return True
    return False


def _prepasar(texto: str) -> str:
    texto = _dar_vuelta_posesivos(texto)
    for patron, reemplazo in _PREPASOS:
        if callable(reemplazo):
            texto = patron.sub(reemplazo, texto)
        else:
            texto = patron.sub(_guardar(reemplazo), texto)
    return re.sub(r"\s+", " ", texto).strip()


def _guardar(reemplazo: str):
    """Evita que un pre-paso desarme una frase que ya está en el vocabulario.

    "Chechen Republic" no se reescribe como "Republic of Chechen" porque el
    vocabulario ya sabe decirlo ("República de Chechenia").
    """
    def aplicar(m: re.Match[str]) -> str:
        if _norm_clave(m.group(0)) in _FRASES:
            return m.group(0)
        return m.expand(reemplazo)
    return aplicar


# ---------------------------------------------------------------------------
# 5. Concordancia: género, número e inflexión
# ---------------------------------------------------------------------------

_FEM_SUFIJOS = (
    "ción", "sión", "dad", "tad", "tud", "umbre", "ncia", "sis", "itis",
)


def genero_numero(palabra: str) -> tuple[str, str]:
    """Género y número de una palabra española (con heurístico)."""
    base = palabra.lower().strip(".,;:!?()\"'")
    if base in _GENERO:
        return _GENERO[base]
    numero = "s"
    singular = base
    if base.endswith("ones"):
        return "f", "p"  # regiones, condecoraciones, elecciones
    if len(base) > 3 and base.endswith("es") and not base.endswith("és"):
        numero, singular = "p", base[:-2]
    elif len(base) > 3 and base.endswith("s") and not base.endswith("ís"):
        numero, singular = "p", base[:-1]
    if singular in _GENERO:
        return _GENERO[singular][0], numero
    genero = "m"
    if singular.endswith("a") or singular.endswith(_FEM_SUFIJOS):
        genero = "f"
    if singular.endswith(("ión", "ion")):
        genero = "f"
    return genero, numero


# Adjetivos que pierden la "o" final delante de un masculino singular.
_APOCOPADOS = {"primero", "tercero", "bueno", "alguno", "ninguno"}

# Adjetivos en -or que no cambian de género (comparativos y afines).
_OR_INVARIABLES = {
    "superior", "inferior", "mayor", "menor", "mejor", "peor", "exterior",
    "interior", "anterior", "posterior", "ulterior",
}


def _inflexionar(forma: str, genero: str, numero: str) -> str:
    """Concuerda un adjetivo español con el sustantivo."""
    if " " in forma or forma.startswith("de "):
        return forma  # invariable: "de trabajo", "de alta precisión"
    if any(c.isupper() for c in forma) or forma.endswith("º"):
        return forma  # nombres propios y ordinales: "Rusia-Bielorrusia", "80º"
    base = forma
    if base in _APOCOPADOS and (genero, numero) == ("m", "s"):
        return base[:-1]  # "primero" -> "primer", "tercero" -> "tercer"
    if base.endswith("o"):
        base = base[:-1] + ("a" if genero == "f" else "o")
    elif base.endswith(("án", "ón", "ín", "és")):
        if genero == "f":
            base = _sin_tilde_final(base) + "a"
    elif base.endswith("or") and genero == "f" and base not in _OR_INVARIABLES:
        base = base + "a"
    if numero == "p":
        if base.endswith(("a", "e", "o")):
            base += "s"
        elif base.endswith(("án", "ón", "ín", "és")):
            base = _sin_tilde_final(base) + "es"
        elif base.endswith("z"):
            base = base[:-1] + "ces"
        else:
            base += "es"
    return base


def _sin_tilde_final(palabra: str) -> str:
    tabla = {"á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u"}
    return "".join(tabla.get(c, c) for c in palabra)


def _articulo(genero: str, numero: str, definido: bool = True) -> str:
    if definido:
        return {("m", "s"): "el", ("f", "s"): "la",
                ("m", "p"): "los", ("f", "p"): "las"}[(genero, numero)]
    return {("m", "s"): "un", ("f", "s"): "una",
            ("m", "p"): "unos", ("f", "p"): "unas"}[(genero, numero)]


# ---------------------------------------------------------------------------
# 6. Tokenizado y traducción
# ---------------------------------------------------------------------------

_LETRA = r"[^\W\d_]"
_TOKEN = re.compile(
    # palabras (con apóstrofo, guion, cifras y abreviaturas tipo "U.S.")
    _LETRA + r"(?:" + _LETRA + r"|[\d'’\-–]|\.(?=" + _LETRA + r"))*"
    r"|\d+(?:[.,:\-–/]\d+)*(?:st|nd|rd|th)?"   # números y ordinales
    r"|[^\s\w]|_"                                   # signos
)

_PREPOS_ES = {
    "de", "con", "a", "en", "para", "por", "sobre", "entre", "y", "e",
    "del", "al", "ante", "tras", "desde", "durante", "junto",
}
_ARTICULOS_ES = {"el", "la", "los", "las", "un", "una", "del", "al", "su"}


class _Pieza:
    """Un trozo del título ya resuelto.

    clase: txt (sustantivo traducido), adj/adjpre/adjcomp (adjetivos antes de
    acomodarlos), adji (adjetivo ya acomodado), frase (una construcción),
    fun (palabra funcional), art/arti (artículo a resolver), gen (genitivo
    sajón), num (número), eng (lo que quedó en inglés), pun (signos).

    fuente guarda el inglés original, para poder volver atrás cuando una
    frase quedaría traducida a medias. credito es cuántas palabras del
    original cuenta como resueltas (puede ser parcial).
    """

    __slots__ = ("clase", "texto", "tokens", "fuente", "credito", "orden")

    def __init__(
        self,
        clase: str,
        texto: str,
        tokens: int = 1,
        fuente: str = "",
        credito: float = 0.0,
        orden: int = -1,
    ) -> None:
        self.clase = clase
        self.texto = texto
        self.tokens = tokens
        self.fuente = fuente
        self.credito = credito
        self.orden = orden

    def clonar(self, texto: str, clase: str | None = None) -> "_Pieza":
        return _Pieza(
            clase or self.clase, texto, self.tokens, self.fuente, self.credito,
            self.orden,
        )

    def __repr__(self) -> str:  # pragma: no cover - ayuda al depurar
        return f"<{self.clase}:{self.texto}>"


def _es_mayuscula(token: str) -> bool:
    return bool(token[:1].isupper())


def _es_numero(token: str) -> bool:
    return bool(re.match(r"^\d", token))


def _buscar_construccion(titulo: str) -> tuple[str, int, int] | None:
    """Devuelve (español, caracteres consumidos, palabras) de la construcción."""
    bajo = _norm_clave(titulo)
    for clave, español, palabras in _CONSTRUCCIONES_ORD:
        if bajo.startswith(clave):
            resto = bajo[len(clave):]
            if not resto or resto[0] in " ,.:;-" or clave.endswith("-"):
                return español, len(clave), palabras
    return None


def _traducir_tokens(tokens: list[str]) -> list[_Pieza]:
    """Traduce una lista de tokens; cada pieza anota cuánto resolvió."""
    piezas: list[_Pieza] = []
    i = 0
    n = len(tokens)
    def anotar(pieza: _Pieza, desde: int) -> _Pieza:
        pieza.orden = desde
        return pieza
    while i < n:
        token = tokens[i]
        if len(token) == 1 and not token.isalnum():
            piezas.append(anotar(_Pieza("pun", token, 0, token), i))
            i += 1
            continue
        if _MARCA.fullmatch(token):
            # La marca de un nombre intocable: se comporta como una sigla
            # (nombre propio inglés que va en aposición) y cuenta como
            # resuelta, porque dejarla en inglés es la traducción correcta.
            piezas.append(anotar(_Pieza("eng", token, 1, token, 1.0), i))
            i += 1
            continue
        encontrado = False
        for largo in range(min(7, n - i), 0, -1):
            fuente = " ".join(tokens[i:i + largo])
            frase = _norm_clave(fuente)
            if largo == 1 and token in SIGLAS_EXACTAS:
                # "US" el país, no el pronombre "us"
                dato = ("txt", SIGLAS_EXACTAS[token])
            else:
                dato = _FRASES.get(frase)
            if dato is None and frase.endswith("'s"):
                dato = _FRASES.get(frase[:-2])
            if dato is None:
                continue
            clase, español = dato
            if clase == "gent":
                clase = "adj"
            piezas.append(anotar(_Pieza(clase, español, largo, fuente, float(largo)), i))
            i += largo
            encontrado = True
            break
        if encontrado:
            continue
        # el artículo inglés se resuelve al final, con el sustantivo
        bajo = _norm_clave(token)
        if bajo == "the":
            piezas.append(anotar(_Pieza("art", "", 1, token, 1.0), i))
            i += 1
            continue
        if bajo in ("a", "an"):
            piezas.append(anotar(_Pieza("arti", "", 1, token, 1.0), i))
            i += 1
            continue
        if _es_numero(token):
            # los ordinales van delante del sustantivo ("80º aniversario");
            # los números sueltos quedan donde están ("Foro 2021")
            clase = "adjpre" if re.match(r"^\d+(st|nd|rd|th)$", token, re.I) else "num"
            piezas.append(anotar(_Pieza(clase, _numero_es(token), 1, token, 1.0), i))
            i += 1
            continue
        # gentilicio compuesto: "Russian-Chinese", "Russia-Kazakhstan"
        compuesto = _compuesto_nacional(token)
        if compuesto is not None:
            clase, español = compuesto
            piezas.append(anotar(_Pieza(clase, español, 1, token, 1.0), i))
            i += 1
            continue
        # genitivo sajón: "Gazprom's", "leaders'", "journalists'"
        genitivo = _genitivo(token)
        if genitivo is not None:
            piezas.append(anotar(_Pieza("gen", genitivo, 1, token, 1.0), i))
            i += 1
            continue
        # último recurso antes de dejarlo en inglés: la terminación
        moldeado = _por_terminacion(token)
        if moldeado is not None:
            piezas.append(anotar(_Pieza("txt", moldeado, 1, token, 0.5), i))
            i += 1
            continue
        # nombre propio: se deja en inglés tal cual
        pieza = anotar(_Pieza("eng", token, 1, token, 0.0), i)
        piezas.append(pieza)
        if _es_mayuscula(token) and _en_contexto_de_nombre(piezas, bajo):
            pieza.credito = 1.0
        i += 1
    return piezas


# Terminaciones que pasan del inglés al español sin diccionario. Es el
# último recurso: la palabra queda reconocible pero no garantizada, así que
# cuenta como media palabra resuelta y el título baja de confianza.
_TERMINACIONES: list[tuple[re.Pattern[str], str, int]] = [
    (re.compile(r"^(.{4,}?)(?:isation|ization)$", re.I), "ización", 8),
    (re.compile(r"^(.{4,}?)(?:isations|izations)$", re.I), "izaciones", 9),
    (re.compile(r"^(.{4,}?)tions$", re.I), "ciones", 9),
    (re.compile(r"^(.{4,}?)tion$", re.I), "ción", 8),
    (re.compile(r"^(.{5,}?)ities$", re.I), "idades", 9),
    (re.compile(r"^(.{5,}?)ity$", re.I), "idad", 8),
    (re.compile(r"^(.{4,}?)ives$", re.I), "ivos", 8),
    (re.compile(r"^(.{4,}?)ive$", re.I), "ivo", 7),
    (re.compile(r"^(.{4,}?)isms$", re.I), "ismos", 8),
    (re.compile(r"^(.{4,}?)ism$", re.I), "ismo", 7),
    (re.compile(r"^(.{4,}?)ists$", re.I), "istas", 8),
    (re.compile(r"^(.{4,}?)ist$", re.I), "ista", 7),
]


def _por_terminacion(token: str) -> str | None:
    """"liberalisation" -> "liberalización", "productivity" -> "productividad"."""
    if "-" in token or "." in token or _es_mayuscula(token):
        return None
    for patron, cola, minimo in _TERMINACIONES:
        if len(token) < minimo:
            continue
        m = patron.match(token)
        if m:
            palabra = m.group(1).lower() + cola
            # el español no empieza palabras con s + consonante
            if re.match(r"^s[bcdfgptm]", palabra):
                palabra = "e" + palabra
            return palabra
    return None


def _genitivo(token: str) -> str | None:
    """"leaders' meeting" -> "reunión de los líderes"; "Gazprom's" -> "de Gazprom"."""
    bajo = _norm_clave(token)
    if bajo.endswith("'s"):
        raiz = token[:-2]
    elif bajo.endswith("s'"):
        raiz = token[:-1]
    else:
        return None
    dato = _FRASES.get(_norm_clave(raiz))
    if dato is not None and dato[0] == "txt":
        español = dato[1]
        genero, numero = genero_numero(español.split()[0])
        if español[:1].isupper():
            return "de " + español
        return f"de {_articulo(genero, numero)} {español}"
    if _es_mayuscula(raiz):
        return "de " + raiz
    return None


def _en_contexto_de_nombre(piezas: list[_Pieza], bajo: str) -> bool:
    """¿Lo que quedó en inglés es un nombre propio y no una palabra perdida?

    Se considera nombre propio si empieza en mayúscula y viene detrás de
    algo que introduce nombres (preposición, artículo, cargo, país, otro
    nombre, coma o principio de título) o si es un nombre de pila conocido.
    """
    if bajo in NOMBRES_DE_PILA:
        return True
    anteriores = [p for p in piezas[:-1] if p.clase != "pun"]
    if not anteriores:
        return True
    previa = anteriores[-1]
    if previa.clase in ("eng", "gen", "art", "arti", "fun", "gent"):
        return True
    if previa.clase == _CLASE_FRASE:
        return True
    ultima = _norm_clave(previa.texto).split()[-1] if previa.texto else ""
    if ultima in _PREPOS_ES or ultima in _ARTICULOS_ES:
        return True
    if previa.clase == "txt":
        palabras = previa.texto.split()
        primera = _norm_clave(previa.texto).split()[0]
        if primera in _CARGOS or primera in _INSTITUCIONES:
            return True
        if palabras and palabras[0][:1].isupper():
            return True  # detrás de un nombre propio ("de Filipinas Duterte")
    return False


# Forma de enlace de los gentilicios cuando no van al final del compuesto:
# "Russian-French-German" -> "ruso-franco-alemanas".
FORMAS_DE_ENLACE: dict[str, str] = {
    "francés": "franco",
    "alemán": "germano",
    "inglés": "anglo",
    "británico": "anglo",
    "japonés": "nipo",
    "chino": "sino",
    "italiano": "ítalo",
    "español": "hispano",
    "portugués": "luso",
    "griego": "greco",
    "austríaco": "austro",
    "neerlandés": "neerlando",
    "danés": "dano",
    "sueco": "sueco",
    "finlandés": "finlando",
    "noruego": "noruego",
    "húngaro": "húngaro",
    "búlgaro": "búlgaro",
    "serbio": "serbio",
    "turco": "turco",
    "iraní": "irano",
    "israelí": "israelo",
    "árabe": "árabe",
    "indio": "indo",
    "coreano": "corea",
    "estadounidense": "estadounidense",
}


def _compuesto_nacional(token: str) -> tuple[str, str] | None:
    """"Russian-Chinese" -> adjetivo "ruso-chino"; "Russia-China" -> nombre."""
    if "-" not in token and "–" not in token:
        return None
    partes = re.split(r"[-–]", token)
    if len(partes) < 2:
        return None
    gentilicios: list[str] = []
    paises: list[str] = []
    for parte in partes:
        bajo = _norm_clave(parte)
        if bajo in GENTILICIOS:
            gentilicios.append(GENTILICIOS[bajo])
            paises.append("")
        elif bajo in PAISES:
            paises.append(PAISES[bajo])
            gentilicios.append("")
        elif bajo in ("eu", "ue"):
            paises.append("UE")
            gentilicios.append("")
        elif bajo in ("un", "onu"):
            paises.append("ONU")
            gentilicios.append("")
        else:
            return None
    if all(gentilicios):
        # adjetivo compuesto: los de adelante van en forma de enlace y solo
        # el último concuerda ("ruso-franco-alemanas")
        enlazados = [
            FORMAS_DE_ENLACE.get(g, g) for g in gentilicios[:-1]
        ] + [gentilicios[-1]]
        return "adjcomp", "-".join(enlazados)
    if all(paises):
        return "adj", "-".join(paises)
    return None


_ORDINALES = {
    "1": "primer", "2": "segundo", "3": "tercer", "4": "cuarto",
    "5": "quinto", "6": "sexto", "7": "séptimo", "8": "octavo",
    "9": "noveno", "10": "décimo",
}


def _numero_es(token: str) -> str:
    """Números y ordinales: "80th" -> "80º", "2024-2026" -> igual."""
    m = re.match(r"^(\d+)(st|nd|rd|th)$", token, re.I)
    if m:
        return m.group(1) + "º"
    return token


# ---------------------------------------------------------------------------
# 7. Reglas del español sobre las piezas
# ---------------------------------------------------------------------------

_NOMBRES = ("txt", "eng", _CLASE_FRASE)
# Las construcciones (clase "frase") quedan afuera a propósito: son el
# armazón del título y nunca se vuelven atrás al desmezclar.
_NOMINALES = ("txt", "adji", "num", "eng")


def _siguiente_nombre(piezas: list[_Pieza], desde: int) -> int:
    for j in range(desde, len(piezas)):
        if piezas[j].clase in _NOMBRES:
            return j
        if piezas[j].clase in ("fun", "art", "arti", "gen"):
            break
    return -1


_SALTAR_PARA_GENERO = {
    "el", "la", "los", "las", "un", "una", "gran", "nuevo", "nueva",
    "primer", "primera", "segundo", "segunda", "tercer", "tercera", "alto",
    "alta", "pequeño", "mejor", "último", "próximo",
}


def _genero_de_pieza(pieza: _Pieza) -> tuple[str, str]:
    if pieza.clase == "eng":
        base = pieza.texto
        return ("m", "p") if base.endswith("s") and base[:1].isupper() else ("m", "s")
    palabras = pieza.texto.split()
    if not palabras:
        return ("m", "s")
    i = 0
    while i < len(palabras) - 1 and palabras[i].lower() in _SALTAR_PARA_GENERO:
        i += 1
    return genero_numero(palabras[i])


def _acomodar_adjetivos(piezas: list[_Pieza]) -> list[_Pieza]:
    """Adjetivos detrás del sustantivo y con concordancia.

    Si el sustantivo quedó en inglés, el adjetivo no se mueve: no se sabe
    qué palabra inglesa es el núcleo, y mezclar el orden empeora el
    resultado. Esos casos los limpia después `_desmezclar`.
    """
    salida: list[_Pieza] = []
    i = 0
    while i < len(piezas):
        pieza = piezas[i]
        if pieza.clase in ("adj", "adjcomp", "adjpre"):
            racha = []
            j = i
            while j < len(piezas) and piezas[j].clase in ("adj", "adjcomp", "adjpre"):
                racha.append(piezas[j])
                j += 1
            k = _siguiente_nombre(piezas, j)
            if k == j and piezas[k].clase == _CLASE_FRASE and all(
                p.clase != "adjcomp" for p in racha
            ):
                # "Official Meeting with" -> "reunión oficial con"
                frase = piezas[k]
                genero, numero = _genero_de_pieza(frase)
                previos = [
                    _inflexionar(p.texto, genero, numero)
                    for p in racha if p.clase == "adjpre"
                ]
                posteriores = [
                    _inflexionar(p.texto, genero, numero)
                    for p in reversed(racha) if p.clase != "adjpre"
                ]
                texto = _insertar_adjetivos(frase.texto, posteriores)
                if previos:
                    texto = " ".join(previos) + " " + texto
                salida.append(frase.clonar(texto))
                i = k + 1
                continue
            if k != j or piezas[k].clase != "txt":
                # sin sustantivo traducido detrás: el adjetivo queda donde está
                for p in racha:
                    salida.append(p.clonar(p.texto, "adji"))
                i = j
                continue
            nombre = piezas[k]
            genero, numero = _genero_de_pieza(nombre)
            previos = [p for p in racha if p.clase == "adjpre"]
            posteriores = [p for p in racha if p.clase != "adjpre"]
            for p in previos:
                salida.append(
                    p.clonar(_inflexionar(p.texto, genero, numero), "adji")
                )
            salida.append(nombre)
            # en español los adjetivos apilados van al revés que en inglés:
            # "Iranian nuclear programme" -> "programa nuclear iraní"
            for p in reversed(posteriores):
                if p.clase == "adjcomp":
                    partes = p.texto.split("-")
                    partes[-1] = _inflexionar(partes[-1], genero, numero)
                    salida.append(p.clonar("-".join(partes), "adji"))
                else:
                    salida.append(
                        p.clonar(_inflexionar(p.texto, genero, numero), "adji")
                    )
            i = k + 1
            continue
        salida.append(pieza)
        i += 1
    return salida


_PREP_INTERNA = {
    "de", "con", "a", "en", "sobre", "tras", "por", "para", "ante", "entre",
    "del", "al", "y", "e",
}


def _insertar_adjetivos(frase: str, adjetivos: list[str]) -> str:
    """Mete el adjetivo dentro de la construcción, detrás del sustantivo."""
    palabras = frase.split()
    corte = 1
    while corte < len(palabras) and palabras[corte].lower() not in _PREP_INTERNA:
        corte += 1
    if corte >= len(palabras):
        return " ".join(palabras + adjetivos)
    return " ".join(palabras[:corte] + adjetivos + palabras[corte:])


def _rachas_nominales(piezas: list[_Pieza]):
    """Recorre los grupos de piezas nominales seguidas (sin preposiciones)."""
    i = 0
    while i < len(piezas):
        if piezas[i].clase in _NOMINALES:
            j = i
            while j < len(piezas) and piezas[j].clase in _NOMINALES:
                j += 1
            yield i, j
            i = j
        else:
            i += 1


def _desmezclar(piezas: list[_Pieza]) -> tuple[list[_Pieza], float]:
    """Mejor una frase entera en inglés que media traducida.

    Si dentro de una misma frase nominal una palabra inglesa quedó delante
    de un sustantivo traducido ("United Cultures forum" -> "United foro
    Cultures"), o el núcleo quedó en inglés con un adjetivo español
    adelante, se vuelve atrás y la frase entera queda en inglés.
    """
    rachas = list(_rachas_nominales(piezas))
    if not rachas:
        return piezas, 0.0
    reemplazos: dict[int, tuple[int, _Pieza | None]] = {}
    for i, j in rachas:
        racha = piezas[i:j]
        ingleses = [k for k, p in enumerate(racha) if p.clase == "eng"]
        traducidos = [k for k, p in enumerate(racha) if p.clase == "txt"]
        if not ingleses or not any(p.fuente for p in racha):
            continue
        adjetivos = [k for k, p in enumerate(racha) if p.clase == "adji"]
        desde = fin = -1
        if traducidos and ingleses[0] < traducidos[-1]:
            # el inglés quedó delante del sustantivo: vuelve atrás el tramo
            # que va del primer inglés al último sustantivo traducido
            desde, fin = ingleses[0], traducidos[-1] + 1
        elif not traducidos and adjetivos:
            # el núcleo está en inglés y el adjetivo español quedó suelto
            sueltos = [k for k in adjetivos if k + 1 in ingleses]
            if sueltos:
                desde, fin = sueltos[0], ingleses[-1] + 1
        if desde < 0:
            continue
        # si delante del tramo quedaron adjetivos españoles, entran también:
        # si no, quedarían pegados a una frase inglesa
        while desde > 0 and racha[desde - 1].clase == "adji":
            desde -= 1
        while fin < len(racha) and racha[fin].clase in ("adji", "num"):
            fin += 1
        tramo = racha[desde:fin]
        if not all(p.fuente for p in tramo):
            continue
        fuente = " ".join(
            p.fuente for p in sorted(tramo, key=lambda p: p.orden)
        )
        # Un nombre propio en inglés (mayúsculas) que se deja entero es la
        # salida correcta, igual que el nombre de una persona: cuenta como
        # resuelto. Un montón de palabras comunes en inglés, en cambio, es un
        # agujero del vocabulario y tiene que bajar la confianza.
        palabras = fuente.split()
        es_nombre = sum(1 for w in palabras if w[:1].isupper()) * 2 >= len(palabras)
        if es_nombre:
            credito = sum(p.credito for p in tramo)
        else:
            credito = sum(p.credito for p in tramo if p.clase == "eng")
        nueva = _Pieza(
            "eng", fuente, sum(p.tokens for p in tramo), fuente, credito
        )
        reemplazos[i + desde] = (i + fin, nueva)
    if not reemplazos:
        return piezas, 0.0
    perdido = 0.0
    salida: list[_Pieza] = []
    i = 0
    while i < len(piezas):
        if i in reemplazos:
            j, nueva = reemplazos[i]
            # si la frase vuelve entera al inglés, el artículo español que
            # la precedía ya no sirve
            if salida and salida[-1].clase in ("art", "arti"):
                perdido += salida[-1].credito
                salida.pop()
            perdido += sum(p.credito for p in piezas[i:j]) - nueva.credito
            salida.append(nueva)
            i = j
            continue
        salida.append(piezas[i])
        i += 1
    return salida, perdido


def _acomodar_nombres_ingleses(piezas: list[_Pieza]) -> list[_Pieza]:
    """El nombre propio inglés va detrás del sustantivo, y entero.

    "VTB Bank" -> "banco VTB"; "Confederations Cup opening" -> "apertura de
    Confederations Cup". El nombre no se traduce ni se parte: se mueve
    completo, que es lo contrario de traducir una palabra sí y otra no.
    """
    salida: list[_Pieza] = []
    i = 0
    rachas = {a: b for a, b in _rachas_nominales(piezas)}
    while i < len(piezas):
        fin = rachas.get(i)
        if fin is None:
            salida.append(piezas[i])
            i += 1
            continue
        racha = piezas[i:fin]
        # ¿nombre propio inglés al principio y un solo sustantivo traducido
        # al final?
        corte = 0
        while corte < len(racha) and (
            (racha[corte].clase == "eng" and racha[corte].texto[:1].isupper())
            or (
                corte > 0
                and (
                    racha[corte].clase == "num"
                    or (
                        racha[corte].clase == "eng"
                        and _norm_clave(racha[corte].texto) in PARTICULAS
                    )
                )
            )
        ):
            corte += 1
        while corte and (
            racha[corte - 1].clase not in ("eng", "num")
            or (
                racha[corte - 1].clase == "eng"
                and _norm_clave(racha[corte - 1].texto) in PARTICULAS
            )
        ):
            corte -= 1  # el nombre no termina en partícula
        resto = racha[corte:]
        # detrás del sustantivo puede venir el nombre de una persona, que se
        # queda al final ("Chairman of Gazprom Board of Directors Zubkov")
        corte2 = 0
        while corte2 < len(resto) and resto[corte2].clase in ("txt", "adji", "num"):
            corte2 += 1
        nominal, cola = resto[:corte2], resto[corte2:]
        if (
            corte
            and nominal
            and nominal[0].clase == "txt"
            and all(p.clase == "eng" for p in cola)
        ):
            nombre = sorted(racha[:corte], key=lambda p: p.orden)
            salida.extend(nominal)
            texto_nombre = " ".join(p.texto for p in nombre)
            palabras_nucleo = len(nominal[0].texto.split())
            aposicion = (
                texto_nombre.isupper()           # una sigla: "banco VTB"
                or palabras_nucleo == 1          # núcleo de una palabra
            )
            if not aposicion:
                salida.append(_Pieza("fun", "de", 0))
            salida.extend(nombre)
            salida.extend(cola)
            i = fin
            continue
        salida.extend(racha)
        i = fin
    return salida


def _lleva_articulo(pieza: _Pieza) -> bool:
    """¿El sustantivo pide artículo detrás de "de"?

    "desarrollo de la industria" sí; "concurso de Rusia" no, porque los
    nombres propios van sin artículo.
    """
    palabras = pieza.texto.split()
    if not palabras:
        return False
    primera = palabras[0]
    if primera.lower() in ("de", "del", "el", "la", "los", "las"):
        return False
    if primera[:1].isupper():
        return primera.lower() in _CARGOS or primera.lower() in _INSTITUCIONES
    return True


def _componer_nominales(piezas: list[_Pieza]) -> list[_Pieza]:
    """Sustantivo + sustantivo: el inglés los deja al revés.

    "insurance market" -> "mercado de seguros"; "BRICS Business Council
    members" -> "miembros del Consejo Empresarial de los BRICS". Solo se
    aplica cuando todos los sustantivos del grupo están traducidos: si uno
    quedó en inglés, el orden se deja como vino.
    """
    salida: list[_Pieza] = []
    i = 0
    while i < len(piezas):
        if piezas[i].clase != "txt":
            salida.append(piezas[i])
            i += 1
            continue
        j = i
        while j < len(piezas) and piezas[j].clase in ("txt", "adji", "num"):
            j += 1
        grupos: list[list[_Pieza]] = []
        for p in piezas[i:j]:
            if p.clase == "txt" or not grupos:
                grupos.append([p])
            else:
                grupos[-1].append(p)
        hay_cargo = any(
            _norm_clave(g[0].texto).split()[0] in _CARGOS for g in grupos if g[0].texto
        )
        # si justo antes hay una palabra en inglés, no se sabe qué modifica a
        # qué: mejor dejar el orden como vino
        previa_inglesa = bool(salida) and salida[-1].clase == "eng"
        if (
            2 <= len(grupos) <= 4
            and not hay_cargo
            and not previa_inglesa
            and all(g[0].clase == "txt" for g in grupos)
        ):
            # el último sustantivo es el núcleo y los anteriores lo modifican
            nucleo = grupos[-1]
            cola: list[_Pieza] = []
            while len(nucleo) > 1 and nucleo[-1].clase == "num":
                cola.insert(0, nucleo.pop())  # "Congreso de salud 2024"
            salida.extend(nucleo)
            for grupo in reversed(grupos[:-1]):
                salida.append(_Pieza("fun", "de", 0))
                genero, numero = _genero_de_pieza(grupo[0])
                if _lleva_articulo(grupo[0]):
                    salida.append(_Pieza("txt", _articulo(genero, numero), 0))
                salida.extend(grupo)
            salida.extend(cola)
        else:
            salida.extend(piezas[i:j])
        i = j
    return salida


def _acomodar_genitivos(piezas: list[_Pieza]) -> list[_Pieza]:
    """"Russia's economy" -> "economía de Rusia"."""
    salida: list[_Pieza] = []
    i = 0
    while i < len(piezas):
        pieza = piezas[i]
        if pieza.clase == "gen":
            k = _siguiente_nombre(piezas, i + 1)
            if k == -1:
                salida.append(pieza.clonar(pieza.texto, "txt"))
                i += 1
                continue
            # el genitivo pasa detrás del sustantivo y de sus adjetivos
            fin = k + 1
            if piezas[k].clase == "eng":
                while fin < len(piezas) and piezas[fin].clase == "eng":
                    fin += 1
            while fin < len(piezas) and piezas[fin].clase == "adji":
                fin += 1
            salida.extend(piezas[i + 1:fin])
            salida.append(pieza.clonar(pieza.texto, "txt"))
            i = fin
            continue
        salida.append(pieza)
        i += 1
    return salida


def _resolver_articulos(piezas: list[_Pieza]) -> list[_Pieza]:
    salida: list[_Pieza] = []
    for i, pieza in enumerate(piezas):
        if pieza.clase in ("art", "arti"):
            k = _siguiente_nombre(piezas, i + 1)
            if k == -1:
                for j in range(i + 1, len(piezas)):
                    if piezas[j].clase in _NOMBRES:
                        k = j
                        break
            if k == -1:
                continue  # artículo sin sustantivo: se cae
            if piezas[k].clase == "eng":
                continue  # "the Kremlin Cup": sin artículo antes del inglés
            genero, numero = _genero_de_pieza(piezas[k])
            salida.append(
                pieza.clonar(_articulo(genero, numero, pieza.clase == "art"), "txt")
            )
            continue
        salida.append(pieza)
    return salida


def _agregar_articulos_de_cargo(piezas: list[_Pieza]) -> list[_Pieza]:
    """Artículo antes de cargos e instituciones: "con el Presidente de"."""
    salida: list[_Pieza] = []
    for pieza in piezas:
        if pieza.clase in ("txt", _CLASE_FRASE) and pieza.texto:
            primera = _norm_clave(pieza.texto).split()[0]
            if primera in _CARGOS or primera in _INSTITUCIONES:
                anterior = None
                for p in reversed(salida):
                    if p.clase != "pun":
                        anterior = p
                        break
                ultima = ""
                if anterior is not None and anterior.texto:
                    ultima = _norm_clave(anterior.texto).split()[-1]
                if anterior is not None and ultima in _PREPOS_ES:
                    genero, numero = _genero_de_pieza(pieza)
                    salida.append(_Pieza("txt", _articulo(genero, numero), 0))
        salida.append(pieza)
    return salida


# ---------------------------------------------------------------------------
# 8. Armado final del texto
# ---------------------------------------------------------------------------

_LIMPIEZAS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bde el\b"), "del"),
    (re.compile(r"\bde los el\b"), "de los"),
    (re.compile(r"(?<!\w)a el\b"), "al"),
    (re.compile(r"\bde del\b"), "del"),
    (re.compile(r"\bde de\b"), "de"),
    (re.compile(r"\ba al\b"), "al"),
    (re.compile(r"\ba a\b"), "a"),
    (re.compile(r"\ben en\b"), "en"),
    (re.compile(r"\bcon con\b"), "con"),
    (re.compile(r"\bdel el\b"), "del"),
    (re.compile(r"\bdel la\b"), "de la"),
    (re.compile(r"\bdel los\b"), "de los"),
    (re.compile(r"\bdel las\b"), "de las"),
    (re.compile(r"\bal el\b"), "al"),
    (re.compile(r"\bal la\b"), "a la"),
    (re.compile(r"\bal los\b"), "a los"),
    (re.compile(r"\bal las\b"), "a las"),
    (re.compile(r"\bel el\b"), "el"),
    (re.compile(r"\bla la\b"), "la"),
    (re.compile(r"\blos los\b"), "los"),
    (re.compile(r"\by y\b"), "y"),
    (re.compile(r"\bde el\b"), "del"),
    (re.compile(r"\by (i|hi)(?![aeou])", re.I), r"e \1"),
    (re.compile(r"\s+([,.;:!?)\]])"), r"\1"),
    (re.compile(r"([(\[])\s+"), r"\1"),
    (re.compile(r"\s{2,}"), " "),
]


def _juntar(piezas: list[_Pieza]) -> str:
    partes: list[str] = []
    pegar = False  # la próxima palabra se pega a la anterior (comilla abierta)
    comilla_abierta = False
    for pieza in piezas:
        if not pieza.texto:
            continue
        texto = pieza.texto
        if pieza.clase == "pun":
            if texto in ",.;:!?)]" and partes:
                partes[-1] = partes[-1] + texto
            elif texto in "([#@":
                partes.append(texto)
                pegar = True
            elif texto in "\"«»'":
                if comilla_abierta and partes:
                    partes[-1] = partes[-1] + texto
                    comilla_abierta = False
                else:
                    partes.append(texto)
                    comilla_abierta = True
                    pegar = True
            else:
                partes.append(texto)
            continue
        if pegar and partes:
            partes[-1] = partes[-1] + texto
            pegar = False
            continue
        partes.append(texto)
    texto = " ".join(partes)
    for patron, reemplazo in _LIMPIEZAS:
        texto = patron.sub(reemplazo, texto)
    texto = texto.strip(" ,;:")
    if texto:
        texto = texto[0].upper() + texto[1:]
    # mayúscula después de punto, para los títulos que son una oración
    texto = re.sub(
        r"([.!?]\s+)(\w)", lambda m: m.group(1) + m.group(2).upper(), texto
    )
    return texto


# ---------------------------------------------------------------------------
# 9. Función pública
# ---------------------------------------------------------------------------

# Palabras que, si vienen justo antes, explican que lo de atrás sea un
# nombre de persona ("Presidente de Kazajistán Tokayev"): detrás de un cargo,
# de un país o de un nombre de pila, un apellido desconocido es lo esperable
# y no tiene que castigar la confianza.
# Solo los cargos presentan a una persona ("Presidente de Kazajistán
# Tokayev"). Las instituciones quedan afuera a propósito: detrás de "foro",
# "ceremonia" o "aniversario" lo que viene no es un apellido sino el nombre
# del evento, que es justamente lo que hay que marcar como sospechoso.
_ANTES_DE_APELLIDO = set(_CARGOS)


def _castigo_de_sospecha(
    texto: str, piezas: list[_Pieza], guardados: dict[str, str]
) -> float:
    """Factor que baja la confianza cuando el título "huele" mal.

    POR QUÉ EXISTE ESTO. La confianza mide una sola cosa: qué proporción de
    las palabras del original encontró el traductor en sus tablas. Es una
    medida de cobertura, no de sentido. Por eso "Russia Calling! Investment
    Forum" salía con confianza 1,00 aunque el resultado ("Rusia el llamado a!
    El Foro de Inversiones") era un disparate: las cuatro palabras estaban en
    las tablas, cada una por separado, y la métrica no tiene forma de saber
    que juntas son el nombre de un foro. Con 1,00 el programa nunca caía al
    traductor automático, que era justo lo que había que hacer.

    No se rediseña la métrica (es simple y se entiende, y eso vale), se le
    agrega un castigo por dos señales que en kremlin.ru avisan casi siempre
    que el título trae un nombre propio que el traductor no conoce:

    1. Un signo de admiración o de interrogación EN EL MEDIO del título.
       Los títulos de kremlin.ru son frases nominales, no exclamaciones: un
       "!" o un "?" en el medio es casi siempre parte del nombre de un
       evento o de un programa de televisión. Los que están al final (una
       pregunta entera como título) no cuentan, ni los que caen adentro de un
       nombre ya reconocido como intocable: ahí el nombre está resuelto y no
       hay nada que sospechar.

    HUBO UNA SEGUNDA SEÑAL Y SE SACÓ. Se probó castigar también los títulos
    con una palabra en mayúscula que quedara sin resolver. Medido contra los
    9118 títulos del archivo, mandaba 2152 al traductor automático, y
    mirando la muestra la mayoría salían BIEN por reglas justamente porque
    el nombre propio quedaba en inglés, que es lo que este módulo hace a
    propósito: "Entrevista con el diario chino Renmin Ribao", "Reunión con
    el Director General de Rostec Sergei Chemezov", "Visita a Tver Carriage
    Works". Castigarlos era cambiar traducciones buenas por otras peores.
    Una palabra en inglés sin resolver no es una señal de que el título esté
    mal: es el funcionamiento normal.

    El castigo es multiplicativo y fuerte a propósito: la idea es que el
    título cruce para abajo el umbral con el que el programa decide llamar al
    traductor automático, no que baje un poquito.
    """
    factor = 1.0

    # 1. signo de admiración o de interrogación en el medio
    sin_marcas = _MARCA.sub("", texto)
    medio = sin_marcas.rstrip()[:-1] if sin_marcas.rstrip() else ""
    if "!" in medio or "?" in medio:
        factor *= 0.4

    return factor


def _parece_apellido(reales: list[_Pieza], indice: int) -> bool:
    """¿La palabra inglesa está donde van los nombres de las personas?

    En kremlin.ru la persona va al final del título y detrás de su cargo, de
    su país o de su nombre de pila: "Reunión con el Presidente de Kazajistán
    Kassym-Jomart Tokayev". Lo que decide es qué viene ANTES, no que la
    palabra esté al final: detrás de "foro" o de "ceremonia", lo que queda en
    inglés al final del título es el nombre del evento, y ese sí hay que
    marcarlo.
    """
    for previa in reversed(reales[:indice]):
        if not previa.texto:
            continue
        palabras = _norm_clave(previa.texto).split()
        if not palabras:
            continue
        if previa.clase == "eng":
            # otro pedazo del mismo nombre: si es un nombre de pila conocido,
            # lo que sigue es el apellido y está bien que quede en inglés
            if any(p in NOMBRES_DE_PILA for p in palabras):
                return True
            continue
        if previa.clase in ("adji", "adj", "num", "art", "arti"):
            continue  # un adjetivo no corta la cadena "cargo + nombre"
        if palabras[-1] in _ANTES_DE_APELLIDO or palabras[0] in _ANTES_DE_APELLIDO:
            return True
        if palabras[-1] in NOMBRES_DE_PILA:
            return True
        if previa.texto.split()[-1][:1].isupper():
            return True  # detrás de un país o de otro nombre propio
        return False
    return False


def traducir_titulo(titulo: str) -> tuple[str, float]:
    """Devuelve (título en español, confianza de 0 a 1).

    La confianza es la proporción de palabras del original que el traductor
    supo resolver. Si queda en 0, no se reconoció nada y conviene usar otro
    traductor.
    """
    original = normalizar(titulo)
    if not original:
        return "", 0.0
    # Los nombres propios intocables se esconden primero: si no, los
    # pre-pasos y la tabla de vocabulario los desarman palabra por palabra.
    texto, guardados = _esconder_intocables(original)
    texto = _prepasar(texto)
    total = len([t for t in _TOKEN.findall(texto) if t[:1].isalnum()])
    if total == 0:
        return original, 0.0

    piezas: list[_Pieza] = []
    construccion = _buscar_construccion(texto)
    if construccion is not None:
        español, consumidos, palabras = construccion
        fuente = texto[:consumidos]
        piezas.append(
            _Pieza(_CLASE_FRASE, español, palabras, fuente, float(palabras))
        )
        resto = texto[consumidos:].lstrip()
    else:
        resto = texto

    piezas.extend(_traducir_tokens(_TOKEN.findall(resto)))
    resueltos = sum(p.credito for p in piezas)

    piezas = _acomodar_adjetivos(piezas)
    piezas = _acomodar_nombres_ingleses(piezas)
    piezas, perdido = _desmezclar(piezas)
    resueltos -= perdido
    piezas = _componer_nominales(piezas)
    piezas = _acomodar_genitivos(piezas)
    piezas = _agregar_articulos_de_cargo(piezas)
    piezas = _resolver_articulos(piezas)
    resultado = _destapar_intocables(_juntar(piezas), guardados)

    if not resultado:
        return original, 0.0
    confianza = max(0.0, min(1.0, resueltos / total))
    confianza *= _castigo_de_sospecha(texto, piezas, guardados)
    return resultado, round(max(0.0, min(1.0, confianza)), 3)


# ---------------------------------------------------------------------------
# Armado de las tablas (al final, para que todo esté definido)
# ---------------------------------------------------------------------------

_FRASES = _armar_frases()
_CONSTRUCCIONES_ORD = sorted(
    (
        (_norm_clave(en), es, len([p for p in _norm_clave(en).split() if p]))
        for en, es in CONSTRUCCIONES.items()
    ),
    key=lambda x: (-len(x[0]), x[0]),
)
# Los nombres intocables se prueban del más largo al más corto, para que
# "The Arctic — A Territory of Dialogue" gane sobre cualquier trozo suyo.
_INTOCABLES_ORD = sorted(
    (
        (_patron_intocable(nombre, guardia), len(nombre))
        for nombre, guardia in NOMBRES_INTOCABLES
    ),
    key=lambda x: -x[1],
)
