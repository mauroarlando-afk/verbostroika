"""Reparacion de la traduccion: detectar lo que quedo en ingles y arreglarlo.

Por que existe este modulo
--------------------------
Argos (el traductor sin internet) a veces devuelve la oracion en ingles tal
cual, sin avisar. No es que el programa se la saltee: el modelo la copia.
Pasa en tres casos medidos:

  1. Vocativos sueltos: "Colleagues," o "Mr President," solos en un bloque.
     Si al vocativo le sigue texto ("Colleagues, good afternoon.") traduce
     bien; solo, lo copia.
  2. Oraciones que empiezan con "Mr " sin punto ("Mr Kuvshinnikov told...").
     Si se le pone cualquier cosa adelante, traduce bien.
  3. Oraciones largas con varias comas. Partidas por coma, traduce bien.

Asi que el arreglo no es volver a pedirle lo mismo al traductor: es
(a) un diccionario para los vocativos, que son formulas fijas, y
(b) una escalera de reintentos para el resto, que rodea la falla del modelo.

Todo funciona sin internet y sin instalar nada nuevo.
"""

from __future__ import annotations

import re
import unicodedata

# ---------------------------------------------------------------------------
# 1. Deteccion de ingles sin depender de ninguna biblioteca
# ---------------------------------------------------------------------------

# Palabras de funcion inglesas (articulos, preposiciones, auxiliares,
# pronombres, conjunciones). Se excluyen a proposito las que tambien son
# palabras validas del espanol o aparecen igual: "no", "son", "fin", "mi",
# "me", "sin", "la", "ha", "van", "da", "ir", "al", "el".
FUNCIONALES_EN = frozenset("""
a an the of to in on at by for from with without within into onto upon over
under above below between among across through during before after since
until while and or but nor so yet because although though unless whereas
if then than that this these those there here where when who whom whose
which what why how is are was were be been being am do does did done doing
has have had having will would shall should can could may might must
i you he she it we they him her us them my your his their our its
not also very much more most many such own same other another any all both
each few several own just only even still already yet about against
towards toward behind beyond besides despite regarding concerning
whether neither either whom thus hence therefore moreover furthermore
however nevertheless nonetheless meanwhile thereby whereby herein
""".split())

# Palabras inglesas de contenido que nunca son espanol y aparecen seguido en
# los discursos del Kremlin. Suman evidencia cuando hay pocas funcionales.
CONTENIDO_EN = frozenset("""
government country countries people russian russia russias soviet president
presidents minister ministry defence defense foreign affairs council
committee state states federation republic region regional city citizens
development economy economic growth percent billion trillion million
thousand rouble roubles dollars year years today tomorrow yesterday
meeting meetings talks speech speeches remarks question questions answer
answers colleagues colleague friends dear ladies gentlemen comrade comrades
work working jobs company companies enterprise industry industrial energy
gas oil nuclear power plant railways roads road building build built
support supported supporting security military army forces troops war
peace agreement agreements treaty law laws legal court courts rights
right need needed needs important issue issues problem problems
decision decisions programme program project projects plan plans
school schools university students children families family health
medical hospital doctors teachers culture sport sports science research
technology technologies digital modern new good great large small
first second third next last previous current future past
according including together within across including provide provided
provides ensure ensuring continue continued continuing increase increased
reduce reduced improve improved create created creating develop developed
said says told asked answered spoke speaking addressed thanked
""".split())

_PALABRA = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ']{2,}")

# Oracion: hasta un punto, signo de exclamacion o de interrogacion seguido de
# espacio y mayuscula, o fin de texto. Se cuida de no partir en "Mr." ni en
# iniciales ni en numeros con punto decimal.
_FIN_ORACION = re.compile(
    r"(?<![A-Z])(?<!\bMr)(?<!\bMrs)(?<!\bDr)(?<!\bSr)(?<!\bSra)(?<!\bSt)"
    r"([.!?…])(\s+)(?=[«\"'(¿¡A-ZÁÉÍÓÚÑ])"
)


