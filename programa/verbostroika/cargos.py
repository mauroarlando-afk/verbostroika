"""Traduccion de los cargos del campo `orador`.

Por que a mano y no con el traductor
------------------------------------
El campo `orador` nunca paso por el traductor: quedo entero en ingles en
26.616 bloques ("Defence Minister Sergei Shoigu"). Pasarlo por el motor es
riesgoso porque el motor tambien toca el nombre propio, y un apellido ruso
mal traducido es peor que el ingles.

Aca se hace al reves: se separa el cargo del nombre, se traduce solo el
cargo con un diccionario, y el nombre se deja intacto. Si el cargo no esta
en el diccionario, no se cambia nada: es preferible dejarlo en ingles antes
que inventar.

Ademas el castellano concuerda en genero ("Ministra de Salud Veronika
Skvortsova"), asi que el genero se saca del nombre de pila con una lista de
excepciones, porque los nombres rusos son muy regulares: los de mujer
terminan en -a o -ya casi sin falta.
"""

from __future__ import annotations

import re

# ---------------------------------------------------------------------------
# Lugares y organismos (lo que va despues de "of")
# ---------------------------------------------------------------------------
LUGARES = {
    "russia": "Rusia", "the russian federation": "la Federación Rusa",
    "kazakhstan": "Kazajistán", "the republic of kazakhstan": "la República de Kazajistán",
    "belarus": "Bielorrusia", "the republic of belarus": "la República de Bielorrusia",
    "tajikistan": "Tayikistán", "the republic of tajikistan": "la República de Tayikistán",
    "uzbekistan": "Uzbekistán", "the republic of uzbekistan": "la República de Uzbekistán",
    "kyrgyzstan": "Kirguistán", "the kyrgyz republic": "la República Kirguisa",
    "turkmenistan": "Turkmenistán", "azerbaijan": "Azerbaiyán",
    "armenia": "Armenia", "the republic of armenia": "la República de Armenia",
    "moldova": "Moldavia", "the republic of moldova": "la República de Moldavia",
    "georgia": "Georgia", "ukraine": "Ucrania",
    "south ossetia": "Osetia del Sur", "abkhazia": "Abjasia",
    "turkey": "Turquía", "the republic of turkey": "la República de Turquía",
    "china": "China", "the people's republic of china": "la República Popular China",
    "india": "la India", "the republic of india": "la República de la India",
    "iran": "Irán", "the islamic republic of iran": "la República Islámica de Irán",
    "iraq": "Irak", "syria": "Siria", "egypt": "Egipto", "israel": "Israel",
    "japan": "Japón", "mongolia": "Mongolia", "vietnam": "Vietnam",
    "indonesia": "Indonesia", "the republic of indonesia": "la República de Indonesia",
    "south africa": "Sudáfrica", "the republic of south africa": "la República de Sudáfrica",
    "brazil": "Brasil", "cuba": "Cuba", "venezuela": "Venezuela",
    "nicaragua": "Nicaragua", "bolivia": "Bolivia", "argentina": "Argentina",
    "france": "Francia", "germany": "Alemania", "italy": "Italia",
    "austria": "Austria", "hungary": "Hungría", "serbia": "Serbia",
    "finland": "Finlandia", "sweden": "Suecia", "norway": "Noruega",
    "greece": "Grecia", "spain": "España", "portugal": "Portugal",
    "the netherlands": "los Países Bajos", "belgium": "Bélgica",
    "poland": "Polonia", "bulgaria": "Bulgaria", "romania": "Rumania",
    "slovakia": "Eslovaquia", "slovenia": "Eslovenia", "croatia": "Croacia",
    "the czech republic": "la República Checa", "switzerland": "Suiza",
    "the united states": "los Estados Unidos", "the united kingdom": "el Reino Unido",
    "saudi arabia": "Arabia Saudita", "the uae": "los Emiratos Árabes Unidos",
    "the united arab emirates": "los Emiratos Árabes Unidos",
    "qatar": "Catar", "algeria": "Argelia", "ethiopia": "Etiopía",
    "zimbabwe": "Zimbabue", "angola": "Angola", "mali": "Malí",
    "myanmar": "Myanmar", "laos": "Laos", "cambodia": "Camboya",
    "north korea": "Corea del Norte", "south korea": "Corea del Sur",
    "the dprk": "la República Popular Democrática de Corea",
    "pakistan": "Pakistán", "bangladesh": "Bangladés", "sri lanka": "Sri Lanka",
    "cyprus": "Chipre", "malta": "Malta", "iceland": "Islandia",
    "estonia": "Estonia", "latvia": "Letonia", "lithuania": "Lituania",
    # organismos
    "the state duma": "la Duma Estatal",
    "the federation council": "el Consejo de la Federación",
    "the security council": "el Consejo de Seguridad",
    "the constitutional court": "el Tribunal Constitucional",
    "the supreme court": "el Tribunal Supremo",
    "the accounts chamber": "la Cámara de Cuentas",
    "the central bank": "el Banco Central",
    "the central bank of russia": "el Banco Central de Rusia",
    "the central election commission": "la Comisión Electoral Central",
    "the presidential executive office": "la Administración Presidencial",
    "the russian academy of sciences": "la Academia de Ciencias de Rusia",
    "the russian union of industrialists and entrepreneurs":
        "la Unión Rusa de Industriales y Empresarios",
    "the federal security service": "el Servicio Federal de Seguridad",
    "the federal customs service": "el Servicio Federal de Aduanas",
    "the federal tax service": "el Servicio Federal de Impuestos",
    "the federal antimonopoly service": "el Servicio Federal Antimonopolio",
    "the federal service for financial monitoring":
        "el Servicio Federal de Supervisión Financiera",
    "the general staff": "el Estado Mayor",
    "the general staff of the russian armed forces":
        "el Estado Mayor de las Fuerzas Armadas de Rusia",
    "the russian armed forces": "las Fuerzas Armadas de Rusia",
    "the investigative committee": "el Comité de Instrucción",
    "the prosecutor general's office": "la Fiscalía General",
    "the chamber of commerce and industry": "la Cámara de Comercio e Industria",
    "the pension fund": "el Fondo de Pensiones",
    "the russian direct investment fund": "el Fondo Ruso de Inversión Directa",
    "moscow": "Moscú", "st petersburg": "San Petersburgo",
    "the eurasian economic commission": "la Comisión Económica Euroasiática",
    "the olympic committee": "el Comité Olímpico",
    "the russian olympic committee": "el Comité Olímpico de Rusia",
    "the world health organisation": "la Organización Mundial de la Salud",
    "the united nations": "las Naciones Unidas",
    "the international olympic committee": "el Comité Olímpico Internacional",
    # Organismos federales rusos que aparecen seguido
    "the federal service for financial monitoring":
        "el Servicio Federal de Supervisión Financiera",
    "the federal medical-biological agency":
        "la Agencia Federal Médico-Biológica",
    "the federal agency for tourism": "la Agencia Federal de Turismo",
    "the federal agency for fishery": "la Agencia Federal de Pesca",
    "the federal agency for youth affairs":
        "la Agencia Federal de Asuntos de la Juventud",
    "the federal service for supervision of natural resources":
        "el Servicio Federal de Supervisión de Recursos Naturales",
    "the federal penitentiary service":
        "el Servicio Federal Penitenciario",
    "the federal bailiff service": "el Servicio Federal de Alguaciles",
    "the federal guard service": "el Servicio Federal de Protección",
    "the foreign intelligence service":
        "el Servicio de Inteligencia Exterior",
    "the national guard": "la Guardia Nacional",
    "the federation of independent trade unions of russia":
        "la Federación de Sindicatos Independientes de Rusia",
    "the agency for strategic initiatives":
        "la Agencia de Iniciativas Estratégicas",
    "the national research centre kurchatov institute":
        "el Centro Nacional de Investigación Instituto Kurchatov",
    "moscow state university": "la Universidad Estatal de Moscú",
    "the russian olympic committee": "el Comité Olímpico de Rusia",
    "the european commission": "la Comisión Europea",
    "the european council": "el Consejo Europeo",
    "the european union": "la Unión Europea",
    "the world bank": "el Banco Mundial",
    "the eurasian development bank":
        "el Banco Euroasiático de Desarrollo",
    "vtb bank": "el banco VTB",
    "sberbank": "Sberbank",
    "the republic of crimea": "la República de Crimea",
    "the chechen republic": "la República de Chechenia",
    "the republic of tatarstan": "la República de Tartaristán",
    "the republic of bashkortostan": "la República de Baskortostán",
    "the republic of dagestan": "la República de Daguestán",
    "the republic of sakha": "la República de Sajá",
    "the republic of buryatia": "la República de Buriatia",
    "the republic of karelia": "la República de Carelia",
    "the republic of mordovia": "la República de Mordovia",
    "the udmurt republic": "la República de Udmurtia",
    "the republic of kalmykia": "la República de Kalmukia",
    "the republic of ingushetia": "la República de Ingusetia",
    "north ossetia": "Osetia del Norte",
    "the republic of adygea": "la República de Adiguesia",
    # Paises que faltaban
    "malaysia": "Malasia", "eritrea": "Eritrea", "ethiopia": "Etiopía",
    "the philippines": "Filipinas", "thailand": "Tailandia",
    "singapore": "Singapur", "myanmar": "Myanmar", "nepal": "Nepal",
    "sri lanka": "Sri Lanka", "jordan": "Jordania", "lebanon": "Líbano",
    "libya": "Libia", "sudan": "Sudán", "south sudan": "Sudán del Sur",
    "nigeria": "Nigeria", "kenya": "Kenia", "tanzania": "Tanzania",
    "uganda": "Uganda", "ghana": "Ghana", "senegal": "Senegal",
    "morocco": "Marruecos", "tunisia": "Túnez", "mozambique": "Mozambique",
    "namibia": "Namibia", "botswana": "Botsuana", "zambia": "Zambia",
    "congo": "el Congo", "guinea": "Guinea", "mauritania": "Mauritania",
    "chile": "Chile", "peru": "Perú", "colombia": "Colombia",
    "ecuador": "Ecuador", "uruguay": "Uruguay", "paraguay": "Paraguay",
    "mexico": "México", "panama": "Panamá", "honduras": "Honduras",
    "guatemala": "Guatemala", "el salvador": "El Salvador",
    "costa rica": "Costa Rica", "haiti": "Haití",
    "the dominican republic": "la República Dominicana",
    "denmark": "Dinamarca", "ireland": "Irlanda", "luxembourg": "Luxemburgo",
    "albania": "Albania", "macedonia": "Macedonia",
    "north macedonia": "Macedonia del Norte",
    "bosnia and herzegovina": "Bosnia y Herzegovina",
    "montenegro": "Montenegro", "new zealand": "Nueva Zelanda",
    "australia": "Australia", "canada": "Canadá", "bahrain": "Baréin",
    "kuwait": "Kuwait", "oman": "Omán", "yemen": "Yemen",
    "afghanistan": "Afganistán", "bangladesh": "Bangladés",
    "the maldives": "las Maldivas", "brunei": "Brunéi",
    "the vatican": "el Vaticano", "san marino": "San Marino",
}

