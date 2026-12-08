"""La repesca: completar los discursos que quedaron a medio.

Qué problema cubre. Una actualización hace tres cosas con cada discurso: lo
guarda, le busca el lugar y las etiquetas en su propia página, y lo traduce.
Lo primero se guarda enseguida; las otras dos vienen después. Si la corrida
se corta en el medio (la máquina se suspende, se cierra la ventana, se cae la
conexión), el discurso queda guardado y lo que falta no se hacía nunca más:
la actualización siguiente lo veía entre los ids conocidos y lo salteaba, así
que quedaba en inglés para siempre y nadie se enteraba.

No toca internet: el traductor y el lector de páginas del Kremlin son de
juguete, y cada bloque arranca con una base vacía.
"""

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from verbostroika import archivo, config  # noqa: E402
from verbostroika.traduccion.motores import Traductor  # noqa: E402

fallas: list[str] = []


def ok(cond, mensaje):
    print(("  ok: " if cond else "  FALLA: ") + mensaje)
    if not cond:
        fallas.append(mensaje)


# --- base de prueba aparte, nueva en cada bloque
BD_PRUEBA = config.CARPETA_DATOS / "prueba_repesca.db"
config.ARCHIVO_BD = BD_PRUEBA


def borrar_base():
    for sufijo in ("", "-wal", "-shm"):
        p = Path(str(BD_PRUEBA) + sufijo)
        if p.exists():
            p.unlink()


def hoy_menos(dias):
    return (datetime.now(timezone.utc).astimezone()
            - timedelta(days=dias)).strftime("%Y-%m-%d")


class TraductorDeJuguete(Traductor):
    """Devuelve el texto con una marca, y cuenta cuántas veces lo llamaron."""

    nombre = "juguete"
    etiqueta = "Juguete"

    def __init__(self):
        self.llamadas = 0

    def disponible(self):
        return True, "listo"

    def traducir_muchos(self, textos):
        self.llamadas += 1
        return [f"[es] {t}" for t in textos]


def discurso(id_, fecha, palabras=500, lugar=None, tipo=None):
    bloques = [{"clase": "parrafo", "texto": f"Paragraph {n} of {id_}.",
                "orador": "Vladímir Putin"} for n in range(1, 4)]
    return {
        "id": id_,
        "url": f"http://en.kremlin.ru/events/president/transcripts/{id_}",
        "titulo_en": f"Meeting with the Government, {id_}",
        "fecha": fecha,
        "hora": "12:00",
        "bloques": bloques,
        "orador": "Vladímir Putin",
        "es_putin": True,
        "palabras": palabras,
        "lugar": lugar,
        "tipo": tipo,
    }


def sembrar(bd, discursos, ya_traducidos=()):
    for d in discursos:
        bd.guardar_discurso(d, marcar_nuevo=False)
        if d["id"] in ya_traducidos:
            # guardar_discurso no toca las columnas en español, así que la
            # traducción ya hecha se deja como la dejaría el traductor.
            bd.actualizar(
                d["id"],
                titulo_es=f"Reunión con el Gobierno, {d['id']}",
                bloques_es=json.dumps(
                    [dict(b, texto=f"[es] {b['texto']}") for b in d["bloques"]],
                    ensure_ascii=False),
                motor_es="juguete",
            )
    bd.con.commit()


def estado(bd, id_):
    f = bd.con.execute(
        "SELECT titulo_es, bloques_es, lugar, tipo FROM discursos WHERE id=?",
        (id_,),
    ).fetchone()
    return {
        "titulo_es": f["titulo_es"],
        "traducido": bool(f["bloques_es"] and len(f["bloques_es"]) > 2),
        "lugar": f["lugar"],
        "tipo": f["tipo"],
    }


CFG = {
    "traducir_nuevos_automaticamente": True,
    "maximo_palabras_traduccion_automatica": 12000,
    "motor_nuevos": "juguete",
    "motor_traduccion": "juguete",
}

PEDIDOS: list[int] = []
ROMPER_PAGINA = False


def enriquecer_falso(id_, pausa=0):
    """Reemplaza la lectura de la página del Kremlin: la prueba no usa internet."""
    PEDIDOS.append(id_)
    if ROMPER_PAGINA:
        raise OSError("sin conexión")
    return {"lugar": "The Kremlin, Moscow", "etiquetas": ["Foreign policy"]}


archivo.kremlin.enriquecer = enriquecer_falso


class base_nueva:
    """Abre una base vacía y la cierra, limpiando los pedidos anotados."""

    def __enter__(self):
        borrar_base()
        PEDIDOS.clear()
        from verbostroika.db import Base
        self.bd = Base()
        return self.bd.__enter__()

    def __exit__(self, *e):
        self.bd.__exit__(*e)
        borrar_base()
        return False


def repescar(bd, cfg=None, excluir=None):
    t = TraductorDeJuguete()
    r = archivo._repescar_a_medio(bd, cfg or CFG, lambda: (t, True),
                                 excluir=excluir, pausa=0)
    return r, t


