"""Los lugares del Kremlin, en español.

El sitio publica el lugar de cada acto como una frase corta y muy repetida:
«The Kremlin, Moscow», «Novo-Ogaryovo, Moscow Region», «St Petersburg». Son
pocas formas distintas y vuelven miles de veces, así que se traducen por
tabla y no con un traductor automático: una tabla no se equivoca dos veces
igual, y acá «Moscow Region» tiene que decir siempre lo mismo para que el
filtro por lugar sirva de algo.

Lo que no está en la tabla se deja como vino. Preferimos un lugar en inglés
antes que uno inventado.
"""

from __future__ import annotations

import re

# Partes sueltas, de la más larga a la más corta: se reemplazan en ese orden
# para que «Moscow Region» no se coma el «Moscow» de adentro.
PARTES: dict[str, str] = {
    "Moscow Region": "Región de Moscú",
    "Moscow Kremlin": "Kremlin de Moscú",
    "The Kremlin": "El Kremlin",
    "Kremlin": "Kremlin",
    "Novo-Ogaryovo": "Novo-Ogariovo",
    "Zavidovo": "Zavídovo",
    "Sochi": "Sochi",
    "St Petersburg": "San Petersburgo",
    "Saint Petersburg": "San Petersburgo",
    "Petersburg": "Petersburgo",
    "Moscow": "Moscú",
    "Vladivostok": "Vladivostok",
    "Kazan": "Kazán",
    "Yekaterinburg": "Ekaterimburgo",
    "Nizhny Novgorod": "Nizhni Nóvgorod",
    "Crimea": "Crimea",
    "Sevastopol": "Sebastopol",
    "Astrakhan": "Astracán",
    "Arkhangelsk": "Arjánguelsk",
    "Murmansk": "Múrmansk",
    "Rostov-on-Don": "Rostov del Don",
    "Volgograd": "Volgogrado",
    "Khabarovsk": "Jabárovsk",
    "Novosibirsk": "Novosibirsk",
    "Krasnoyarsk": "Krasnoyarsk",
    "Tula": "Tula",
    "Tver Region": "Región de Tver",
    "Leningrad Region": "Región de Leningrado",
    "Kaliningrad": "Kaliningrado",
    "Belarus": "Bielorrusia",
    "Minsk": "Minsk",
    "Beijing": "Pekín",
    "Shanghai": "Shanghái",
    "Shenzhen": "Shenzhen",
    "New Delhi": "Nueva Delhi",
    "Tehran": "Teherán",
    "Ankara": "Ankara",
    "Istanbul": "Estambul",
    "Geneva": "Ginebra",
    "Vienna": "Viena",
    "Paris": "París",
    "Brussels": "Bruselas",
    "Helsinki": "Helsinki",
    "Hanoi": "Hanói",
    "Pyongyang": "Pionyang",
    "Astana": "Astaná",
    "Nur-Sultan": "Nur-Sultán",
    "Tashkent": "Tashkent",
    "Baku": "Bakú",
    "Yerevan": "Ereván",
    "Tbilisi": "Tiflis",
    "Kiev": "Kiev",
    "Kyiv": "Kiev",
    "Riyadh": "Riad",
    "Abu Dhabi": "Abu Dabi",
    "Cairo": "El Cairo",
    "Johannesburg": "Johannesburgo",
    "Brasilia": "Brasilia",
    "Havana": "La Habana",
    "Mexico City": "Ciudad de México",
    "Washington": "Washington",
    "New York": "Nueva York",
    "London": "Londres",
    "Rome": "Roma",
    "Berlin": "Berlín",
    "Madrid": "Madrid",
    "Lisbon": "Lisboa",
    "Athens": "Atenas",
    "Warsaw": "Varsovia",
    "Prague": "Praga",
    "Budapest": "Budapest",
    "Bucharest": "Bucarest",
    "Belgrade": "Belgrado",
    "Seoul": "Seúl",
    "Tokyo": "Tokio",
    "Singapore": "Singapur",
    "Bangkok": "Bangkok",
    "Jakarta": "Yakarta",
    "Manila": "Manila",
}

_ORDEN = sorted(PARTES, key=len, reverse=True)
_BUSCA = re.compile("|".join(re.escape(p) for p in _ORDEN))


def traducir(lugar: str | None) -> str:
    """Pasa un lugar del Kremlin al español. Lo que no conoce, lo deja."""
    if not lugar:
        return ""
    return _BUSCA.sub(lambda m: PARTES[m.group(0)], lugar.strip())