# Empresas y entes que no se traducen: son razon social o marca.
NOMBRES_PROPIOS = {
    "gazprom", "rosneft", "lukoil", "novatek", "rosatom", "sberbank", "vtb",
    "rostec", "rosseti", "transneft", "aeroflot", "rushydro", "sibur",
    "russian railways", "norilsk nickel", "severstal", "rusal", "alrosa",
    "vnesheconombank", "vеb", "veb", "rostelecom", "uralvagonzavod",
    "united shipbuilding corporation", "united aircraft corporation",
    "sukhoi", "kamaz", "avtovaz", "yandex", "rusnano", "roscosmos",
    "gazprom neft", "inter rao", "rosgeo", "rosagroleasing",
}

# Carteras ministeriales
CARTERAS = {
    "defence": "Defensa", "defense": "Defensa",
    "foreign affairs": "Asuntos Exteriores", "foreign": "Asuntos Exteriores",
    "finance": "Finanzas", "economic development": "Desarrollo Económico",
    "economy": "Economía", "energy": "Energía",
    "health": "Salud", "healthcare": "Salud",
    "transport": "Transporte", "education": "Educación",
    "science and higher education": "Ciencia y Educación Superior",
    "culture": "Cultura", "sport": "Deporte", "sports": "Deporte",
    "agriculture": "Agricultura", "justice": "Justicia",
    "the interior": "Interior", "interior": "Interior",
    "internal affairs": "Interior",
    "industry and trade": "Industria y Comercio",
    "trade": "Comercio", "industry": "Industria",
    "labour": "Trabajo", "labor": "Trabajo",
    "labour and social protection": "Trabajo y Protección Social",
    "natural resources": "Recursos Naturales",
    "natural resources and environment": "Recursos Naturales y Medio Ambiente",
    "construction": "Construcción",
    "construction, housing and utilities": "Construcción, Vivienda y Servicios",
    "emergency situations": "Situaciones de Emergencia",
    "civil defence, emergencies and natural disaster relief":
        "Defensa Civil, Emergencias y Catástrofes",
    "digital development": "Desarrollo Digital",
    "digital development, communications and mass media":
        "Desarrollo Digital, Comunicaciones y Medios",
    "communications": "Comunicaciones",
    "communications and mass media": "Comunicaciones y Medios",
    "far east development": "Desarrollo del Extremo Oriente",
    "the far east and arctic": "el Extremo Oriente y el Ártico",
    "regional development": "Desarrollo Regional",
    "housing and utilities": "Vivienda y Servicios",
    "science": "Ciencia", "higher education": "Educación Superior",
    "social protection": "Protección Social",
    "environment": "Medio Ambiente", "ecology": "Ecología",
    "tourism": "Turismo", "atomic energy": "Energía Atómica",
}

