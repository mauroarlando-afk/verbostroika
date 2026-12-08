#!/usr/bin/env python3
"""Prueba de integridad de la taxonomía temática de VERBOSTROIKA.

Sin dependencias externas: sólo biblioteca estándar.

Uso:
    python3 pruebas/prueba_taxonomia.py
"""

import importlib.util
import os
import re
import string
import sys
from collections import defaultdict

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUTA_TAXONOMIA = os.path.join(RAIZ, "verbostroika", "temas", "taxonomia.py")

MIN_TERMINOS = 60
MAX_TERMINOS = 130
PESO_MIN = 1
PESO_MAX = 10

# Un término con peso >= PESO_AMBIGUO que aparece en >= TEMAS_AMBIGUO temas
# distintos es demasiado ambiguo para clasificar: la prueba falla.
PESO_AMBIGUO = 5
TEMAS_AMBIGUO = 4

RE_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")
RE_ID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ASCII_PERMITIDO = set(string.ascii_lowercase + string.digits + "-")

errores = []
avisos = []


def falla(mensaje):
    errores.append(mensaje)


def avisa(mensaje):
    avisos.append(mensaje)


def cargar_taxonomia(ruta):
    if not os.path.isfile(ruta):
        print("ERROR: no encuentro el archivo de taxonomía en %s" % ruta)
        raise SystemExit(1)
    spec = importlib.util.spec_from_file_location("taxonomia_verbostroika", ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def verificar_estructura(modulo):
    if not hasattr(modulo, "VERSION_TAXONOMIA"):
        falla("falta VERSION_TAXONOMIA")
    elif not isinstance(modulo.VERSION_TAXONOMIA, str) or not modulo.VERSION_TAXONOMIA.strip():
        falla("VERSION_TAXONOMIA debe ser una cadena no vacía")

    if not hasattr(modulo, "TEMAS"):
        print("ERROR: el archivo no define TEMAS")
        raise SystemExit(1)
    if not isinstance(modulo.TEMAS, list) or not modulo.TEMAS:
        print("ERROR: TEMAS debe ser una lista no vacía")
        raise SystemExit(1)

    publicos = [
        n for n in dir(modulo)
        if not n.startswith("__") and n not in ("VERSION_TAXONOMIA", "TEMAS")
    ]
    if publicos:
        falla(
            "el archivo sólo debe definir VERSION_TAXONOMIA y TEMAS; "
            "sobran: %s" % ", ".join(sorted(publicos))
        )


def verificar_temas(temas):
    vistos_id = {}
    vistos_nombre = {}
    claves_esperadas = {"id", "nombre", "descripcion", "color", "umbral", "terminos"}

    for posicion, tema in enumerate(temas):
        etiqueta = "tema #%d" % (posicion + 1)
        if not isinstance(tema, dict):
            falla("%s: no es un diccionario" % etiqueta)
            continue

        faltantes = claves_esperadas - set(tema)
        if faltantes:
            falla("%s: faltan las claves %s" % (etiqueta, ", ".join(sorted(faltantes))))
        sobrantes = set(tema) - claves_esperadas
        if sobrantes:
            falla("%s: claves de más %s" % (etiqueta, ", ".join(sorted(sobrantes))))

        ident = tema.get("id")
        etiqueta = "tema '%s'" % ident if isinstance(ident, str) else etiqueta

        # --- id ---
        if not isinstance(ident, str) or not ident:
            falla("%s: el id debe ser una cadena no vacía" % etiqueta)
        else:
            if ident != ident.lower():
                falla("%s: el id debe estar en minúsculas" % etiqueta)
            if not ident.isascii():
                falla("%s: el id debe ser ascii puro (sin tildes ni ñ)" % etiqueta)
            if set(ident) - ASCII_PERMITIDO:
                falla(
                    "%s: el id sólo admite letras minúsculas, dígitos y guiones" % etiqueta
                )
            elif not RE_ID.match(ident):
                falla("%s: el id tiene guiones mal ubicados" % etiqueta)
            if ident in vistos_id:
                falla(
                    "%s: id duplicado (ya usado en la posición %d)"
                    % (etiqueta, vistos_id[ident] + 1)
                )
            else:
                vistos_id[ident] = posicion

        # --- nombre ---
        nombre = tema.get("nombre")
        if not isinstance(nombre, str) or not nombre.strip():
            falla("%s: el nombre debe ser una cadena no vacía" % etiqueta)
        else:
            if nombre in vistos_nombre:
                falla("%s: nombre duplicado ('%s')" % (etiqueta, nombre))
            vistos_nombre[nombre] = posicion
            if len(nombre) > 70:
                avisa("%s: el nombre es muy largo (%d caracteres)" % (etiqueta, len(nombre)))

        # --- descripcion ---
        descripcion = tema.get("descripcion")
        if not isinstance(descripcion, str) or not descripcion.strip():
            falla("%s: la descripción debe ser una cadena no vacía" % etiqueta)
        elif len(descripcion.strip()) < 20:
            falla("%s: la descripción es demasiado corta" % etiqueta)

        # --- color ---
        color = tema.get("color")
        if not isinstance(color, str) or not RE_COLOR.match(color or ""):
            falla("%s: el color debe ser hex de 6 dígitos tipo #RRGGBB (es %r)" % (etiqueta, color))

        # --- umbral ---
        umbral = tema.get("umbral")
        if isinstance(umbral, bool) or not isinstance(umbral, (int, float)):
            falla("%s: el umbral debe ser numérico (es %r)" % (etiqueta, umbral))
        elif not umbral > 0:
            falla("%s: el umbral debe ser mayor que 0 (es %r)" % (etiqueta, umbral))

        # --- terminos ---
        terminos = tema.get("terminos")
        if not isinstance(terminos, dict):
            falla("%s: 'terminos' debe ser un diccionario" % etiqueta)
            continue

        cantidad = len(terminos)
        if cantidad < MIN_TERMINOS or cantidad > MAX_TERMINOS:
            falla(
                "%s: tiene %d términos, deben ser entre %d y %d"
                % (etiqueta, cantidad, MIN_TERMINOS, MAX_TERMINOS)
            )

        normalizados = defaultdict(list)
        for termino, peso in terminos.items():
            if not isinstance(termino, str):
                falla("%s: hay un término que no es cadena (%r)" % (etiqueta, termino))
                continue
            if not termino.strip():
                falla("%s: hay un término vacío o sólo con espacios" % etiqueta)
                continue
            if termino != termino.strip():
                falla("%s: el término %r tiene espacios al principio o al final" % (etiqueta, termino))
            if termino != termino.lower():
                falla("%s: el término %r debe estar en minúsculas" % (etiqueta, termino))
            if "  " in termino:
                falla("%s: el término %r tiene espacios dobles" % (etiqueta, termino))
            normalizados[" ".join(termino.lower().split())].append(termino)

            if isinstance(peso, bool) or not isinstance(peso, int):
                falla(
                    "%s: el peso de %r debe ser un entero (es %r)" % (etiqueta, termino, peso)
                )
            elif peso < PESO_MIN or peso > PESO_MAX:
                falla(
                    "%s: el peso de %r es %d, debe estar entre %d y %d"
                    % (etiqueta, termino, peso, PESO_MIN, PESO_MAX)
                )

        for clave, variantes in normalizados.items():
            if len(variantes) > 1:
                falla(
                    "%s: término duplicado dentro del mismo tema -> %s"
                    % (etiqueta, ", ".join(repr(v) for v in variantes))
                )

    return vistos_id


def verificar_ambiguedad(temas):
    """Términos fuertes (peso >= 5) compartidos por demasiados temas."""
    reparto = defaultdict(list)
    for tema in temas:
        terminos = tema.get("terminos")
        if not isinstance(terminos, dict):
            continue
        for termino, peso in terminos.items():
            if isinstance(peso, int) and not isinstance(peso, bool) and peso >= PESO_AMBIGUO:
                reparto[termino].append((tema.get("id"), peso))

    ambiguos = {t: v for t, v in reparto.items() if len(v) >= TEMAS_AMBIGUO}
    if ambiguos:
        for termino in sorted(ambiguos):
            detalle = ", ".join(
                "%s=%d" % (ident, peso) for ident, peso in sorted(ambiguos[termino])
            )
            falla(
                "término ambiguo: %r con peso >= %d en %d temas (%s)"
                % (termino, PESO_AMBIGUO, len(ambiguos[termino]), detalle)
            )
    return ambiguos


def informe_solapamientos(temas):
    """Términos fuertes compartidos por 2 o 3 temas: no fallan, se informan."""
    reparto = defaultdict(list)
    for tema in temas:
        terminos = tema.get("terminos")
        if not isinstance(terminos, dict):
            continue
        for termino, peso in terminos.items():
            if isinstance(peso, int) and not isinstance(peso, bool) and peso >= PESO_AMBIGUO:
                reparto[termino].append((tema.get("id"), peso))
    return {t: v for t, v in reparto.items() if 2 <= len(v) < TEMAS_AMBIGUO}


def resumen(temas):
    print("Resumen por tema")
    print("-" * 78)
    print("%-24s %8s %8s %6s %6s %8s" % ("id", "términos", "promedio", "máx", "mín", "umbral"))
    print("-" * 78)
    total = 0
    for tema in temas:
        terminos = tema.get("terminos") or {}
        pesos = [p for p in terminos.values() if isinstance(p, int) and not isinstance(p, bool)]
        total += len(terminos)
        promedio = (sum(pesos) / len(pesos)) if pesos else 0.0
        print(
            "%-24s %8d %8.2f %6s %6s %8s"
            % (
                tema.get("id"),
                len(terminos),
                promedio,
                max(pesos) if pesos else "-",
                min(pesos) if pesos else "-",
                tema.get("umbral"),
            )
        )
    print("-" * 78)
    print("%-24s %8d" % ("TOTAL", total))
    print()


def main():
    print("VERBOSTROIKA — prueba de la taxonomía temática")
    print("Archivo: %s" % RUTA_TAXONOMIA)
    print()

    modulo = cargar_taxonomia(RUTA_TAXONOMIA)
    verificar_estructura(modulo)
    temas = modulo.TEMAS

    print("Versión de la taxonomía: %s" % getattr(modulo, "VERSION_TAXONOMIA", "?"))
    print("Cantidad de temas: %d" % len(temas))
    print()

    verificar_temas(temas)
    verificar_ambiguedad(temas)

    resumen(temas)

    solapados = informe_solapamientos(temas)
    print("Solapamientos tolerados (peso >= %d en 2 o 3 temas): %d" % (PESO_AMBIGUO, len(solapados)))
    for termino in sorted(solapados):
        detalle = ", ".join("%s=%d" % (i, p) for i, p in sorted(solapados[termino]))
        print("  %-44s %s" % (termino, detalle))
    print()

    if avisos:
        print("Avisos (no hacen fallar la prueba): %d" % len(avisos))
        for aviso in avisos:
            print("  - %s" % aviso)
        print()

    if errores:
        print("FALLÓ la prueba: %d problema(s)" % len(errores))
        for error in errores:
            print("  - %s" % error)
        raise SystemExit(1)

    print("Todo en orden: la taxonomía pasó todas las verificaciones.")


if __name__ == "__main__":
    main()