def partir_en_oraciones(texto: str) -> list[str]:
    """Parte un parrafo en oraciones, dejando el separador pegado a cada una."""
    if not texto:
        return []
    piezas: list[str] = []
    ultimo = 0
    for m in _FIN_ORACION.finditer(texto):
        piezas.append(texto[ultimo:m.end(1)])
        ultimo = m.end(2)
    resto = texto[ultimo:]
    if resto.strip():
        piezas.append(resto)
    return piezas or [texto]


def medir_ingles(texto: str) -> dict:
    """Devuelve cuantas palabras de funcion hay y cuantas son inglesas."""
    palabras = [p.lower() for p in _PALABRA.findall(texto or "")]
    func_en = sum(1 for p in palabras if p in FUNCIONALES_EN)
    cont_en = sum(1 for p in palabras if p in CONTENIDO_EN)
    return {
        "palabras": len(palabras),
        "funcionales_en": func_en,
        "contenido_en": cont_en,
        "senales": func_en + cont_en,
    }


def esta_en_ingles(texto: str) -> bool:
    """Criterio para decir que un texto quedo en ingles.

    Pide tres cosas a la vez, para no marcar espanol por error:
      - al menos 3 senales inglesas (palabras de funcion o de contenido que
        no existen en espanol);
      - que esas senales sean al menos el 25 % de las palabras del texto;
      - que no haya acentos ni enes, que en un texto espanol de este largo
        aparecen casi siempre.
    Para textos de menos de 4 palabras no decide: eso lo resuelve el
    diccionario de vocativos.
    """
    t = (texto or "").strip()
    if not t:
        return False
    m = medir_ingles(t)
    if m["palabras"] < 4:
        return False
    if m["senales"] < 3:
        return False
    if m["senales"] / m["palabras"] < 0.25:
        return False
    # Un acento o una ene delata espanol, pero no si es un nombre propio
    # ruso transliterado al espanol dentro de una oracion inglesa.
    sin_tilde = unicodedata.normalize("NFD", t)
    tildes = sum(1 for c in sin_tilde if c in "́̃̈") + t.count("ñ") + t.count("Ñ")
    if tildes > m["palabras"] / 12:
        return False
    return True


# ---------------------------------------------------------------------------
# 2. Vocativos: diccionario, porque son formulas fijas
# ---------------------------------------------------------------------------

# Clave: el vocativo en ingles, en minusculas y sin el signo final.
# Valor: como se dice en castellano.
VOCATIVOS = {
    "colleagues": "Colegas",
    "dear colleagues": "Estimados colegas",
    "esteemed colleagues": "Distinguidos colegas",
    "my colleagues": "Colegas míos",
    "colleagues and friends": "Colegas y amigos",
    "dear friends": "Estimados amigos",
    "friends": "Amigos",
    "dear friends and colleagues": "Estimados amigos y colegas",
    "mr president": "Señor Presidente",
    "madam president": "Señora Presidenta",
    "mr prime minister": "Señor Primer Ministro",
    "madam prime minister": "Señora Primera Ministra",
    "mr chairman": "Señor Presidente",
    "madam chairperson": "Señora Presidenta",
    "mr chancellor": "Señor Canciller",
    "mr secretary general": "Señor Secretario General",
    "mr minister": "Señor Ministro",
    "mr ambassador": "Señor Embajador",
    "mr speaker": "Señor Presidente de la Cámara",
    "mr governor": "Señor Gobernador",
    "mr mayor": "Señor Alcalde",
    "mr director": "Señor Director",
    "comrade officers": "Camaradas oficiales",
    "comrades": "Camaradas",
    "comrade soldiers and sailors": "Camaradas soldados y marineros",
    "comrade generals and admirals": "Camaradas generales y almirantes",
    "ladies and gentlemen": "Señoras y señores",
    "good afternoon": "Buenas tardes",
    "good morning": "Buenos días",
    "good evening": "Buenas noches",
    "good day": "Buen día",
    "citizens of russia": "Ciudadanos de Rusia",
    "dear citizens of russia": "Estimados ciudadanos de Rusia",
    "friends and colleagues": "Amigos y colegas",
    "distinguished guests": "Distinguidos invitados",
    "dear guests": "Estimados invitados",
    "your excellency": "Su Excelencia",
    "your excellencies": "Sus Excelencias",
    "your holiness": "Su Santidad",
    "dear veterans": "Estimados veteranos",
    "dear students": "Estimados estudiantes",
    "dear teachers": "Estimados maestros",
    "dear participants": "Estimados participantes",
    "dear compatriots": "Estimados compatriotas",
    "fellow citizens": "Conciudadanos",
    "members of the federation council": "Miembros del Consejo de la Federación",
    "deputies of the state duma": "Diputados de la Duma Estatal",
}