# Cargos sueltos. Masculino y femenino.
CARGOS = {
    "president": ("Presidente", "Presidenta"),
    "prime minister": ("Primer ministro", "Primera ministra"),
    "deputy prime minister": ("Viceprimer ministro", "Viceprimera ministra"),
    "first deputy prime minister":
        ("Primer viceprimer ministro", "Primera viceprimera ministra"),
    "deputy minister": ("Viceministro", "Viceministra"),
    "first deputy minister": ("Primer viceministro", "Primera viceministra"),
    "minister": ("Ministro", "Ministra"),
    "acting minister": ("Ministro en funciones", "Ministra en funciones"),
    "chairman": ("Presidente", "Presidenta"),
    "chairperson": ("Presidente", "Presidenta"),
    "chairwoman": ("Presidenta", "Presidenta"),
    "deputy chairman": ("Vicepresidente", "Vicepresidenta"),
    "vice president": ("Vicepresidente", "Vicepresidenta"),
    "speaker": ("Presidente", "Presidenta"),
    "head": ("Titular", "Titular"),
    "acting head": ("Titular en funciones", "Titular en funciones"),
    "director": ("Director", "Directora"),
    "director general": ("Director General", "Directora General"),
    "deputy director": ("Subdirector", "Subdirectora"),
    "ceo": ("Director Ejecutivo", "Directora Ejecutiva"),
    "governor": ("Gobernador", "Gobernadora"),
    "acting governor": ("Gobernador en funciones", "Gobernadora en funciones"),
    "mayor": ("Alcalde", "Alcaldesa"),
    "ambassador": ("Embajador", "Embajadora"),
    "secretary": ("Secretario", "Secretaria"),
    "secretary general": ("Secretario General", "Secretaria General"),
    "state secretary": ("Secretario de Estado", "Secretaria de Estado"),
    "press secretary": ("Vocero", "Vocera"),
    "chief of staff": ("Jefe de Gabinete", "Jefa de Gabinete"),
    "chief": ("Jefe", "Jefa"),
    "commander": ("Comandante", "Comandante"),
    "commander-in-chief": ("Comandante en Jefe", "Comandante en Jefe"),
    "adviser": ("Asesor", "Asesora"),
    "advisor": ("Asesor", "Asesora"),
    "aide": ("Asistente", "Asistente"),
    "presidential aide": ("Asistente presidencial", "Asistente presidencial"),
    "envoy": ("Enviado", "Enviada"),
    "presidential envoy": ("Enviado presidencial", "Enviada presidencial"),
    "plenipotentiary envoy": ("Enviado plenipotenciario", "Enviada plenipotenciaria"),
    "rector": ("Rector", "Rectora"),
    "deputy": ("Diputado", "Diputada"),
    "prosecutor general": ("Fiscal General", "Fiscal General"),
    "deputy chief of staff": ("Subjefe de Gabinete", "Subjefa de Gabinete"),
    "first deputy chief of staff":
        ("Primer subjefe de Gabinete", "Primera subjefa de Gabinete"),
    "general director": ("Director General", "Directora General"),
    "acting director": ("Director en funciones", "Directora en funciones"),
    "first deputy chairman": ("Primer vicepresidente", "Primera vicepresidenta"),
    "deputy speaker": ("Vicepresidente", "Vicepresidenta"),
    "deputy governor": ("Vicegobernador", "Vicegobernadora"),
    "deputy mayor": ("Vicealcalde", "Vicealcaldesa"),
    "deputy secretary": ("Subsecretario", "Subsecretaria"),
    "co-chairman": ("Copresidente", "Copresidenta"),
    "deputy president": ("Vicepresidente", "Vicepresidenta"),
    "deputy foreign minister":
        ("Viceministro de Asuntos Exteriores", "Viceministra de Asuntos Exteriores"),
    "deputy defence minister":
        ("Viceministro de Defensa", "Viceministra de Defensa"),
    "deputy finance minister":
        ("Viceministro de Finanzas", "Viceministra de Finanzas"),
    "chief of the general staff": ("Jefe del Estado Mayor", "Jefa del Estado Mayor"),
    "first deputy prime minister and finance minister":
        ("Primer viceprimer ministro y ministro de Finanzas",
         "Primera viceprimera ministra y ministra de Finanzas"),
    "acting president": ("Presidente en funciones", "Presidenta en funciones"),
    "deputy chief": ("Subjefe", "Subjefa"),
    "chief executive": ("Director Ejecutivo", "Directora Ejecutiva"),
    "board chairman": ("Presidente del Directorio", "Presidenta del Directorio"),
    "management board chairman":
        ("Presidente del Consejo de Administración", "Presidenta del Consejo de Administración"),
}

