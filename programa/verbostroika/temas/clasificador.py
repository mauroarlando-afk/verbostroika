"""Clasificador temático: léxico ponderado sobre el texto original en inglés.

No usa modelos ni servicios: una sola pasada de expresión regular sobre el
texto, suma de pesos y normalización por cada 1000 palabras. Es explicable
(se puede ver qué término disparó cada tema) y corre sobre las 11.000
transcripciones en segundos.
"""

from __future__ import annotations

import re
from functools import lru_cache

from ..texto import contar_palabras

try:
    from .taxonomia import TEMAS, VERSION_TAXONOMIA
except ImportError:  # el léxico todavía no está instalado
    TEMAS = []
    VERSION_TAXONOMIA = "0"

MAXIMO_TEMAS = 4
SIN_TEMA = "sin-clasificar"

# Un tema se asigna solo si pasa las cuatro puertas. Con una sola puerta
# (el puntaje por cada 1000 palabras) un discurso de 6000 palabras que
# menciona Ucrania al pasar quedaba etiquetado como discurso sobre Ucrania,
# y el filtro por tema dejaba de servir.
PESO_MINIMO_ABSOLUTO = 9       # piso para textos cortos
PESO_MINIMO_POR_PALABRA = 250  # +1 de exigencia cada 250 palabras
PESO_MINIMO_TOPE = 30
TERMINOS_DISTINTOS_MINIMOS = 3
PESO_DE_TERMINO_INEQUIVOCO = 9
PROPORCION_DEL_MEJOR = 0.20    # un tema marginal frente al dominante no entra
# Un tema de verdad se repite: cuatro menciones sueltas de palabras comunes
# ("médicos", "maestros") no hacen que el discurso sea sobre salud.
REPETICIONES_MINIMAS = 2


@lru_cache(maxsize=1)
def _motor():
    """Arma el autómata: un regex con todos los términos y el mapa término→temas."""
    mapa: dict[str, list[tuple[str, int]]] = {}
    for tema in TEMAS:
        for termino, peso in tema["terminos"].items():
            mapa.setdefault(termino.lower().strip(), []).append((tema["id"], int(peso)))
    if not mapa:
        return None, {}
    terminos = sorted(mapa, key=len, reverse=True)
    # El posesivo inglés es constante en estos textos ("Ukraine's sovereignty",
    # "the Bolsheviks' efforts"): si no se acepta, se pierde media coincidencia.
    patron = re.compile(
        r"(?<![\w'’])(?:"
        + "|".join(re.escape(t) for t in terminos)
        + r")(?:['’]s?)?(?!\w)",
        re.IGNORECASE,
    )
    return patron, mapa


_POSESIVO = re.compile(r"['’]s?$")


def _normalizar_coincidencia(bruto: str) -> str:
    return _POSESIVO.sub("", bruto.lower())


def _normalizar(texto: str) -> str:
    return re.sub(r"\s+", " ", (texto or "")).lower()


def clasificar(texto: str, palabras: int | None = None) -> dict:
    """Devuelve {'temas': [...], 'tema_principal': str, 'detalle': {...}}."""
    patron, mapa = _motor()
    vacio = {"temas": [], "tema_principal": SIN_TEMA, "detalle": {},
             "version": VERSION_TAXONOMIA}
    if patron is None or not texto:
        return vacio
    plano = _normalizar(texto)
    palabras = palabras or contar_palabras(plano) or 1
    escala = 1000.0 / max(palabras, 120)  # textos muy cortos no se inflan

    bruto: dict[str, float] = {}
    aportes: dict[str, dict[str, int]] = {}
    for coincidencia in patron.finditer(plano):
        termino = _normalizar_coincidencia(coincidencia.group(0))
        for tema_id, peso in mapa.get(termino, ()):
            bruto[tema_id] = bruto.get(tema_id, 0.0) + peso
            aportes.setdefault(tema_id, {})
            aportes[tema_id][termino] = aportes[tema_id].get(termino, 0) + 1

    if not bruto:
        return vacio

    minimo_bruto = min(
        PESO_MINIMO_TOPE,
        max(PESO_MINIMO_ABSOLUTO, PESO_MINIMO_ABSOLUTO + palabras / PESO_MINIMO_POR_PALABRA),
    )

    puntajes = []
    for tema in TEMAS:
        crudo = bruto.get(tema["id"], 0.0)
        if crudo <= 0:
            continue
        pts = crudo * escala
        terminos = aportes.get(tema["id"], {})
        repeticiones = max(terminos.values()) if terminos else 0
        inequivoco_repetido = any(
            veces >= REPETICIONES_MINIMAS
            and _peso_de(tema["id"], term) >= PESO_DE_TERMINO_INEQUIVOCO
            for term, veces in terminos.items()
        )
        puntajes.append(
            {
                "id": tema["id"],
                "p": round(pts, 2),
                "bruto": round(crudo, 1),
                "distintos": len(terminos),
                "_suficiente_variedad": inequivoco_repetido
                or (
                    repeticiones >= REPETICIONES_MINIMAS
                    and len(terminos) >= TERMINOS_DISTINTOS_MINIMOS
                ),
            }
        )
    puntajes.sort(key=lambda t: t["p"], reverse=True)
    mejor_p = puntajes[0]["p"] if puntajes else 0.0

    def pasa(t: dict) -> bool:
        return (
            t["p"] >= _umbral(t["id"])
            and t["bruto"] >= minimo_bruto
            and t["_suficiente_variedad"]
            and (mejor_p <= 0 or t["p"] >= mejor_p * PROPORCION_DEL_MEJOR)
        )

    elegidos = [t for t in puntajes if pasa(t)][:MAXIMO_TEMAS]
    if not elegidos and puntajes:
        # Nada llegó al umbral: si el mejor tema igual tiene presencia real,
        # vale como único tema; si no, queda sin clasificar.
        mejor = puntajes[0]
        if mejor["bruto"] >= minimo_bruto and mejor["_suficiente_variedad"]:
            elegidos = [mejor]
    for t in elegidos:
        t.pop("_suficiente_variedad", None)
    detalle = {
        t["id"]: sorted(
            aportes.get(t["id"], {}).items(), key=lambda kv: kv[1], reverse=True
        )[:8]
        for t in elegidos
    }
    return {
        "temas": elegidos,
        "tema_principal": elegidos[0]["id"] if elegidos else SIN_TEMA,
        "detalle": detalle,
        "version": VERSION_TAXONOMIA,
    }


@lru_cache(maxsize=4096)
def _peso_de(tema_id: str, termino: str) -> int:
    for t in TEMAS:
        if t["id"] == tema_id:
            return int(t["terminos"].get(termino, 0))
    return 0


def _umbral(tema_id: str) -> float:
    for t in TEMAS:
        if t["id"] == tema_id:
            return float(t.get("umbral", 2.5))
    return 2.5


def catalogo() -> list[dict]:
    """Los temas para mostrar en pantalla, sin el léxico."""
    return [
        {
            "id": t["id"],
            "nombre": t["nombre"],
            "descripcion": t.get("descripcion", ""),
            "color": t.get("color", "#D4151E"),
        }
        for t in TEMAS
    ]


def nombre_de(tema_id: str) -> str:
    for t in TEMAS:
        if t["id"] == tema_id:
            return t["nombre"]
    return "Sin tema" if tema_id == SIN_TEMA else tema_id
