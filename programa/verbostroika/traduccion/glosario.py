"""Glosario político fijo.

Las traducciones automáticas vacilan con el vocabulario del Kremlin: un día
"operación militar especial", al otro "operación especial militar". El glosario
fija cómo se dice cada cosa, se le pasa como instrucción al traductor que lo
acepta y además se aplica al resultado, así el archivo queda consistente y es
buscable por un solo término.
"""

from __future__ import annotations

import re

# Término en inglés -> cómo se dice en español en todo el archivo.
GLOSARIO: dict[str, str] = {
    "special military operation": "operación militar especial",
    "denazification": "desnazificación",
    "demilitarisation": "desmilitarización",
    "demilitarization": "desmilitarización",
    "collective West": "Occidente colectivo",
    "unfriendly states": "Estados hostiles",
    "unfriendly countries": "países hostiles",
    "Russian world": "mundo ruso",
    "Russophobia": "rusofobia",
    "compatriots": "compatriotas",
    "near abroad": "extranjero cercano",
    "Great Patriotic War": "Gran Guerra Patria",
    "Federal Assembly": "Asamblea Federal",
    "Address to the Federal Assembly": "Mensaje a la Asamblea Federal",
    "State Duma": "Duma Estatal",
    "Federation Council": "Consejo de la Federación",
    "Security Council": "Consejo de Seguridad",
    "State Council": "Consejo de Estado",
    "Supreme Commander-in-Chief": "Comandante en Jefe Supremo",
    "Ministry of Defence": "Ministerio de Defensa",
    "Ministry of Foreign Affairs": "Ministerio de Relaciones Exteriores",
    "Presidential Executive Office": "Administración Presidencial",
    "Direct Line": "Línea Directa",
    "Valdai Discussion Club": "Club de Debate Valdái",
    "state-forming people": "pueblo formador del Estado",
    "sovereign democracy": "democracia soberana",
    "multipolar world": "mundo multipolar",
    "rules-based order": "orden basado en reglas",
    "double standards": "doble estándar",
    "colour revolutions": "revoluciones de colores",
    "colour revolution": "revolución de colores",
    "national projects": "proyectos nacionales",
    "executive orders": "decretos presidenciales",
    "import substitution": "sustitución de importaciones",
    "import replacement": "sustitución de importaciones",
    "maternity capital": "capital de maternidad",
    "unified state exam": "examen estatal unificado",
    "peacekeeping operation": "operación de paz",
    "nuclear triad": "tríada nuclear",
    "strategic stability": "estabilidad estratégica",
    "strategic deterrence": "disuasión estratégica",
    "tactical nuclear weapons": "armas nucleares tácticas",
    "New START": "Nuevo START",
    "Minsk agreements": "Acuerdos de Minsk",
    "Nord Stream": "Nord Stream",
    "Donbass": "Donbás",
    "Novorossiya": "Novorrosia",
    "Zaporozhye": "Zaporiyia",
    "Kherson": "Jersón",
    "Kiev": "Kiev",
    "Kyiv": "Kiev",
    "Crimea": "Crimea",
    "Sevastopol": "Sebastopol",
    "Chechnya": "Chechenia",
    "Beslan": "Beslán",
    "Belarus": "Bielorrusia",
    "Kazakhstan": "Kazajistán",
    "Kyrgyzstan": "Kirguistán",
    "Tajikistan": "Tayikistán",
    "Uzbekistan": "Uzbekistán",
    "Azerbaijan": "Azerbaiyán",
    "Abkhazia": "Abjasia",
    "South Ossetia": "Osetia del Sur",
    "Eurasian Economic Union": "Unión Económica Euroasiática",
    "Collective Security Treaty Organisation": (
        "Organización del Tratado de Seguridad Colectiva"
    ),
    "Shanghai Cooperation Organisation": "Organización de Cooperación de Shanghái",
    "Commonwealth of Independent States": "Comunidad de Estados Independientes",
    "Russian Orthodox Church": "Iglesia Ortodoxa Rusa",
    "traditional values": "valores tradicionales",
    "spiritual and moral values": "valores espirituales y morales",
    "foreign agents": "agentes extranjeros",
    "sovereignty": "soberanía",
}

# Correcciones que se aplican al español ya traducido: variantes que quedan mal
# y se llevan a la forma del glosario.
_ARREGLOS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\boperaci[oó]n especial militar\b", re.I), "operación militar especial"),
    (re.compile(r"\bmundo multi[\s-]?polar\b", re.I), "mundo multipolar"),
    (re.compile(r"\bGuerra Patria Grande\b", re.I), "Gran Guerra Patria"),
    (re.compile(r"\bGran Guerra Pat[rí]otica\b", re.I), "Gran Guerra Patria"),
    (re.compile(r"\bDuma del Estado\b", re.I), "Duma Estatal"),
    (re.compile(r"\bDonbas{1,2}\b", re.I), "Donbás"),
    (re.compile(r"\bKy[ií]v\b", re.I), "Kiev"),
    (re.compile(r"\bZaporiz?h?ia\b", re.I), "Zaporiyia"),
    (re.compile(r"\bZaporoz?h?ye\b", re.I), "Zaporiyia"),
    (re.compile(r"\bBelar[uú]s\b", re.I), "Bielorrusia"),
    (re.compile(r"\bKazaj?st[aá]n\b", re.I), "Kazajistán"),
    (re.compile(r"\bOccidente colectivo\b"), "Occidente colectivo"),
    (re.compile(r"\brusof[oó]bia\b", re.I), "rusofobia"),
    (re.compile(r"\s+([,.;:!?])"), r"\1"),
    (re.compile(r"[ \t]{2,}"), " "),
]


def aplicar(texto: str) -> str:
    """Normaliza el español traducido según el glosario."""
    if not texto:
        return texto
    for patron, reemplazo in _ARREGLOS:
        texto = patron.sub(reemplazo, texto)
    return texto


def instruccion() -> str:
    """El glosario como instrucción para los traductores que la aceptan."""
    pares = "\n".join(f"- {en} = {es}" for en, es in GLOSARIO.items())
    return (
        "Usá obligatoriamente estas equivalencias, sin excepción:\n" + pares
    )