# Nombres de pila que terminan en -a o -ya pero son de varon.
VARONES_EN_A = {
    "ilya", "nikita", "kuzma", "foma", "savva", "yegorka", "danila",
    "gavrila", "mustafa", "musa", "bula", "attila", "akhra", "aslanbek",
}
# Nombres de pila de mujer que no terminan en -a.
MUJERES_SIN_A = {
    "lyubov", "nadezhde", "yelizaveta", "aigul", "gulnara", "nailya",
    "liubov", "lubov", "ljubov",
}


def genero_del_nombre(nombre: str) -> str:
    """Devuelve 'f' o 'm' a partir del nombre de pila."""
    pila = (nombre or "").strip().split()
    if not pila:
        return "m"
    p = pila[0].lower().strip(".,")
    if p in VARONES_EN_A:
        return "m"
    if p in MUJERES_SIN_A:
        return "f"
    if p.endswith(("ya", "iya")):
        return "f"
    if p.endswith("a"):
        return "f"
    return "m"


_SOLO_LETRAS = re.compile(r"^[A-Za-z'’\-]+$")

# Palabras que no pueden quedar en el resultado. Si sobrevive alguna, el
# cargo quedo a medio traducir y es mejor no tocarlo: en ingles entero se
# entiende, mezclado parece un error del archivo.
# Ojo: aca NO pueden ir palabras que se escriban igual en ingles y en
# castellano. "director", "general", "federal", "rector" y "mayor" estaban
# en esta lista y hacian que se rechazara toda traduccion correcta que las
# contuviera: "Director Ejecutivo de Gazprom" y "Jefe del Estado Mayor"
# quedaban sin traducir. Las que quedan no existen en castellano con la
# misma grafia, asi que si sobrevive una es porque el cargo quedo a medio
# traducir.
_RECHAZO = re.compile(
    r"\b(of|the|and|for|at|to|in|on|with|officer|information|minister|"
    r"ministry|president|deputy|prime|chairman|chairperson|head|governor|"
    r"secretary|ambassador|chief|acting|ceo|city|town|"
    r"commander|adviser|advisor|envoy|speaker|aide|assistant|prosecutor|"
    r"south|north|west|east|new|first|state|affairs|"
    r"development|service|agency|committee|council|board|management|"
    r"corporation|company|republic|territory|university|institute|"
    r"centre|center|commission|chamber|court|academy|association)\b",
    re.IGNORECASE)