# ---------------------------------------------------------------------------
print("== Un discurso que quedó sin traducir se completa en la corrida siguiente")
with base_nueva() as bd:
    sembrar(bd, [discurso(9001, hoy_menos(2))])
    ok(not estado(bd, 9001)["traducido"], "arranca sin traducir")
    r, _ = repescar(bd)
    d = estado(bd, 9001)
    ok(r["traducidos"] == 1, f"repescó una traducción ({r['traducidos']})")
    ok(d["traducido"], "ahora está traducido")
    ok(bool(d["titulo_es"]), f"y tiene título en español ({d['titulo_es']!r})")

print()
print("== Lo que ya estaba traducido no se vuelve a tocar")
with base_nueva() as bd:
    sembrar(bd, [discurso(9002, hoy_menos(3), tipo="transcripts", lugar="Moscú")],
            ya_traducidos={9002})
    ok(estado(bd, 9002)["traducido"], "el fixture quedó marcado como traducido")
    r, t = repescar(bd)
    ok(r["traducidos"] == 0, f"no repescó nada ({r['traducidos']})")
    ok(t.llamadas == 0, f"no llamó al traductor ({t.llamadas})")

print()
print("== Los que entraron en esta misma corrida se excluyen")
with base_nueva() as bd:
    sembrar(bd, [discurso(9003, hoy_menos(1))])
    r, _ = repescar(bd, excluir={9003})
    ok(r["traducidos"] == 0, "no vuelve a intentar el que se acaba de intentar")
    ok(not estado(bd, 9003)["traducido"], "queda como estaba")
    ok(PEDIDOS == [], f"tampoco le pide la página de nuevo ({PEDIDOS})")

print()
print("== Un discurso larguísimo no entra en la repesca automática")
with base_nueva() as bd:
    sembrar(bd, [discurso(9004, hoy_menos(2), palabras=90000)])
    r, _ = repescar(bd)
    ok(r["traducidos"] == 0, "respeta el tope de palabras")
    ok(not estado(bd, 9004)["traducido"], "sigue sin traducir")

print()
print("== Si el usuario apagó la traducción automática, la repesca no traduce")
with base_nueva() as bd:
    sembrar(bd, [discurso(9005, hoy_menos(2))])
    r, t = repescar(bd, cfg=dict(CFG, traducir_nuevos_automaticamente=False))
    ok(r["traducidos"] == 0, "no traduce")
    ok(t.llamadas == 0, "ni llama al traductor")
    ok(r["lugares"] == 1, "pero sí completa el lugar, que no es traducción")

print()
print("== La repesca no se come la base entera de una sola vez")
with base_nueva() as bd:
    sembrar(bd, [discurso(9100 + n, hoy_menos(2), tipo="transcripts",
                          lugar="Moscú")
                 for n in range(40)])
    r, _ = repescar(bd)
    ok(r["traducidos"] == archivo.TOPE_REPESCA_TRADUCCIONES,
       f"traduce de a {archivo.TOPE_REPESCA_TRADUCCIONES} por corrida "
       f"({r['traducidos']})")
    quedan = bd.con.execute(
        "SELECT COUNT(*) c FROM discursos WHERE bloques_es IS NULL"
        " OR length(bloques_es)<=2").fetchone()["c"]
    ok(quedan == 30, f"los otros quedan para las corridas siguientes ({quedan})")

print()
print("== Lugar y etiquetas: se repesca el reciente al que le falta todo")
with base_nueva() as bd:
    sembrar(bd, [
        discurso(9201, hoy_menos(2)),                      # le falta todo
        discurso(9202, hoy_menos(2), tipo="transcripts"),   # página ya leída
        discurso(9203, hoy_menos(400)),                     # viejo
    ])
    r, _ = repescar(bd)
    ok(PEDIDOS == [9201], f"pide la página solo del que le falta todo ({PEDIDOS})")
    ok(r["lugares"] == 1, f"completó un lugar ({r['lugares']})")
    ok(estado(bd, 9201)["lugar"] == "El Kremlin, Moscú",
       f"y lo guardó traducido ({estado(bd, 9201)['lugar']!r})")
    ok(estado(bd, 9203)["lugar"] is None,
       "no vuelve a pedirle al Kremlin las páginas del archivo viejo")

print()
print("== Si la página del Kremlin falla, queda anotado y no rompe la corrida")
with base_nueva() as bd:
    sembrar(bd, [discurso(9301, hoy_menos(2))])
    ROMPER_PAGINA = True
    try:
        r, _ = repescar(bd)
    finally:
        ROMPER_PAGINA = False
    ok(r["lugares"] == 0, "no cuenta un lugar que no se pudo traer")
    ok(r["traducidos"] == 1, f"pero igual traduce el discurso ({r['traducidos']})")
    anotado = bd.con.execute(
        "SELECT COUNT(*) n FROM registro WHERE clase='enriquecer_error'"
        " AND detalle LIKE '%repesca id 9301%'"
    ).fetchone()["n"]
    ok(anotado == 1, f"y deja el motivo anotado en el registro ({anotado})")

print()
if fallas:
    print(f"{len(fallas)} falla(s)")
    for f in fallas:
        print(f"  - {f}")
    raise SystemExit(1)
print("Todo en orden.")
