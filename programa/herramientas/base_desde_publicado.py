"""Arma la base de datos a partir de la copia publicada.

Para que sirve
--------------
La copia publicada (datos/d/*.json e indice.json, lo que se sube a GitHub
para el celular) tiene el archivo completo en castellano. La base de datos
tiene lo mismo, mas el ingles original, pero pesa 500 MB y no entra en un
repositorio.

Esta herramienta rearma la base desde la copia publicada. Sirve para dos
cosas:

  1. La publicacion automatica en los servidores de GitHub, que no tiene
     la base: la arma al empezar y despues la guarda en la memoria del
     servicio para no rehacerla cada vez.
  2. Recuperar la base en una computadora nueva sin tener que volver a
     bajar los 9.000 discursos de kremlin.ru, que tarda horas.

Lo que NO recupera es el texto original en ingles de los discursos viejos:
la copia publicada no lo lleva. Los discursos nuevos si lo guardan. El
ingles solo hace falta para volver a traducir todo con otro traductor.

Uso:  python -m herramientas.base_desde_publicado <carpeta_datos_publicada>
      python herramientas/base_desde_publicado.py ./datos --base datos/x.db
"""

from __future__ import annotations

import argparse
import datetime
import glob
import json
import os
import pathlib
import sys

AQUI = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AQUI))


def armar(carpeta: str, destino: pathlib.Path, avisar=print) -> dict:
    from verbostroika import config
    config.ARCHIVO_BD = destino
    from verbostroika.db import Base
    from verbostroika.texto import copete
    from verbostroika.reparar_todo import titulo_fijo
    from verbostroika.cargos import traducir_cargo

    archivos = sorted(glob.glob(os.path.join(carpeta, "d", "*.json")))
    if not archivos:
        raise SystemExit(f"No encontre discursos en {carpeta}/d/*.json")

    ahora = datetime.datetime.now(datetime.timezone.utc).isoformat()
    puestos = 0
    saltados = 0

    with Base() as bd:
        hay = {f["id"] for f in bd.con.execute("SELECT id FROM discursos")}
        for n, ruta in enumerate(archivos, 1):
            with open(ruta, encoding="utf-8") as f:
                mes = json.load(f)
            for clave, s in mes.items():
                i = int(clave)
                if i in hay:
                    saltados += 1
                    continue
                bloques_es = s.get("bloques_es") or []
                orador = (s.get("orador") or "").strip()
                # La cuenta de palabras viene de la copia publicada: la
                # original se hizo sobre el texto en ingles, que la copia
                # no lleva, asi que recalcularla daria otro numero y
                # haria que se reescriban los 278 archivos cada vez.
                # Los nombres de los programas fijos del Kremlin se ponen
                # aca y no en la reparacion: la reparacion solo mira los
                # discursos nuevos, asi que los titulos ya publicados nunca
                # se arreglarian. Aca se aplican a todo el archivo, cada vez.
                titulo_es = titulo_fijo(s.get("titulo_en") or "") or s.get("titulo_es")
                # Los cargos tambien se arreglan aca, por lo mismo: la
                # reparacion solo mira los discursos nuevos, asi que un
                # agregado al diccionario de cargos no llegaria nunca a los
                # 9.000 que ya estan. Aca se aplica a todo el archivo.
                orador = traducir_cargo(orador)[0] if orador else orador
                for b in bloques_es:
                    o2 = (b.get("orador") or "").strip()
                    if o2:
                        nuevo_o = traducir_cargo(o2)[0]
                        if nuevo_o != o2:
                            b["orador"] = nuevo_o
                palabras = s.get("palabras")
                if palabras is None:
                    from verbostroika.texto import bloques_a_texto, contar_palabras
                    palabras = contar_palabras(bloques_a_texto(bloques_es))
                bd.con.execute(
                    """INSERT INTO discursos
                       (id, fuente, url, titulo_en, titulo_es, fecha, hora,
                        publicado, lugar, tipo, orador, es_putin, bloques,
                        bloques_es, copete_en, copete_es, palabras,
                        palabras_putin, motor_es, temas, tema_principal,
                        version_temas, etiquetas, nuevo, creado, modificado)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (i, s.get("fuente") or "kremlin", s.get("url"),
                     s.get("titulo_en"), titulo_es, s.get("fecha"),
                     s.get("hora") or "00:00", s.get("fecha"), s.get("lugar"),
                     s.get("tipo"), orador,
                     # es_putin va en 1 para todos, y no se adivina del
                     # nombre del orador: la publicacion filtra por este
                     # campo, y todo lo que esta en la copia publicada ya
                     # paso ese filtro. Deducirlo del nombre dejaba afuera
                     # 1.571 discursos donde el primer parrafo lo dice otro.
                     1,
                     json.dumps([], ensure_ascii=False),
                     json.dumps(bloques_es, ensure_ascii=False),
                     None, copete(bloques_es), palabras, palabras,
                     s.get("motor_es") or "argos",
                     json.dumps(s.get("temas") or [], ensure_ascii=False),
                     s.get("tema_principal") or "sin-clasificar",
                     s.get("version_temas") or "1.0",
                     json.dumps(s.get("etiquetas") or [], ensure_ascii=False),
                     0, ahora, ahora))
                puestos += 1
            bd.con.commit()
            if n % 40 == 0 or n == len(archivos):
                avisar(f"  {n}/{len(archivos)} archivos | {puestos} discursos")

        # El buscador trabaja con su propio indice, que hay que rearmar
        # entero porque los discursos entraron por SQL directo. Se usa la
        # funcion del propio programa, para que el indice quede armado
        # exactamente igual que cuando lo arma el: si se copiara el SQL
        # aca, un cambio del programa dejaria el indice distinto.
        avisar("  rearmando el índice del buscador...")
        hechos = bd.reindexar_todo()
        avisar(f"  índice del buscador: {hechos} discursos")

        # La marca de la reparacion se pone en el ultimo discurso: lo que
        # viene de la copia publicada ya esta reparado, no hay que revisarlo
        # de nuevo.
        from verbostroika.reparar_todo import MARCA
        ultimo = bd.con.execute("SELECT MAX(id) FROM discursos").fetchone()[0] or 0
        bd.marca(MARCA, ultimo)

        total = bd.con.execute("SELECT COUNT(*) FROM discursos").fetchone()[0]
        fecha = bd.con.execute("SELECT MAX(fecha) FROM discursos").fetchone()[0]

    return {"puestos": puestos, "saltados": saltados, "total": total,
            "ultima_fecha": fecha, "marca": ultimo}


def principal() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("carpeta", help="carpeta publicada que tiene d/*.json")
    p.add_argument("--base", default=None, help="dónde escribir la base")
    a = p.parse_args()

    destino = pathlib.Path(a.base) if a.base else AQUI / "datos" / "verbostroika.db"
    destino.parent.mkdir(parents=True, exist_ok=True)
    print(f"Armando {destino} desde {a.carpeta}")
    r = armar(a.carpeta, destino)
    print(f"\nlistos {r['puestos']} discursos nuevos, {r['saltados']} ya estaban")
    print(f"total en la base: {r['total']} | última fecha: {r['ultima_fecha']}")
    print(f"marca de reparación: {r['marca']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(principal())