def _partir(orador: str) -> tuple[str, str]:
    """Separa (cargo, nombre). El nombre es la cola de palabras que no son
    vocabulario de cargo. Si no se puede separar, devuelve ('', orador)."""
    palabras = orador.split()
    if len(palabras) < 2:
        return "", orador
    corte = len(palabras)
    for i in range(len(palabras) - 1, -1, -1):
        p = palabras[i].strip(".,").lower()
        if p in _PALABRAS_CARGO or not _SOLO_LETRAS.match(palabras[i].strip(".,")):
            break
        corte = i
    cargo = " ".join(palabras[:corte]).strip()
    nombre = " ".join(palabras[corte:]).strip()
    if not cargo or not nombre:
        return "", orador
    return cargo, nombre


# Patrones productivos: organismos que se arman siempre igual. El valor usa
# {} para el resto, que se traduce aparte o se deja como esta.
PATRONES_ORG = [
    (r"^(?:the\s+)?federal agency for (.+)$", "la Agencia Federal de {}"),
    (r"^(?:the\s+)?federal service for (.+)$", "el Servicio Federal de {}"),
    (r"^(?:the\s+)?federal agency (.+)$", "la Agencia Federal {}"),
    (r"^(?:the\s+)?ministry of (.+)$", "el Ministerio de {}"),
    (r"^(?:the\s+)?ministry for (.+)$", "el Ministerio de {}"),
    (r"^(?:the\s+)?(.+) state corporation$", "la corporación estatal {}"),
    (r"^(?:the\s+)?state (?:atomic energy )?corporation (.+)$",
     "la corporación estatal {}"),
    (r"^(?:the\s+)?(.+) state university$", "la Universidad Estatal de {}"),
    (r"^(?:the\s+)?(.+) state technical university$",
     "la Universidad Técnica Estatal de {}"),
    (r"^(?:the\s+)?(.+) region$", "la región de {}"),
    (r"^(?:the\s+)?(.+) territory$", "el territorio de {}"),
    (r"^(?:the\s+)?(.+) oblast$", "la provincia de {}"),
    (r"^(?:the\s+)?republic of (.+)$", "la República de {}"),
    (r"^(?:the\s+)?(.+) bank management board$",
     "el Consejo de Administración del banco {}"),
]

