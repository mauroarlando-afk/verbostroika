"""Prueba del lector del feed del Kremlin contra una muestra real."""

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from verbostroika.fuentes import kremlin  # noqa: E402
from verbostroika.texto import bloques_a_texto  # noqa: E402

fallas: list[str] = []


def ok(cond, mensaje):
    if not cond:
        fallas.append(mensaje)
        print(f"  FALLA: {mensaje}")
    else:
        print(f"  ok: {mensaje}")


crudo = (RAIZ / "pruebas/muestras/feed_muestra.xml").read_bytes()
entradas = kremlin.entradas_del_feed(crudo)

print("\n== Lectura del feed")
ok(len(entradas) == 3, f"3 entradas leídas (leídas: {len(entradas)})")
ok(entradas[0]["id"] == 81305, "el id sale del enlace")
ok(
    entradas[0]["titulo_en"] == "Press conference following visit to China",
    "título correcto",
)
ok(entradas[1]["publicado"].startswith("2026-11-11"), "fecha de publicación")

print("\n== Conferencia de prensa con varios oradores")
d = kremlin.armar_discurso(entradas[0], tipo="press_conferences")
ok(d["fecha"] == "2026-11-19", f"fecha {d['fecha']}")
ok(d["hora"] == "15:55", f"hora {d['hora']}")
ok(d["es_putin"] is True, "detecta que habla Putin")
ok(d["orador"] == "Vladímir Putin", f"orador principal: {d['orador']}")
ok("static.kremlin.ru" in (d["foto"] or ""), "captura la foto")
clases = [b["clase"] for b in d["bloques"]]
ok("pregunta" in clases, "marca las preguntas de los periodistas")
ok("corte" in clases, "marca el corte ⟨…⟩ del final")
primero = d["bloques"][0]
ok(
    primero["orador"] == "Vladímir Putin" and primero.get("inicio"),
    "primer bloque atribuido a Putin como inicio de turno",
)
ok(
    primero["texto"] == "Good evening.",
    f"saca el rótulo del texto: {primero['texto']!r}",
)
seguidos = [b for b in d["bloques"] if b["texto"].startswith("I suggest we skip")]
ok(
    seguidos and seguidos[0]["orador"] == "Vladímir Putin",
    "el párrafo sin rótulo sigue siendo de Putin",
)
lavrov = [
    b
    for b in d["bloques"]
    if b["orador"] == "Sergei Lavrov" and b["clase"] != "corte"
]
ok(len(lavrov) == 1, f"reconoce a Lavrov como otro orador ({len(lavrov)})")
solo_putin = bloques_a_texto(d["bloques"], orador="Vladímir Putin")
ok(
    "special military operation" not in solo_putin,
    "el texto de Putin no incluye lo que dijo Lavrov",
)
ok("Nobody knows what will happen next" in solo_putin, "sí incluye lo de Putin")
ok(
    "Nikita Korzun" not in solo_putin,
    "el texto de Putin no incluye la pregunta del periodista",
)
ok(d["palabras_putin"] > 0 and d["palabras_putin"] < d["palabras"],
   f"palabras de Putin {d['palabras_putin']} < total {d['palabras']}")
ok(" " not in bloques_a_texto(d["bloques"]), "limpia los espacios duros")

print("\n== Discurso con rótulo partido en dos renglones")
d2 = kremlin.armar_discurso(entradas[1])
ok(d2["bloques"][0]["orador"] == "Vladímir Putin",
   f"rótulo con salto de línea: {d2['bloques'][0].get('orador')!r}")
ok(d2["bloques"][0]["texto"].startswith("Colleagues"),
   f"texto limpio: {d2['bloques'][0]['texto']!r}")

print("\n== Discurso de 2009 sin rótulos (era Medvédev)")
d3 = kremlin.armar_discurso(entradas[2], tipo="speeches")
ok(d3["es_putin"] is False, "no se lo atribuye a Putin")
ok(d3["orador"] == "Dmitri Medvédev", f"orador por mandato: {d3['orador']}")
ok(all(b["orador"] == "Dmitri Medvédev" for b in d3["bloques"]),
   "atribuye todos los párrafos al presidente en ejercicio")

print("\n== Copete y cantidad de páginas")
ok(len(d["copete_en"]) > 30, f"copete util ({len(d['copete_en'])} caracteres)")
ok("Good evening" not in d["copete_en"], "el copete saltea el saludo corto")
m = kremlin.RE_ULTIMA.search(crudo.decode("utf-8"))
ok(m and m.group(1) == "555", "lee la última página del feed")

print("\n== Serializable a JSON")
try:
    json.dumps(d, ensure_ascii=False)
    ok(True, "el discurso se puede guardar como JSON")
except TypeError as e:
    ok(False, f"no serializa: {e}")

print()
if fallas:
    print(f"{len(fallas)} falla(s)")
    raise SystemExit(1)
print("Todo en orden.")