# Saludos que pueden ir pegados al vocativo: "Colleagues, good afternoon."
SALUDOS = {
    "good afternoon": "buenas tardes",
    "good morning": "buenos días",
    "good evening": "buenas noches",
    "good day": "buen día",
    "hello": "hola",
    "welcome": "bienvenidos",
    "thank you": "gracias",
}

_SEPARADOR = re.compile(r"\s*([,;:!.])\s*")


def _normalizar_clave(s: str) -> str:
    s = s.strip().lower()
    s = s.replace("mr.", "mr").replace("mrs.", "mrs").replace("dr.", "dr")
    s = re.sub(r"[^a-z ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def traducir_vocativos(texto: str) -> tuple[str, int]:
    """Traduce los vocativos ingleses de un texto corto.

    Trabaja solo sobre las piezas separadas por coma, punto y coma o dos
    puntos, y solo si la pieza entera es un vocativo conocido. Asi no toca
    nada que no sea exactamente una de esas formulas.

    Devuelve (texto, cuantos cambios).
    """
    t = (texto or "").strip()
    if not t:
        return texto, 0
    piezas = _SEPARADOR.split(t)
    if not piezas:
        return texto, 0
    cambios = 0
    salida: list[str] = []
    for i, pieza in enumerate(piezas):
        es_separador = (i % 2 == 1)
        if es_separador:
            salida.append(pieza)
            continue
        clave = _normalizar_clave(pieza)
        if not clave:
            salida.append(pieza)
            continue
        # Va en minuscula solo si viene despues de una coma o un punto y
        # coma. Despues de dos puntos, punto o signo de admiracion, empieza
        # oracion nueva y va en mayuscula: "Vladimir Putin: Colegas,".
        anterior = piezas[i - 1].strip() if i > 0 else ""
        sigue_oracion = anterior in (",", ";")
        if clave in VOCATIVOS:
            nuevo = VOCATIVOS[clave]
            if sigue_oracion and clave in SALUDOS:
                nuevo = SALUDOS[clave]
            elif sigue_oracion:
                nuevo = nuevo[0].lower() + nuevo[1:]
            if nuevo != pieza:
                cambios += 1
            salida.append(nuevo)
        elif clave in SALUDOS:
            nuevo = SALUDOS[clave]
            if not sigue_oracion:
                nuevo = nuevo[0].upper() + nuevo[1:]
            if nuevo != pieza:
                cambios += 1
            salida.append(nuevo)
        else:
            salida.append(pieza)
    # Rearmar respetando los separadores originales
    armado = ""
    for i, p in enumerate(salida):
        if i % 2 == 1:
            sep = p.strip()
            armado += sep + (" " if sep not in ".!" or i < len(salida) - 1 else "")
        else:
            armado += p
    armado = re.sub(r"\s+", " ", armado).strip()
    armado = abrir_signos(armado)
    return (armado, cambios) if cambios else (texto, 0)


_ARRANQUES_VOCATIVO = (
    "señor", "señora", "señores", "señoras", "estimado", "estimada",
    "estimados", "estimadas", "distinguido", "distinguidos", "querido",
    "queridos", "camarada", "camaradas", "colega", "colegas", "amigo",
    "amigos", "compatriotas", "conciudadanos", "ciudadanos", "su excelencia",
    "su santidad", "muchachos", "chicos", "compañeros",
)


def _es_vocativo(trozo: str) -> bool:
    """Dice si el arranque de la oracion es un vocativo (a quien se le habla).

    Hace falta para saber donde poner el signo de apertura: si la oracion
    empieza llamando a alguien, el signo va despues de la coma.
    """
    t = (trozo or "").strip().lower()
    if not t or len(t.split()) > 5:
        return False
    return t.startswith(_ARRANQUES_VOCATIVO)


def abrir_signos(texto: str) -> str:
    """Agrega el signo de apertura que falta en preguntas y exclamaciones.

    En castellano la pregunta y la exclamacion se abren. El traductor nunca
    pone el signo de apertura porque el ingles no lo tiene. Se agrega al
    principio de la oracion, o despues de la ultima coma si la oracion
    arranca con un vocativo ("Colegas, ¿que hacemos?").
    """
    t = texto or ""
    if not t or ("?" not in t and "!" not in t):
        return t
    salida = []
    for o in partir_en_oraciones(t):
        o = o.strip()
        if not o:
            continue
        cierre = o[-1:]
        if cierre in "?!" and ("¿" not in o and "¡" not in o):
            apertura = "¿" if cierre == "?" else "¡"
            # El signo va al principio, salvo que la oracion arranque con un
            # vocativo: ahi va despues de la coma ("Colegas, ¿que hacemos?").
            # Si arranca con otra cosa ("Adios, Anatoly!") va al principio.
            corte = o.find(", ")
            if 0 < corte < len(o) - 3 and _es_vocativo(o[:corte]):
                o = o[:corte + 2] + apertura + o[corte + 2:]
            else:
                o = apertura + o
        salida.append(o)
    return " ".join(salida)


# ---------------------------------------------------------------------------
# 3. Escalera de reintentos: rodear la falla del modelo
# ---------------------------------------------------------------------------

_CUNA_EN = "In addition, "
_CUNA_ES = re.compile(r"^(además|ademas|adicionalmente)\s*,\s*", re.IGNORECASE)


def _igual(a: str, b: str) -> bool:
    return re.sub(r"\s+", " ", (a or "").strip()) == re.sub(r"\s+", " ", (b or "").strip())


_CUNA_SOBREVIVIO = re.compile(r"^\s*in addition\s*,", re.IGNORECASE)


def _sirve(resultado: str, original: str) -> bool:
    """Un intento sirve solo si cambio el texto y el resultado ya no da ingles.

    El segundo control es el que importa: el modelo a veces traduce media
    oracion y deja la otra mitad en ingles. Eso no se acepta como arreglo,
    porque dejaria el texto peor de lo que estaba (mezclado y sin aviso).
    """
    if not resultado or _igual(resultado, original):
        return False
    # Si la cuna en ingles sobrevivio, el motor no tradujo nada.
    if _CUNA_SOBREVIVIO.match(resultado):
        return False
    return not esta_en_ingles(resultado)


def traducir_con_reintentos(texto: str, traducir) -> tuple[str, str]:
    """Traduce un texto ingles rodeando las fallas conocidas de Argos.

    `traducir` es una funcion que recibe un texto en ingles y devuelve el
    castellano (la del motor que este configurado).

    Prueba, en orden:
      1. derecho;
      2. partido por comas y punto y coma, cada parte por separado;
      3. con una cuna adelante ("In addition, "), que despues se saca.

    Devuelve (texto, como) donde `como` es "directo", "clausulas", "cuna" o
    "sin_arreglo".
    """
    t = (texto or "").strip()
    if not t:
        return texto, "sin_arreglo"

    directo = traducir(t)
    if _sirve(directo, t):
        return directo, "directo"

    # Paso 2: cuna adelante. Va antes que partir por comas porque es una
    # sola llamada al traductor y resuelve nueve de cada diez casos.
    primera = t[0].lower() + t[1:] if t[:1].isupper() else t
    con_cuna = traducir(_CUNA_EN + primera)
    if con_cuna and not _igual(con_cuna, _CUNA_EN + primera):
        limpio = _CUNA_ES.sub("", con_cuna.strip())
        if limpio:
            limpio = limpio[0].upper() + limpio[1:] if t[:1].isupper() else limpio
            if _sirve(limpio, t):
                return limpio, "cuna"

    # Paso 3: por clausulas. Cuesta una llamada por coma, asi que va ultimo.
    partes = re.split(r"(?<=[,;]) ", t)
    if len(partes) > 1:
        trad = [traducir(p) for p in partes]
        armado = " ".join(x.strip() for x in trad)
        if all(_sirve(tr, p) for tr, p in zip(trad, partes)) and _sirve(armado, t):
            return armado, "clausulas"

    return t, "sin_arreglo"


# Nombres propios que el motor traduce con minuscula o a medias. Se
# corrigen al final, sobre el castellano, con la palabra entera y
# respetando lo que ya este bien escrito.
NOMBRES_FIJOS = {
    "rusia unida": "Rusia Unida",
    "frente popular": "Frente Popular",
    "duma estatal": "Duma Estatal",
    "consejo de la federacion": "Consejo de la Federación",
    "camara publica": "Cámara Pública",
    "plaza roja": "Plaza Roja",
    "ejercito rojo": "Ejército Rojo",
    "gran guerra patria": "Gran Guerra Patria",
    "guerra patria": "Guerra Patria",
    "circulo polar artico": "Círculo Polar Ártico",
    "extremo oriente": "Extremo Oriente",
    "mar negro": "Mar Negro",
    "mar baltico": "Mar Báltico",
    "mar de azov": "Mar de Azov",
    "estados unidos": "Estados Unidos",
    "naciones unidas": "Naciones Unidas",
    "union sovietica": "Unión Soviética",
    "union europea": "Unión Europea",
    "banco central": "Banco Central",
}

_SIN_TILDE = str.maketrans("áéíóúüñÁÉÍÓÚÜÑ", "aeiouunAEIOUUN")


def _llave(s: str) -> str:
    return s.lower().translate(_SIN_TILDE)


# Las claves se escriben sin tildes, pero el texto puede traerlas ("union
# sovietica" tiene que encontrar "Unión Soviética"), asi que cada vocal del
# patron acepta su forma acentuada.
_CON_TILDE = {"a": "[aá]", "e": "[eé]", "i": "[ií]", "o": "[oó]",
              "u": "[uúü]", "n": "[nñ]"}


def _patron(clave: str) -> str:
    partes = []
    for c in clave:
        if c == " ":
            partes.append(r"\s+")
        else:
            partes.append(_CON_TILDE.get(c, re.escape(c)))
    return "".join(partes)


_NOMBRES_RE = re.compile(
    r"\b(" + "|".join(
        _patron(k) for k in sorted(NOMBRES_FIJOS, key=len, reverse=True)
    ) + r")\b",
    re.IGNORECASE,
)


def arreglar_nombres(texto: str) -> str:
    """Pone en su forma correcta los nombres propios que el motor escribe
    con minuscula ("Rusia unida" -> "Rusia Unida")."""
    if not texto:
        return texto

    def cambiar(m):
        hallado = m.group(0)
        # Si en el texto esta todo en mayusculas es un titulo o un
        # encabezado: se deja como esta, no se le baja la caja.
        if hallado.upper() == hallado:
            return hallado
        return NOMBRES_FIJOS.get(_llave(hallado), hallado)

    return _NOMBRES_RE.sub(cambiar, texto)


def reparar_bloque(texto: str, traducir) -> tuple[str, dict]:
    """Repara un bloque: vocativos primero, despues oracion por oracion.

    Devuelve (texto_nuevo, detalle) con el conteo de lo que se hizo.
    """
    detalle = {"vocativos": 0, "directo": 0, "clausulas": 0, "cuna": 0, "sin_arreglo": 0}
    t = texto or ""

    nuevo, n = traducir_vocativos(t)
    detalle["vocativos"] = n
    t = nuevo

    oraciones = partir_en_oraciones(t)
    salida: list[str] = []
    toco = False
    for o in oraciones:
        if esta_en_ingles(o):
            arreglada, como = traducir_con_reintentos(o, traducir)
            detalle[como] = detalle.get(como, 0) + 1
            if como != "sin_arreglo":
                toco = True
                salida.append(arreglada)
                continue
        salida.append(o)
    if toco:
        t = " ".join(x.strip() for x in salida if x.strip())

    t = arreglar_nombres(t)
    return t, detalle
