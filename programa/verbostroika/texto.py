"""Utilidades de texto: bloques, palabras, copetes, recortes."""

from __future__ import annotations

import re
import unicodedata

MARCA_CORTE = "⟨…⟩"


def bloques_a_texto(bloques: list[dict], orador: str | None = None) -> str:
    """Devuelve el texto plano. Si se pasa `orador`, solo sus intervenciones."""
    partes: list[str] = []
    for b in bloques or []:
        if b.get("clase") == "corte":
            continue
        if orador is not None and (b.get("orador") or "") != orador:
            continue
        txt = (b.get("texto") or "").strip()
        if not txt:
            continue
        if b.get("inicio") and b.get("orador") and orador is None:
            partes.append(f"{b['orador']}: {txt}")
        else:
            partes.append(txt)
    return "\n\n".join(partes)


def contar_palabras(texto: str) -> int:
    return len(re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)*", texto or "", re.UNICODE))


def copete(bloques: list[dict], largo: int = 400) -> str:
    """Primeras oraciones útiles, salteando saludos muy cortos."""
    juntado: list[str] = []
    total = 0
    for b in bloques or []:
        if b.get("clase") in ("corte", "pregunta"):
            continue
        t = (b.get("texto") or "").strip()
        if len(t) < 25 and not juntado:
            continue
        juntado.append(t)
        total += len(t)
        if total >= largo:
            break
    salida = " ".join(juntado)
    if len(salida) > largo:
        corte = salida.rfind(" ", 0, largo)
        salida = salida[: corte if corte > largo * 0.6 else largo].rstrip(" ,;:.") + "…"
    return salida


def aplanar(texto: str | None) -> str:
    if not texto:
        return ""
    desarmado = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in desarmado if not unicodedata.combining(c))


def trozos(texto: str, maximo: int = 2800) -> list[str]:
    """Parte un texto largo en trozos que no cortan oraciones."""
    texto = (texto or "").strip()
    if len(texto) <= maximo:
        return [texto] if texto else []
    salida: list[str] = []
    actual = ""
    for parrafo in texto.split("\n\n"):
        if len(parrafo) > maximo:
            oraciones = re.split(r"(?<=[.!?…])\s+", parrafo)
            for o in oraciones:
                if len(actual) + len(o) + 1 > maximo and actual:
                    salida.append(actual.strip())
                    actual = ""
                actual += o + " "
            continue
        if len(actual) + len(parrafo) + 2 > maximo and actual:
            salida.append(actual.strip())
            actual = ""
        actual += parrafo + "\n\n"
    if actual.strip():
        salida.append(actual.strip())
    return salida