# Siglas que se dejan como estan, con articulo.
SIGLAS = {
    "fifa": "la FIFA", "uefa": "la UEFA", "ioc": "el COI", "un": "la ONU",
    "who": "la OMS", "opec": "la OPEP", "nato": "la OTAN", "imf": "el FMI",
    "unesco": "la UNESCO", "brics": "los BRICS", "eaeu": "la UEEA",
    "csto": "la OTSC", "sco": "la OCS", "cis": "la CEI", "wto": "la OMC",
    "rosatom": "Rosatom", "rospotrebnadzor": "Rospotrebnadzor",
    "roscosmos": "Roscosmos", "gazprom": "Gazprom", "rosneft": "Rosneft",
    "rostec": "Rostec", "sberbank": "Sberbank", "vtb": "el VTB",
}

_SIGLA = re.compile(r"^[A-Z]{2,6}$")


def _traducir_lugar(resto: str, profundidad: int = 0) -> str | None:
    bruto = resto.strip().rstrip(".,")
    r = bruto.lower()
    sin_the = r[4:] if r.startswith("the ") else r

    if r in LUGARES:
        return LUGARES[r]
    if sin_the in LUGARES:
        return LUGARES[sin_the]
    if ("the " + sin_the) in LUGARES:
        return LUGARES["the " + sin_the]
    if r in CARTERAS:
        return CARTERAS[r]
    if sin_the in CARTERAS:
        return CARTERAS[sin_the]
    if sin_the in NOMBRES_PROPIOS:
        return bruto
    if sin_the in SIGLAS:
        return SIGLAS[sin_the]
    if _SIGLA.match(bruto):
        return "la " + bruto

    if profundidad < 2:
        for patron, plantilla in PATRONES_ORG:
            # Se busca sobre el texto original, no sobre el minusculizado,
            # para no perder las mayusculas de los nombres propios.
            m = re.match(patron, bruto, re.IGNORECASE)
            if not m:
                continue
            crudo = m.group(1).strip()
            dentro = _traducir_lugar(crudo, profundidad + 1)
            if dentro is None:
                if crudo and crudo[:1].isupper():
                    dentro = crudo
                else:
                    continue
            dentro = re.sub(r"^(el|la|los|las)\s+", "", dentro)
            return plantilla.format(dentro)
    return None


