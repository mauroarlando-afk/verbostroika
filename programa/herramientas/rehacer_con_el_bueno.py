#!/usr/bin/env python3
"""Vuelve a traducir, con el motor bueno, lo que salió con el del archivo.

Para qué
--------
El archivo tiene dos motores, y es a propósito: Argos hace el fondo de
archivo (nueve mil discursos: hace falta uno gratis y sin límite) y DeepL
hace los discursos nuevos, que son pocos por día y donde la diferencia de
calidad se nota.

El programa, si el motor bueno no está configurado, antes que dejar un
discurso en inglés lo traduce con Argos. Eso está bien como red de
seguridad, pero deja discursos nuevos con la traducción del fondo de
archivo, y nadie se enteraría.

Esto lo arregla: busca los discursos recientes que quedaron con el motor
del archivo y los vuelve a traducir con el bueno. Corre en cada
publicación, así que si algún día falla la clave y se recupera, lo que
quedó con Argos se rehace solo.

Si no hay clave del motor bueno, no hace nada y no falla: lo dice y sigue.
Así la publicación nunca se cae por esto.

Topes, para que un error de configuración no se coma la cuota de DeepL:
  --dias       hasta cuántos días atrás mirar (por defecto 30)
  --maximo     cuántos discursos rehacer como máximo (por defecto 25)
  --caracteres cuántos caracteres gastar como máximo (por defecto 200.000)

Uso:
  python herramientas/rehacer_con_el_bueno.py
  python herramientas/rehacer_con_el_bueno.py --dias 60 --maximo 10
  python herramientas/rehacer_con_el_bueno.py --mirar
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from verbostroika import config                      # noqa: E402
from verbostroika.archivo import traducir_discurso   # noqa: E402
from verbostroika.db import Base                     # noqa: E402
from verbostroika.traduccion.motores import obtener  # noqa: E402


def candidatos(bd, bueno: str, dias: int) -> list[dict]:
    """Los discursos recientes que no salieron con el motor bueno."""
    desde = (dt.date.today() - dt.timedelta(days=dias)).isoformat()
    filas = bd.con.execute(
        "select id, fecha, motor_es, titulo_es, bloques_es "
        "from discursos "
        "where fecha >= ? and bloques_es is not null and bloques_es <> '' "
        "and (motor_es is null or motor_es <> ?) "
        "order by fecha desc, id desc",
        (desde, bueno),
    ).fetchall()
    return [dict(f) for f in filas]


def principal() -> int:
    p = argparse.ArgumentParser(
        description="Rehacer con el motor bueno lo que salió con el del archivo")
    p.add_argument("--dias", type=int, default=30,
                   help="hasta cuántos días atrás mirar")
    p.add_argument("--maximo", type=int, default=25,
                   help="cuántos discursos rehacer como máximo")
    p.add_argument("--caracteres", type=int, default=200000,
                   help="cuántos caracteres gastar como máximo")
    p.add_argument("--mirar", action="store_true",
                   help="solo decir qué rehacía, sin tocar nada")
    a = p.parse_args()

    cfg = config.leer()
    nombre_bueno = cfg.get("motor_nuevos") or ""

    # Candado: si el motor de los nuevos es el mismo del fondo de archivo,
    # no hay nada que mejorar, y rehacer sería ir para atrás (volvería a
    # Argos un discurso que ya estaba con DeepL o con Claude).
    if nombre_bueno in ("", "argos", "ninguno", cfg.get("motor_traduccion")):
        print(f"El motor de los discursos nuevos es «{nombre_bueno or 'ninguno'}», "
              f"el mismo del fondo de archivo. No hay nada que rehacer.")
        return 0

    traductor = obtener(cfg, nombre_bueno)
    listo, motivo = traductor.disponible()
    if not listo:
        # Sin clave no se rehace nada, y no se falla: la publicación ya está
        # hecha y los discursos están traducidos, aunque con el otro motor.
        print(f"El motor bueno ({nombre_bueno or 'sin configurar'}) no está "
              f"disponible: {motivo}")
        print("No rehago nada. Los discursos nuevos quedaron con el motor "
              "del archivo.")
        return 0

    with Base() as bd:
        pendientes = candidatos(bd, traductor.nombre, a.dias)
        if not pendientes:
            print(f"Nada que rehacer: todo lo de los últimos {a.dias} días "
                  f"ya está con {traductor.etiqueta}.")
            return 0

        print(f"Salieron con otro motor, en los últimos {a.dias} días: "
              f"{len(pendientes)} discurso(s).")

        elegidos, gastados = [], 0
        for d in pendientes:
            cuantos = len(d["bloques_es"] or "")
            if len(elegidos) >= a.maximo:
                break
            if gastados + cuantos > a.caracteres and elegidos:
                break
            elegidos.append(d)
            gastados += cuantos

        if len(elegidos) < len(pendientes):
            print(f"Rehago {len(elegidos)} ahora (topes: {a.maximo} discursos "
                  f"y {a.caracteres} caracteres). El resto, en la próxima "
                  f"corrida.")

        for d in elegidos:
            print(f"  [{d['fecha']}] {str(d['titulo_es'])[:70]} "
                  f"({d['motor_es'] or 'sin motor'} → {traductor.etiqueta})")

        if a.mirar:
            print("(--mirar: no toqué nada)")
            return 0

        hechos, fallados = 0, 0
        for d in elegidos:
            try:
                traducir_discurso(bd, d["id"], traductor, forzar=True)
                hechos += 1
            except Exception as e:
                # Que un discurso con problema no voltee la corrida entera.
                fallados += 1
                print(f"  No pude rehacer {d['id']}: {type(e).__name__}: {e}")

        print(f"Rehechos con {traductor.etiqueta}: {hechos}."
              + (f" Con problema: {fallados}." if fallados else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(principal())
