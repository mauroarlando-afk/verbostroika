"""Arma el sitio estático que se instala en el celular.

Genera una copia de la app que no necesita el programa corriendo: un índice
con los datos de todos los discursos y un archivo por discurso con el texto,
que el celular baja solo cuando abrís ese discurso. Pensado para publicarlo
en GitHub Pages, que da dirección con candado (https) y permite instalarlo
como aplicación.
"""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from . import config
from .db import Base
from .temas import clasificador
from .texto import copete

ARCHIVOS_APP = [
    "index.html", "estilo.css", "app.js", "pdf.js", "intro.js",
    "manifest.webmanifest", "sw.js",
]
CARPETAS_APP = ["iconos", "tipografias"]


def _entrada_de_indice(fila) -> dict:
    temas = json.loads(fila["temas"] or "[]")
    return {
        "id": fila["id"],
        "f": fila["fecha"],
        "h": fila["hora"] or "",
        "t": fila["titulo_es"] or fila["titulo_en"],
        "te": fila["titulo_en"] if fila["titulo_es"] else "",
        "l": fila["lugar"] or "",
        "k": fila["tipo"] or "",
        "o": fila["orador"] or "",
        "p": fila["palabras"],
        "m": [t["id"] for t in temas],
        "c": fila["copete_es"] or fila["copete_en"] or "",
        "es": 1 if fila["traducido"] else 0,
    }