def traducir_cargo(orador: str) -> tuple[str, bool]:
    """Traduce el cargo de un `orador`, dejando el nombre intacto.

    Devuelve (texto, se_cambio). Si no reconoce el cargo, devuelve el
    original sin tocar.
    """
    o = (orador or "").strip()
    if not o:
        return orador, False
    cargo, nombre = _partir(o)
    if not cargo:
        return orador, False

    gen = genero_del_nombre(nombre)
    c = cargo.strip().rstrip(",")
    cl = c.lower()

    # 0. Cargo doble unido por guion: "Deputy Prime Minister - Minister of X".
    partes = re.split(r"\s*[–—-]\s*", c)
    if len(partes) == 2 and all(p.strip() for p in partes):
        a, hubo_a = _solo_cargo(partes[0].strip(), gen)
        b, hubo_b = _solo_cargo(partes[1].strip(), gen)
        if hubo_a and hubo_b:
            junto = f"{a} y {b[0].lower() + b[1:]} {nombre}"
            if not _RECHAZO.search(junto):
                return junto, True

    # 0.b "<Cargo> to the President"
    m = re.match(r"^(.*?)\s+to the president$", cl)
    if m and m.group(1).strip() in CARGOS:
        base = CARGOS[m.group(1).strip()][0 if gen == "m" else 1]
        junto = f"{base} del Presidente {nombre}"
        if not _RECHAZO.search(junto):
            return junto, True

    texto, hubo = _solo_cargo(c, gen)
    if hubo:
        # El control va sobre el resultado entero, no solo sobre el cargo:
        # si el ingles quedo del lado del nombre, tampoco sirve.
        junto = f"{texto} {nombre}"
        if not _RECHAZO.search(junto):
            return junto, True
    return orador, False


_SUFIJOS = (
    ("minister", "minister"), ("mayor", "mayor"), ("governor", "governor"),
    ("speaker", "speaker"), ("ceo", "ceo"), ("chairman", "chairman"),
    ("chairperson", "chairperson"), ("rector", "rector"),
    ("director", "director"), ("president", "president"),
    ("ambassador", "ambassador"), ("secretary", "secretary"),
)


def _solo_cargo(c: str, gen: str) -> tuple[str, bool]:
    """Traduce un cargo sin nombre. Devuelve (texto, se_reconocio)."""
    c = c.strip().rstrip(",")
    cl = c.lower()
    i = 0 if gen == "m" else 1

    # 1. Cargo tal cual: "Prime Minister", "Deputy Prime Minister"
    if cl in CARGOS:
        return CARGOS[cl][i], True

    # 2. "<Cargo> of <lugar u organismo>": "President of Kazakhstan"
    m = re.match(r"^(.*?)\s+(?:of|for)\s+(.+)$", c, re.IGNORECASE)
    if m:
        base, resto = m.group(1).strip().lower(), m.group(2).strip()
        if base in CARGOS:
            tr = _traducir_lugar(resto)
            if tr:
                union = "de " if not re.match(r"^(el|la|los|las)\s", tr) else ""
                if union == "":
                    art = tr.split(" ", 1)[0].lower()
                    resto_tr = tr.split(" ", 1)[1] if " " in tr else ""
                    contrae = {"el": "del", "la": "de la",
                               "los": "de los", "las": "de las"}[art]
                    return f"{CARGOS[base][i]} {contrae} {resto_tr}".strip(), True
                return f"{CARGOS[base][i]} {union}{tr}", True

    # 3. "<Cartera u organismo> <Cargo>": "Defence Minister", "Gazprom CEO"
    for sufijo, clave in _SUFIJOS:
        if cl.endswith(" " + sufijo):
            delante = c[: -(len(sufijo) + 1)].strip()
            tr = _traducir_lugar(delante)
            if tr:
                if re.match(r"^(el|la|los|las)\s", tr):
                    art, _, resto_tr = tr.partition(" ")
                    contrae = {"el": "del", "la": "de la",
                               "los": "de los", "las": "de las"}[art.lower()]
                    return f"{CARGOS[clave][i]} {contrae} {resto_tr}".strip(), True
                return f"{CARGOS[clave][i]} de {tr}", True

    return c, False


# El vocabulario de cargos se arma al final, cuando ya estan todos los
# diccionarios cargados. Sirve para saber donde termina el cargo y empieza
# el nombre propio.
_PALABRAS_CARGO = set()
for _k in list(CARGOS) + list(CARTERAS) + list(LUGARES) + list(SIGLAS) + list(NOMBRES_PROPIOS):
    _PALABRAS_CARGO.update(_k.split())
_PALABRAS_CARGO.update({
    "of", "the", "and", "for", "on", "in", "republic", "federal", "state",
    "russian", "russia", "committee", "council", "service", "agency",
    "ministry", "office", "corporation", "company", "bank", "fund",
    "university", "institute", "centre", "center", "region", "oblast",
    "territory", "district", "city", "board", "management", "commission",
    "chamber", "court", "academy", "sciences", "union", "association",
    "group", "holding", "plant", "factory", "railways", "airlines",
})
