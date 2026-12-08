"""Prueba del clasificador temático contra fragmentos de discursos reales.

Los fragmentos salen de kremlin.ru y se tomaron por posición (principio, medio
y final), no elegidos por tema, para que la prueba no se autoconfirme. Son
fragmentos, no los documentos completos: por eso el Mensaje de 2024 solo
muestra el tramo industrial y no recibe el tema de política interna, que sí
aparecería en el texto entero. Eso está declarado como límite, no corregido
bajando las exigencias del clasificador.
"""

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from verbostroika.temas import clasificador as C  # noqa: E402
from verbostroika.texto import contar_palabras  # noqa: E402

fallas: list[str] = []


def ok(cond, mensaje):
    print(("  ok: " if cond else "  FALLA: ") + mensaje)
    if not cond:
        fallas.append(mensaje)


print("== Léxico cargado")
ok(len(C.TEMAS) == 18, f"18 temas ({len(C.TEMAS)})")
ok(
    sum(len(t["terminos"]) for t in C.TEMAS) > 1500,
    f"{sum(len(t['terminos']) for t in C.TEMAS)} términos",
)

print("\n== Posesivos del inglés (se perdía media coincidencia)")
patron, mapa = C._motor()
for crudo, esperado in (
    ("Ukraine's sovereignty", "ukraine"),
    ("the Bolsheviks’ decision", "bolsheviks"),
    ("NATO's expansion", "nato"),
    ("Donbass' people", "donbass"),
):
    hallados = [
        C._normalizar_coincidencia(m.group(0)) for m in patron.finditer(crudo.lower())
    ]
    ok(esperado in hallados, f"{crudo!r} → {esperado} (halló {hallados})")
ok(
    [C._normalizar_coincidencia(m.group(0)) for m in patron.finditer("ukrainians")]
    != ["ukraine"],
    "no confunde 'ukrainians' con 'ukraine'",
)

print("\n== Textos sin contenido temático")
neutro = (
    "Good afternoon, colleagues. I am glad to see you all here today. "
    "Let us begin our work. Please, go ahead, I am listening. Thank you. "
) * 12
ok(C.clasificar(neutro)["tema_principal"] == C.SIN_TEMA,
   "un texto de cortesía queda sin clasificar")

print("\n== Una mención al pasar no define el tema")
largo = (
    "We discussed the budget, the regional development programmes, the work "
    "of the ministries and the quality of public services for our citizens. "
) * 60 + " I also mentioned Ukraine once. "
r = C.clasificar(largo)
ok(
    not any(t["id"] == "ucrania" for t in r["temas"]),
    f"no etiqueta Ucrania por una mención en un texto largo "
    f"({[t['id'] for t in r['temas']]})",
)

print("\n== Fragmentos reales")
docs = json.loads((RAIZ / "pruebas/muestras/textos_reales.json").read_text("utf-8"))
conocidos = {t["id"] for t in C.TEMAS}
for d in docs:
    pal = contar_palabras(d["texto"])
    r = C.clasificar(d["texto"], pal)
    asignados = [t["id"] for t in r["temas"]]
    print(f"\n  [{d['fecha']}] {d['titulo'][:56]}")
    print(f"     asignado: {', '.join(asignados) or 'sin tema'}")
    ok(all(a in conocidos for a in asignados), "todos los temas existen")
    ok(len(asignados) <= C.MAXIMO_TEMAS, f"como máximo {C.MAXIMO_TEMAS} temas")
    if d["id"] == 66181:
        ok("ucrania" in asignados, "la unidad histórica trata de Ucrania")
        ok("idea-rusa" in asignados, "…y de la idea rusa")
        ok("historia-memoria" in asignados, "…y de historia y memoria")
    if d["id"] == 63527:
        ok(r["tema_principal"] == "historia-memoria",
           f"el aniversario de la Victoria es historia y memoria "
           f"({r['tema_principal']})")
    if d["id"] == 1968:
        ok(r["tema_principal"] == "politica-interna",
           f"el Mensaje de 2008 es política interna ({r['tema_principal']})")
    if d["id"] == 73585:
        ok("economia-sanciones" in asignados,
           "el tramo industrial del Mensaje de 2024 es economía")

print("\n== El detalle explica por qué")
r = C.clasificar(docs[0]["texto"])
ok(bool(r["detalle"]), "devuelve qué términos dispararon cada tema")
ok(
    all(isinstance(v, list) for v in r["detalle"].values()),
    "el detalle viene como lista de (término, veces)",
)

print()
if fallas:
    print(f"{len(fallas)} falla(s)")
    raise SystemExit(1)
print("Todo en orden.")