def exportar(destino: Path, avisar=None, solo_putin: bool = True,
             desde_anio: str = "") -> dict:
    destino = Path(destino)
    (destino / "datos" / "d").mkdir(parents=True, exist_ok=True)

    for nombre in ARCHIVOS_APP:
        origen = config.CARPETA_WEB / nombre
        if origen.exists():
            shutil.copy2(origen, destino / nombre)
    for carpeta in CARPETAS_APP:
        origen = config.CARPETA_WEB / carpeta
        if origen.exists():
            shutil.copytree(origen, destino / carpeta, dirs_exist_ok=True)

    donde = ["1=1"]
    args: list = []
    if solo_putin:
        donde.append("es_putin=1")
    if desde_anio:
        donde.append("substr(fecha,1,4)>=?")
        args.append(str(desde_anio))
    sql_donde = " AND ".join(donde)

    indice: list[dict] = []
    meses: dict[str, dict] = {}
    escritos = 0
    with Base() as bd:
        filas = bd.con.execute(
            f"SELECT id, fecha, hora, titulo_en, titulo_es, lugar, tipo, orador,"
            f" palabras, temas, copete_en, copete_es,"
            f" CASE WHEN bloques_es IS NOT NULL AND length(bloques_es)>2"
            f"      THEN 1 ELSE 0 END AS traducido"
            f" FROM discursos WHERE {sql_donde} ORDER BY fecha DESC, id DESC",
            args,
        ).fetchall()
        for n, fila in enumerate(filas, 1):
            indice.append(_entrada_de_indice(fila))
            completo = bd.con.execute(
                "SELECT url, titulo_en, titulo_es, fecha, hora, lugar, tipo,"
                " orador, palabras, temas, bloques, bloques_es, motor_es"
                " FROM discursos WHERE id=?",
                (fila["id"],),
            ).fetchone()
            bloques_es = json.loads(completo["bloques_es"] or "[]")
            bloques = bloques_es or json.loads(completo["bloques"] or "[]")
            # En la copia publicada no viaja el inglés si ya hay español:
            # esta copia es el archivo en español, y el original está a un
            # toque en kremlin.ru. Mandar los dos duplica lo que baja el
            # teléfono para abrir un discurso.
            temas = json.loads(completo["temas"] or "[]")
            documento = {
                "id": fila["id"],
                "url": completo["url"],
                "titulo_en": completo["titulo_en"],
                "titulo_es": completo["titulo_es"],
                "fecha": completo["fecha"],
                "hora": completo["hora"],
                "lugar": completo["lugar"],
                "tipo": completo["tipo"],
                "tipo_nombre": config.SUBSECCIONES.get(completo["tipo"] or "", ""),
                "orador": completo["orador"],
                "palabras": completo["palabras"],
                "temas": temas,
                "temas_detalle": [
                    {**t, "nombre": clasificador.nombre_de(t["id"])} for t in temas
                ],
                # Si hay español, el inglés no viaja: ocupa lo mismo otra
                # vez y el original está a un toque en kremlin.ru.
                "bloques": [] if bloques_es else bloques,
                "bloques_es": bloques_es,
                "motor_es": completo["motor_es"],
                "atribucion": config.ATRIBUCION,
                "solo_espanol": bool(bloques_es),
            }
            # Los discursos van agrupados por mes, no de a uno. Son 9.106:
            # de a uno serían 9.106 archivos, y los servicios que publican
            # arrastrando una carpeta cortan bastante antes. Por mes son
            # unos 280 archivos de 300 KB, y el teléfono baja solo el mes
            # del discurso que abriste.
            meses.setdefault(fila["fecha"][:7], {})[str(fila["id"])] = documento
            escritos += 1
            if avisar and n % 250 == 0:
                avisar({"hechos": n, "de": len(filas)})

        for mes, documentos in meses.items():
            (destino / "datos" / "d" / f"{mes}.json").write_text(
                json.dumps(documentos, ensure_ascii=False, separators=(",", ":")),
                "utf-8",
            )

        cuenta_temas = bd.conteo_por_tema(solo_putin)
        anios = bd.conteo_por_anio(solo_putin)
        tipos = bd.conteo_por_tipo(solo_putin)
        estado = bd.estado()

    catalogo = clasificador.catalogo()
    for t in catalogo:
        t["cantidad"] = cuenta_temas.get(t["id"], 0)
    catalogo = [t for t in catalogo if t["cantidad"]]
    catalogo.sort(key=lambda t: t["cantidad"], reverse=True)

    paquete = {
        "version": 1,
        # Va la fecha del discurso mas nuevo y no la hora de ahora: con la
        # hora, este archivo cambiaba en cada publicacion aunque los datos
        # fueran identicos. Eso ensuciaba el repositorio con un commit de
        # 6,5 MB por corrida y, cuando dos corridas se cruzaban, git no
        # podia juntar las dos versiones porque el indice es una sola linea.
        "generado": max((d["f"] for d in indice), default=""),
        "atribucion": config.ATRIBUCION,
        "estado": {
            "total": len(indice),
            "de_putin": len(indice),
            "traducidos": sum(1 for d in indice if d["es"]),
            "nuevos": 0,
            "desde": min((d["f"] for d in indice), default=""),
            "hasta": max((d["f"] for d in indice), default=""),
            "palabras": sum(d["p"] for d in indice),
            # Los años que el archivo no cubre porque Putin no era
            # presidente: la copia del celular tiene que decir lo mismo
            # que la de la computadora.
            "sin_putin": config.huecos_sin_putin(),
            "busqueda_avanzada": False,
        },
        "temas": catalogo,
        "facetas": {
            "anios": anios,
            "tipos": [
                {"id": t["tipo"], "nombre": config.SUBSECCIONES.get(t["tipo"], t["tipo"]),
                 "cantidad": t["n"]}
                for t in tipos if t["tipo"]
            ],
        },
        "indice": indice,
    }
    (destino / "datos" / "indice.json").write_text(
        json.dumps(paquete, ensure_ascii=False, separators=(",", ":")), "utf-8"
    )

    (destino / ".nojekyll").write_text("", "utf-8")
    (destino / "LEEME.md").write_text(
        "# VERBOSTROIKA\n\n"
        "Archivo de los discursos de Vladímir Putin, traducidos al español y "
        "ordenados por temática.\n\n"
        f"{config.ATRIBUCION}. El sitio del Kremlin autoriza reproducir sus "
        "materiales sin límite de cantidad ni de plazo, con la única condición "
        "de citar la fuente, que figura en cada discurso y en cada PDF.\n\n"
        "Para instalarlo en el teléfono: abrilo en el navegador y elegí "
        "«Agregar a la pantalla de inicio».\n",
        "utf-8",
    )

    tamanio = sum(f.stat().st_size for f in destino.rglob("*") if f.is_file())
    return {
        "discursos": escritos,
        "traducidos": paquete["estado"]["traducidos"],
        "destino": str(destino),
        "megas": round(tamanio / 1048576, 1),
    }
