"""Arma datos/muestra.json: una copia chica del archivo para ver la app sin
el programa local corriendo (y para abrirla desde el celular).

Usa la muestra del feed y los fragmentos reales guardados en pruebas/muestras.
Las traducciones al español que incluye son de los dos textos cortos y están
hechas a mano: no hay texto inventado ni relleno.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from verbostroika import archivo, config  # noqa: E402
from verbostroika.fuentes import kremlin  # noqa: E402
from verbostroika.temas import clasificador  # noqa: E402
from verbostroika.texto import contar_palabras, copete  # noqa: E402

# Traducciones hechas a mano de los dos textos cortos de la muestra.
TRADUCCIONES = {
    81239: {
        "titulo": "Palabras de apertura del Presidente en la reunión restringida "
                  "del Consejo de Seguridad Colectiva de la OTSC",
        "parrafos": [
            "Colegas, amigos,",
            "Me da mucho gusto darles la bienvenida a todos a Moscú.",
            "Comenzamos la reunión del Consejo de Seguridad Colectiva de la "
            "Organización del Tratado de Seguridad Colectiva en formato "
            "restringido. Como país que ejerce actualmente la presidencia de la "
            "OTSC, Rusia preparó para este encuentro una agenda acordada con "
            "todos los Estados miembros.",
            "Primero, quisiera darle la palabra al Secretario General de la "
            "OTSC, el señor Masadykov.",
        ],
    },
    81305: {
        "titulo": "Conferencia de prensa tras la visita a China",
        "parrafos": [
            "Buenas noches.",
            "Propongo saltear las palabras de apertura e ir directamente a sus "
            "preguntas. Adelante.",
            "Buenas noches, señor Presidente.",
            "Nikita Korzun, NTV.",
            "Su reunión trilateral con Xi Jinping y Donald Trump parece "
            "absolutamente histórica. Pero, ¿le parece que fue histórica en lo "
            "esencial? ¿Qué conversaron y qué va a pasar ahora?",
            "Gracias.",
            "Nadie sabe qué va a pasar después. Eso solo lo sabe Dios.",
            "De todos modos, me gustaría mucho que tuviera continuidad, aunque "
            "más no sea porque, al contrastar posiciones, en varios temas clave "
            "llegamos, si no a un acuerdo, sí a un entendimiento mutuo.",
            "Permítanme agregar un punto sobre la operación militar especial y "
            "el Donbás.",
        ],
    },
}

LUGARES = {81305: "Shenzhen", 81239: "Moscú", 73585: "Moscú, Gostiny Dvor"}
TIPOS = {
    81305: "press_conferences", 81239: "statements", 5675: "speeches",
    66181: "articles", 63527: "articles", 73585: "messages", 1968: "messages",
}


def bloques_desde_texto(texto: str, orador: str) -> list[dict]:
    """Parte un texto corrido en párrafos de 3 a 4 oraciones."""
    oraciones = re.split(r"(?<=[.!?])\s+", texto.strip())
    bloques, actual = [], []
    for o in oraciones:
        actual.append(o)
        if len(actual) >= 4 or len(" ".join(actual)) > 760:
            bloques.append(" ".join(actual))
            actual = []
    if actual:
        bloques.append(" ".join(actual))
    return [
        {"clase": "parrafo", "texto": t, "orador": orador,
         **({"inicio": True} if i == 0 else {})}
        for i, t in enumerate(bloques)
    ]


def main() -> int:
    discursos: list[dict] = []

    crudo = (RAIZ / "pruebas/muestras/feed_muestra.xml").read_bytes()
    for entrada in kremlin.entradas_del_feed(crudo):
        d = archivo.clasificar_discurso(
            kremlin.armar_discurso(entrada, tipo=TIPOS.get(entrada["id"]))
        )
        d["lugar"] = LUGARES.get(d["id"])
        discursos.append(d)

    reales = json.loads(
        (RAIZ / "pruebas/muestras/textos_reales.json").read_text("utf-8")
    )
    for r in reales:
        orador = "Dmitri Medvédev" if r["id"] == 1968 else "Vladímir Putin"
        bloques = bloques_desde_texto(r["texto"], orador)
        d = {
            "id": r["id"],
            "url": f"http://en.kremlin.ru/events/president/transcripts/{r['id']}",
            "titulo_en": r["titulo"],
            "fecha": r["fecha"],
            "hora": None,
            "lugar": LUGARES.get(r["id"]),
            "tipo": TIPOS.get(r["id"]),
            "orador": orador,
            "es_putin": orador == "Vladímir Putin",
            "bloques": bloques,
            "copete_en": copete(bloques),
            "palabras": contar_palabras(r["texto"]),
            "palabras_putin": contar_palabras(r["texto"]) if orador.startswith("Vlad") else 0,
            "nota": "Fragmento del documento completo, tomado por posición.",
        }
        discursos.append(archivo.clasificar_discurso(d))

    # traducciones hechas a mano
    for d in discursos:
        t = TRADUCCIONES.get(d["id"])
        if not t:
            continue
        indices = [
            i for i, b in enumerate(d["bloques"])
            if b.get("clase") != "corte" and (b.get("texto") or "").strip()
        ]
        if len(indices) != len(t["parrafos"]):
            print(f"  ! {d['id']}: {len(indices)} párrafos y "
                  f"{len(t['parrafos'])} traducidos; no se traduce")
            continue
        bloques_es = [dict(b) for b in d["bloques"]]
        for i, texto in zip(indices, t["parrafos"]):
            bloques_es[i]["texto"] = texto
        d["bloques_es"] = bloques_es
        d["titulo_es"] = t["titulo"]
        d["copete_es"] = copete(bloques_es)
        d["motor_es"] = "traducción a mano"

    discursos.sort(key=lambda d: d["fecha"], reverse=True)
    for d in discursos:
        d["tipo_nombre"] = config.SUBSECCIONES.get(d.get("tipo") or "", "")
        d["atribucion"] = config.ATRIBUCION
        d["temas_detalle"] = [
            {**t, "nombre": clasificador.nombre_de(t["id"])} for t in d["temas"]
        ]

    cuenta: dict[str, int] = {}
    for d in discursos:
        for t in d["temas"]:
            cuenta[t["id"]] = cuenta.get(t["id"], 0) + 1
    temas = clasificador.catalogo()
    for t in temas:
        t["cantidad"] = cuenta.get(t["id"], 0)
    temas.sort(key=lambda t: t["cantidad"], reverse=True)

    anios: dict[str, int] = {}
    tipos: dict[str, int] = {}
    for d in discursos:
        if not d["es_putin"]:
            continue
        anios[d["fecha"][:4]] = anios.get(d["fecha"][:4], 0) + 1
        if d.get("tipo"):
            tipos[d["tipo"]] = tipos.get(d["tipo"], 0) + 1

    datos = {
        "es_muestra": True,
        "estado": {
            "total": len(discursos),
            "de_putin": sum(1 for d in discursos if d["es_putin"]),
            "traducidos": sum(1 for d in discursos if d.get("bloques_es")),
            "nuevos": 0,
            "desde": min(d["fecha"] for d in discursos),
            "hasta": max(d["fecha"] for d in discursos),
            "palabras": sum(d["palabras"] for d in discursos),
            "atribucion": config.ATRIBUCION,
        },
        "temas": temas,
        "facetas": {
            "anios": [{"anio": a, "n": n} for a, n in
                      sorted(anios.items(), reverse=True)],
            "tipos": [{"id": k, "nombre": config.SUBSECCIONES.get(k, k), "cantidad": v}
                      for k, v in sorted(tipos.items(), key=lambda kv: -kv[1])],
        },
        "discursos": discursos,
    }

    destino = RAIZ / "web" / "datos" / "muestra.json"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(datos, ensure_ascii=False), "utf-8")
    print(f"Escrito {destino} ({destino.stat().st_size // 1024} KB, "
          f"{len(discursos)} discursos, "
          f"{datos['estado']['traducidos']} traducidos)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
