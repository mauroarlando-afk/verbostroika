"""Operaciones del archivo: bajar, clasificar, traducir, actualizar."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from . import config
from .db import Base, ahora as db_ahora
from .fuentes import kremlin
from .temas import clasificador
from .texto import bloques_a_texto
from .traduccion import ErrorDeTraduccion, obtener, traducir_bloques
from .traduccion.lugares import traducir as traducir_lugar
from .traduccion.titulos import VERSION_TITULOS, traducir_titulo


def _avisar(avisar, *a):
    if avisar:
        avisar(*a)


def clasificar_discurso(d: dict) -> dict:
    texto = bloques_a_texto(d.get("bloques") or [])
    r = clasificador.clasificar(texto, d.get("palabras"))
    d["temas"] = r["temas"]
    d["tema_principal"] = r["tema_principal"]
    d["version_temas"] = r["version"]
    return d


# ------------------------------------------------------------------- ingesta
def ingestar(
    bd: Base,
    desde_pagina: int = 0,
    hasta_pagina: int = 0,
    avisar=None,
    pausa: float | None = None,
    reiniciar: bool = False,
    hilos: int = 1,
) -> dict:
    """Baja el archivo completo desde el feed Atom, página por página.

    Se puede cortar con Ctrl+C y retomar: guarda por dónde iba. Con `hilos`
    mayor que uno pide varias páginas a la vez, que sirve cuando la conexión
    es lenta; igual se guardan en orden y se espera entre pedidos.
    """
    cfg = config.leer()
    pausa = cfg["pausa_entre_pedidos_seg"] if pausa is None else pausa

    total_paginas = int(bd.marca("ingesta_paginas") or 0)
    if not total_paginas or reiniciar:
        total_paginas = kremlin.cantidad_de_paginas()
        bd.marca("ingesta_paginas", total_paginas)
    hasta = hasta_pagina or total_paginas

    if reiniciar:
        bd.marca("ingesta_pagina", 0)
        bd.marca("ingesta_completa", "0")
    inicio = desde_pagina or (int(bd.marca("ingesta_pagina") or 0) + 1)

    altas = actualizados = fallos = 0
    _avisar(avisar, "inicio", {"desde": inicio, "hasta": hasta})

    hilos = max(1, min(6, int(hilos)))
    paginas = list(range(inicio, hasta + 1))

    def traer(pagina: int):
        return pagina, kremlin.leer_pagina(pagina=pagina, pausa=pausa)

    def guardar(entradas):
        nonlocal altas, actualizados, fallos
        for entrada in entradas:
            try:
                d = clasificar_discurso(kremlin.armar_discurso(entrada))
                if bd.guardar_discurso(d):
                    altas += 1
                else:
                    actualizados += 1
            except Exception as e:  # una transcripción rota no corta la bajada
                fallos += 1
                bd.anotar("ingesta_error", f"id {entrada.get('id')}: {e}")

    for arranque in range(0, len(paginas), hilos):
        tanda = paginas[arranque:arranque + hilos]
        resultados: dict[int, list] = {}
        if hilos == 1:
            try:
                p, entradas = traer(tanda[0])
                resultados[p] = entradas
            except kremlin.ErrorDeFuente as e:
                fallos += 1
                bd.anotar("ingesta_error", f"página {tanda[0]}: {e}")
                _avisar(avisar, "error", {"pagina": tanda[0], "detalle": str(e)})
        else:
            with ThreadPoolExecutor(max_workers=hilos) as grupo:
                futuros = [grupo.submit(traer, p) for p in tanda]
                for futuro in futuros:
                    try:
                        p, entradas = futuro.result()
                        resultados[p] = entradas
                    except kremlin.ErrorDeFuente as e:
                        fallos += 1
                        bd.anotar("ingesta_error", str(e))
                        _avisar(avisar, "error",
                                {"pagina": tanda[0], "detalle": str(e)})
        if fallos >= 8:
            break
        ultima = 0
        for pagina in sorted(resultados):
            guardar(resultados[pagina])
            ultima = pagina
        bd.con.commit()
        if ultima and len(resultados) == len(tanda):
            bd.marca("ingesta_pagina", ultima)
        _avisar(
            avisar,
            "pagina",
            {
                "pagina": ultima or tanda[0],
                "de": hasta,
                "altas": altas,
                "actualizados": actualizados,
                "fallos": fallos,
            },
        )

    if hasta >= total_paginas and not fallos:
        bd.marca("ingesta_completa", "1")
    bd.marca("ultima_actualizacion", datetime.now(timezone.utc).astimezone().isoformat())
    resumen = {
        "altas": altas,
        "actualizados": actualizados,
        "fallos": fallos,
        "paginas": hasta - inicio + 1,
    }
    bd.anotar("ingesta", str(resumen))
    return resumen


def pasada_de_tipos(bd: Base, avisar=None, pausa: float | None = None,
                    hilos: int = 1) -> dict:
    """Recorre las 8 subsecciones para etiquetar el tipo de cada transcripción."""
    cfg = config.leer()
    pausa = cfg["pausa_entre_pedidos_seg"] if pausa is None else pausa
    puestos = 0
    for subseccion in config.SUBSECCIONES:
        try:
            paginas = kremlin.cantidad_de_paginas(subseccion)
        except kremlin.ErrorDeFuente as e:
            bd.anotar("tipos_error", f"{subseccion}: {e}")
            continue
        hilos_tipos = max(1, min(6, int(hilos)))
        todas = list(range(1, paginas + 1))
        for arranque in range(0, len(todas), hilos_tipos):
            tanda = todas[arranque:arranque + hilos_tipos]

            def traer(pagina, sub=subseccion):
                return kremlin.leer_pagina(sub, pagina, pausa=pausa)

            with ThreadPoolExecutor(max_workers=hilos_tipos) as grupo:
                for pagina, futuro in zip(
                    tanda, [grupo.submit(traer, p) for p in tanda]
                ):
                    try:
                        for e in futuro.result():
                            bd.poner_tipo(e["id"], subseccion)
                            puestos += 1
                    except kremlin.ErrorDeFuente as err:
                        bd.anotar("tipos_error", f"{subseccion} p{pagina}: {err}")
            bd.con.commit()
            _avisar(
                avisar,
                "tipos",
                {"subseccion": subseccion, "pagina": tanda[-1], "de": paginas},
            )
    bd.anotar("tipos", f"{puestos} etiquetas de tipo")
    return {"etiquetados": puestos}


# --------------------------------------------------------------- actualización
def actualizar(bd: Base, avisar=None, paginas_maximas: int = 6) -> dict:
    """Busca discursos nuevos en el feed y los incorpora marcados como nuevos."""
    cfg = config.leer()
    pausa = cfg["pausa_entre_pedidos_seg"]
    conocidos = bd.ids_existentes()
    nuevos: list[dict] = []
    for pagina in range(1, paginas_maximas + 1):
        entradas = kremlin.leer_pagina(pagina=pagina, pausa=pausa)
        desconocidos = [e for e in entradas if e["id"] not in conocidos]
        for entrada in desconocidos:
            d = clasificar_discurso(kremlin.armar_discurso(entrada))
            bd.guardar_discurso(d, marcar_nuevo=True)
            nuevos.append(d)
        bd.con.commit()
        _avisar(avisar, "pagina", {"pagina": pagina, "nuevos": len(nuevos)})
        if not desconocidos:
            break
    bd.marca("ultima_actualizacion", datetime.now(timezone.utc).astimezone().isoformat())

    # Tipo y lugar de los nuevos, con un pedido por discurso.
    for d in nuevos:
        try:
            extra = kremlin.enriquecer(d["id"], pausa=pausa)
            bd.actualizar(
                d["id"], lugar=traducir_lugar(extra["lugar"]),
                etiquetas=json.dumps(extra["etiquetas"], ensure_ascii=False),
            )
        except Exception as e:
            bd.anotar("enriquecer_error", f"id {d['id']}: {e}")

    def _traductor_del_dia():
        """El motor para lo que entra hoy, con el del archivo como respaldo.

        Lo que entra hoy va por el motor bueno: son pocos discursos por día y
        la diferencia de calidad se nota. El fondo de archivo, que es donde
        está el volumen, lo hace el otro. Si el bueno no está configurado,
        antes que dejar el discurso en inglés se usa el del archivo.
        """
        t = obtener(cfg, cfg.get("motor_nuevos"))
        ok, _ = t.disponible()
        if ok:
            return t, True
        t = obtener(cfg)
        ok, _ = t.disponible()
        return t, ok

    traducidos = 0
    if nuevos and cfg.get("traducir_nuevos_automaticamente"):
        traductor, listo = _traductor_del_dia()
        if listo:
            tope = int(cfg.get("maximo_palabras_traduccion_automatica", 12000))
            try:
                traducir_titulos(bd, [d["id"] for d in nuevos], traductor)
            except ErrorDeTraduccion as e:
                bd.anotar("traduccion_error", f"títulos: {e}")
            for d in nuevos:
                if d.get("palabras", 0) > tope:
                    # Antes esto se salteaba en silencio y no quedaba rastro:
                    # el discurso aparecía en inglés y no había forma de saber
                    # por qué. Queda anotado para que el informe lo muestre.
                    bd.anotar(
                        "traduccion_pendiente",
                        f"id {d['id']}: {d.get('palabras', 0)} palabras, "
                        f"más del tope de {tope}; se traduce aparte",
                    )
                    continue
                try:
                    traducir_discurso(bd, d["id"], traductor)
                    traducidos += 1
                except ErrorDeTraduccion as e:
                    bd.anotar("traduccion_error", f"id {d['id']}: {e}")

    repescados = _repescar_a_medio(bd, cfg, _traductor_del_dia,
                                   excluir={d["id"] for d in nuevos},
                                   avisar=avisar, pausa=pausa)

    # El detalle se arma LEYENDO DE NUEVO la base, no de lo que se bajó.
    # Entre una cosa y la otra pasaron la traducción y el enriquecido, así
    # que el diccionario de la descarga todavía tiene el título en inglés y
    # no sabe nada del lugar. El aviso se arma con esto, y lo que tiene que
    # mostrar es el discurso como quedó, en español.
    detalle = []
    for d in nuevos:
        fila = bd.con.execute(
            "SELECT id, titulo_en, titulo_es, fecha, url, lugar, es_putin,"
            " tema_principal, bloques_es FROM discursos WHERE id=?",
            (d["id"],),
        ).fetchone()
        if fila is None:
            fila = d
        detalle.append({
            "id": fila["id"],
            "titulo_en": fila["titulo_en"],
            "titulo_es": fila["titulo_es"] or "",
            "fecha": fila["fecha"],
            "url": fila["url"],
            "lugar": (fila["lugar"] if "lugar" in fila.keys() else "") or "",
            "es_putin": fila["es_putin"],
            "tema_principal": fila["tema_principal"],
            # Si el cuerpo quedó traducido o no: el aviso lo dice, para que
            # nadie abra esperando español y se encuentre con inglés.
            "traducido": bool(fila["bloques_es"]) if "bloques_es" in fila.keys() else False,
        })
    resumen = {
        "nuevos": len(nuevos),
        "traducidos": traducidos,
        "ids": [d["id"] for d in nuevos],
        "detalle": detalle,
        "repescados": repescados,
    }
    bd.anotar(
        "actualizar",
        f"{len(nuevos)} nuevos, {traducidos} traducidos"
        + (f", repescados {repescados['traducidos']} traducciones y "
           f"{repescados['lugares']} lugares"
           if repescados["traducidos"] or repescados["lugares"] else ""),
    )
    return resumen


# ------------------------------------------------- repesca de lo que quedó a medio
#
# Por qué existe esto. Una actualización hace tres cosas con cada discurso:
# lo guarda, le busca el lugar y las etiquetas en su propia página, y lo
# traduce. Lo primero se guarda enseguida; las otras dos vienen después.
#
# Si la corrida se corta en el medio -- la máquina se suspende, se cierra la
# ventana, se cae la conexión con kremlin.ru -- el discurso ya quedó guardado
# y las dos cosas que faltan NO SE HACEN NUNCA MÁS. La próxima actualización
# arranca preguntando qué ids ya tiene, ve ese discurso entre los conocidos y
# lo saltea. Queda en inglés y sin lugar para siempre, y nadie se entera.
# Así se juntan, de a uno, los discursos en inglés en un archivo que por lo
# demás está traducido.
#
# Entonces cada actualización, antes de terminar, vuelve sobre los días
# anteriores y completa lo que falte. Es poco trabajo y acotado: como mucho
# unos pocos discursos por corrida, y solo de las últimas semanas, así que
# una actualización no se alarga ni vuelve a pedirle al Kremlin las páginas
# del archivo viejo.
DIAS_DE_REPESCA = 45
TOPE_REPESCA_LUGARES = 8
TOPE_REPESCA_TRADUCCIONES = 10


def _repescar_a_medio(bd: Base, cfg: dict, hacer_traductor,
                      excluir: set[int] | None = None,
                      avisar=None, pausa: float = 1.2) -> dict:
    """Completa lugar y traducción de discursos que quedaron a medio."""
    excluir = excluir or set()
    hecho = {"lugares": 0, "traducidos": 0}
    desde = (datetime.now(timezone.utc).astimezone()
             - timedelta(days=DIAS_DE_REPESCA)).strftime("%Y-%m-%d")

    # 1. Lugar y etiquetas. Solo los recientes a los que les falta todo:
    #    si tiene tipo, su página ya se leyó y que no haya lugar es porque
    #    el Kremlin no lo publica, no porque falte hacerlo.
    faltan = [
        f["id"] for f in bd.con.execute(
            "SELECT id FROM discursos WHERE fecha>=? AND lugar IS NULL"
            " AND (tipo IS NULL OR tipo='') ORDER BY fecha DESC, id DESC"
            " LIMIT ?",
            (desde, TOPE_REPESCA_LUGARES),
        ).fetchall()
        if f["id"] not in excluir
    ]
    for id_ in faltan:
        try:
            extra = kremlin.enriquecer(id_, pausa=pausa)
            bd.actualizar(
                id_, lugar=traducir_lugar(extra["lugar"]),
                etiquetas=json.dumps(extra["etiquetas"], ensure_ascii=False),
            )
            hecho["lugares"] += 1
        except Exception as e:
            bd.anotar("enriquecer_error", f"repesca id {id_}: {e}")
    if faltan:
        bd.con.commit()

    # 2. Traducción. Misma regla que para los nuevos: motor bueno, y si no
    #    está configurado, el del archivo.
    if not cfg.get("traducir_nuevos_automaticamente"):
        return hecho
    tope = int(cfg.get("maximo_palabras_traduccion_automatica", 12000))
    sin_traducir = [
        d for d in bd.pendientes_de_traducir(
            limite=TOPE_REPESCA_TRADUCCIONES + len(excluir), max_palabras=tope)
        if d["id"] not in excluir
    ][:TOPE_REPESCA_TRADUCCIONES]
    if not sin_traducir:
        return hecho
    traductor, listo = hacer_traductor()
    if not listo:
        return hecho
    _avisar(avisar, "repesca", {"pendientes": len(sin_traducir)})
    try:
        traducir_titulos(bd, [d["id"] for d in sin_traducir], traductor)
    except ErrorDeTraduccion as e:
        bd.anotar("traduccion_error", f"repesca títulos: {e}")
    for d in sin_traducir:
        try:
            traducir_discurso(bd, d["id"], traductor)
            hecho["traducidos"] += 1
        except ErrorDeTraduccion as e:
            bd.anotar("traduccion_error", f"repesca id {d['id']}: {e}")
    return hecho


# ------------------------------------------------------------- clasificación
def clasificar_todo(bd: Base, avisar=None, solo_faltantes: bool = True) -> dict:
    version = clasificador.VERSION_TAXONOMIA
    if solo_faltantes:
        ids = bd.sin_clasificar(version, limite=100000)
    else:
        ids = [f[0] for f in bd.con.execute("SELECT id FROM discursos")]
    hechos = 0
    for n, id_ in enumerate(ids, 1):
        d = bd.uno(id_)
        if not d:
            continue
        r = clasificador.clasificar(bloques_a_texto(d["bloques"]), d["palabras"])
        bd.con.execute(
            "UPDATE discursos SET temas=?, tema_principal=?, version_temas=? WHERE id=?",
            (
                json.dumps(r["temas"], ensure_ascii=False),
                r["tema_principal"],
                r["version"],
                id_,
            ),
        )
        hechos += 1
        if n % 200 == 0:
            bd.con.commit()
            _avisar(avisar, "clasificar", {"hechos": hechos, "de": len(ids)})
    bd.con.commit()
    _avisar(avisar, "clasificar", {"hechos": hechos, "de": len(ids)})
    return {"clasificados": hechos, "version": version}


# --------------------------------------------------------------- traducción
CONFIANZA_MINIMA_TITULO = 0.75


def traducir_titulos(bd: Base, ids, traductor=None, usar_motor: bool = True) -> int:
    """Traduce títulos. Primero por reglas, que para los títulos del Kremlin
    da mejor resultado que el traductor automático (que sin contexto llega a
    invertir el sentido de "following"). Solo los que las reglas no resuelven
    bien van al motor, si hay uno disponible."""
    faltantes = bd.sin_titulo_es(ids)
    if not faltantes:
        return 0

    resueltos: dict[int, str] = {}
    dudosos: list[dict] = []
    for fila in faltantes:
        es, confianza = traducir_titulo(fila["titulo_en"])
        if confianza >= CONFIANZA_MINIMA_TITULO or not usar_motor:
            resueltos[fila["id"]] = es
        else:
            dudosos.append(dict(fila, _reglas=es))

    if dudosos and usar_motor:
        traductor = traductor or obtener()
        listo, _ = traductor.disponible()
        if listo:
            try:
                salidas = traductor.traducir_muchos(
                    [f["titulo_en"] for f in dudosos])
                for fila, es in zip(dudosos, salidas):
                    resueltos[fila["id"]] = es.strip() or fila["_reglas"]
            except ErrorDeTraduccion:
                for fila in dudosos:
                    resueltos[fila["id"]] = fila["_reglas"]
        else:
            for fila in dudosos:
                resueltos[fila["id"]] = fila["_reglas"]
    else:
        for fila in dudosos:
            resueltos[fila["id"]] = fila["_reglas"]

    for id_, es in resueltos.items():
        bd.con.execute("UPDATE discursos SET titulo_es=? WHERE id=?",
                       (es.strip(), id_))
    bd.con.commit()
    for id_ in resueltos:
        bd._indexar(id_)
    bd.con.commit()
    return len(resueltos)


def traducir_todos_los_titulos(bd: Base, avisar=None, tanda: int = 400,
                               usar_motor: bool = True) -> dict:
    """Traduce los títulos que falten. Son cortos: en un rato está todo en
    español aunque los cuerpos todavía estén en inglés."""
    traductor = obtener() if usar_motor else None
    total = bd.con.execute(
        "SELECT COUNT(*) FROM discursos WHERE titulo_es IS NULL OR titulo_es=''"
    ).fetchone()[0]
    hechos = 0
    while True:
        filas = bd.con.execute(
            "SELECT id FROM discursos WHERE titulo_es IS NULL OR titulo_es='' "
            "ORDER BY fecha DESC LIMIT ?", (tanda,)
        ).fetchall()
        if not filas:
            break
        try:
            hechos += traducir_titulos(bd, [f["id"] for f in filas], traductor,
                                       usar_motor=usar_motor)
        except ErrorDeTraduccion as e:
            bd.anotar("traduccion_error", f"títulos: {e}")
            return {"traducidos": hechos, "total": total, "error": str(e)}
        _avisar(avisar, "titulos", {"hechos": hechos, "de": total})
    return {"traducidos": hechos, "total": total}


def rehacer_titulos(bd: Base, avisar=None, probar: bool = False,
                    tanda: int = 500) -> dict:
    """Vuelve a pasar el traductor por reglas sobre títulos YA traducidos.

    Para qué. El traductor de títulos mejora con el tiempo: se le agregan
    construcciones, vocabulario y nombres propios. Pero la traducción se
    guarda una sola vez, cuando el discurso entra al archivo, así que las
    mejoras no alcanzan a lo que ya está escrito. Esta pasada corrige eso.

    Qué toca y qué no. Solo reemplaza el título cuando las reglas quedan
    seguras (`CONFIANZA_MINIMA_TITULO`) y además el resultado es distinto
    del que estaba. Si las reglas dudan, el título queda como está: lo que
    hay ahí lo puso el traductor automático en su momento, y volver a
    pasarlo no lo mejora. Nunca borra un título para dejarlo vacío.

    Con `probar=True` no escribe nada: solo cuenta y devuelve una muestra,
    para poder mirar qué cambiaría antes de cambiarlo.
    """
    filas = bd.con.execute(
        "SELECT id, titulo_en, titulo_es FROM discursos "
        "WHERE COALESCE(titulo_en,'')<>'' AND COALESCE(titulo_es,'')<>'' "
        "ORDER BY fecha DESC"
    ).fetchall()
    total = len(filas)
    cambios: list[tuple[int, str, str]] = []   # (id, antes, después)
    for n, fila in enumerate(filas, 1):
        nuevo, confianza = traducir_titulo(fila["titulo_en"])
        nuevo = (nuevo or "").strip()
        if (nuevo and confianza >= CONFIANZA_MINIMA_TITULO
                and nuevo != (fila["titulo_es"] or "").strip()):
            cambios.append((fila["id"], fila["titulo_es"], nuevo))
        if n % 200 == 0:
            _avisar(avisar, "titulos", {"hechos": n, "de": total})
    _avisar(avisar, "titulos", {"hechos": total, "de": total})

    muestra = [{"antes": a, "despues": d} for _, a, d in cambios[:20]]
    if probar:
        return {"mirados": total, "cambios": len(cambios), "muestra": muestra,
                "escritos": 0}

    for desde in range(0, len(cambios), tanda):
        for id_, _antes, nuevo in cambios[desde:desde + tanda]:
            bd.con.execute("UPDATE discursos SET titulo_es=? WHERE id=?",
                           (nuevo, id_))
        bd.con.commit()
        for id_, _antes, _nuevo in cambios[desde:desde + tanda]:
            bd._indexar(id_)
        bd.con.commit()
    if cambios:
        bd.anotar("titulos_rehechos",
                  f"{len(cambios)} títulos rehechos con las reglas "
                  f"{VERSION_TITULOS}")
    return {"mirados": total, "cambios": len(cambios), "muestra": muestra,
            "escritos": len(cambios)}


def traducir_discurso(bd: Base, id_: int, traductor=None, avisar=None,
                      forzar: bool = False) -> dict:
    if traductor is None and forzar:
        # «Rehacer la traducción» es justamente para que quede mejor que
        # la del archivo: va por el motor bueno, y solo cae al otro si no
        # está configurado.
        cfg = config.leer()
        traductor = obtener(cfg, cfg.get("motor_nuevos"))
        if not traductor.disponible()[0]:
            traductor = obtener(cfg)
    traductor = traductor or obtener()
    listo, motivo = traductor.disponible()
    if not listo:
        raise ErrorDeTraduccion(motivo)
    d = bd.uno(id_)
    if not d:
        raise ErrorDeTraduccion(f"No existe el discurso {id_}.")
    if d.get("bloques_es") and not forzar:
        return {"id": id_, "motor": d.get("motor_es"), "parrafos": len(d["bloques_es"]),
                "ya_estaba": True}
    bloques_es = traducir_bloques(d["bloques"], traductor, avisar=avisar)
    titulo_es = (
        traductor.traducir_uno(d["titulo_en"]).strip()
        if forzar else (d.get("titulo_es")
                        or traductor.traducir_uno(d["titulo_en"]).strip())
    )
    bd.actualizar(
        id_,
        bloques_es=bloques_es,
        titulo_es=titulo_es,
        motor_es=traductor.nombre,
        fecha_es=datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
    )
    return {"id": id_, "motor": traductor.nombre, "parrafos": len(bloques_es)}


def traducir_lote(
    bd: Base, cantidad: int = 10, max_palabras: int = 12000, avisar=None
) -> dict:
    traductor = obtener()
    listo, motivo = traductor.disponible()
    if not listo:
        raise ErrorDeTraduccion(motivo)
    pendientes = bd.pendientes_de_traducir(cantidad, max_palabras)
    hechos, fallos = 0, []
    for p in pendientes:
        try:
            traducir_discurso(bd, p["id"], traductor)
            hechos += 1
            _avisar(avisar, "traducido", {"id": p["id"], "titulo": p["titulo_en"],
                                          "hechos": hechos, "de": len(pendientes)})
        except ErrorDeTraduccion as e:
            fallos.append({"id": p["id"], "detalle": str(e)})
            bd.anotar("traduccion_error", f"id {p['id']}: {e}")
            if len(fallos) >= 3:
                break
    return {"traducidos": hechos, "pendientes": len(pendientes) - hechos,
            "fallos": fallos}


def enriquecer_archivo(bd: Base, avisar=None, horas: float = 0.0,
                       pausa: float = 1.2, rehacer: bool = False,
                       hilos: int = 6) -> dict:
    """Trae el lugar y las etiquetas oficiales de los discursos viejos.

    El lugar («Shenzhen», «Moscú») y las etiquetas del Kremlin (personas,
    países, temas de ellos) están en la página de cada discurso, no en el
    feed, así que el fondo de archivo quedó sin esos datos: hasta ahora
    eso se leía solo para los discursos nuevos.

    Cada página del Kremlin tarda alrededor de un minuto en contestar, así
    que se piden varias a la vez. Cuántas se piden NO cambia lo que recibe
    el sitio: eso lo limita kremlin.RITMO_MAXIMO, que vale para todos los
    hilos juntos y deja menos de un pedido por segundo, menos de lo que
    haría una persona navegándolo. Subir los hilos no apura al sitio, evita
    que el programa se quede esperando de brazos cruzados.

    Se puede cortar y seguir después: cada uno se guarda apenas llega.
    """
    import time
    from concurrent.futures import ThreadPoolExecutor

    # Pendiente es el que NO se visitó todavía, no el que no tiene datos.
    # Antes se preguntaba por lugar y etiquetas vacíos, y como la mayoría
    # de las páginas del Kremlin no traen ninguno de los dos, esos
    # discursos quedaban pendientes para siempre: el programa los volvía a
    # pedir una y otra vez y avanzaba una fracción de lo que parecía.
    donde = "es_putin=1"
    if not rehacer:
        donde += " AND enriquecido IS NULL"
    pendientes = bd.con.execute(
        f"SELECT COUNT(*) FROM discursos WHERE {donde}").fetchone()[0]
    _avisar(avisar, "arranque", {"pendientes": pendientes})

    comenzo = time.time()
    tope = comenzo + horas * 3600 if horas else None
    hechos = con_lugar = con_etiquetas = 0
    fallos: list[dict] = []
    motivo = "no quedaba nada más"
    # El tope sube a 24 porque el freno ya no son los hilos sino el ritmo
    # global de kremlin.RITMO_MAXIMO: más hilos contra un sitio lento no
    # significan más pedidos por segundo, significan menos tiempo perdido
    # esperando.
    hilos = max(1, min(24, int(hilos)))

    def traer(fila):
        try:
            return fila, kremlin.enriquecer(fila["id"], pausa=pausa), None
        except Exception as e:                       # red, 404, lo que sea
            return fila, None, e

    with ThreadPoolExecutor(max_workers=hilos) as pool:
        while True:
            if tope and time.time() >= tope:
                motivo = "se cumplió el tiempo"
                break
            tanda = bd.con.execute(
                f"SELECT id, titulo_es, titulo_en FROM discursos "
                f"WHERE {donde} ORDER BY fecha DESC, id DESC LIMIT ?",
                (hilos,)).fetchall()
            if not tanda:
                break
            for fila, extra, error in pool.map(traer, tanda):
                if error is not None:
                    fallos.append({"id": fila["id"], "detalle": str(error)})
                    bd.anotar("enriquecer_error", f"id {fila['id']}: {error}")
                    # Visitado igual: si no se anota, la tanda se traba
                    # siempre en el mismo discurso.
                    bd.actualizar(fila["id"], enriquecido=db_ahora())
                    continue
                lugar = traducir_lugar(extra["lugar"])
                etiquetas = extra["etiquetas"]
                bd.actualizar(fila["id"], lugar=lugar,
                              etiquetas=json.dumps(etiquetas, ensure_ascii=False),
                              enriquecido=db_ahora())
                hechos += 1
                con_lugar += 1 if lugar else 0
                con_etiquetas += 1 if etiquetas else 0
                transcurrido = time.time() - comenzo
                ritmo = hechos / transcurrido if transcurrido > 0 else 0
                _avisar(avisar, "uno", {
                    "id": fila["id"], "hechos": hechos, "de": pendientes,
                    "lugar": lugar, "etiquetas": len(etiquetas),
                    "titulo": fila["titulo_es"] or fila["titulo_en"] or "",
                    "faltan_horas": ((pendientes - hechos) / ritmo / 3600)
                                    if ritmo > 0 else 0,
                })
            if len(fallos) >= 20:
                motivo = "demasiados errores"
                break

    quedan = bd.con.execute(
        f"SELECT COUNT(*) FROM discursos WHERE {donde}").fetchone()[0]
    return {"hechos": hechos, "con_lugar": con_lugar,
            "con_etiquetas": con_etiquetas, "quedan": quedan,
            "fallos": fallos, "motivo": motivo,
            "minutos": (time.time() - comenzo) / 60}


def traducir_copetes(bd: Base, avisar=None, horas: float = 0.0) -> dict:
    """Traduce solo el copete (el arranque) de cada discurso.

    Es la pasada corta: el copete es lo que se ve en la lista y en el
    buscador, así que con esto el archivo entero queda en español para
    mirar y buscar, aunque el cuerpo de cada discurso siga en inglés
    hasta que alguien lo abra. Son unos 3,6 millones de caracteres
    contra 79 del archivo completo: horas en vez de noches.
    """
    import time

    traductor = obtener()
    listo, motivo = traductor.disponible()
    if not listo:
        raise ErrorDeTraduccion(motivo)

    pendientes = bd.con.execute(
        "SELECT COUNT(*) FROM discursos WHERE copete_en<>'' "
        "AND (copete_es IS NULL OR copete_es='')").fetchone()[0]
    _avisar(avisar, "arranque", {"pendientes": pendientes})

    comenzo = time.time()
    tope = comenzo + horas * 3600 if horas else None
    hechos, fallos = 0, []
    motivo_corte = "no quedaba nada más"

    while True:
        if tope and time.time() >= tope:
            motivo_corte = "se cumplió el tiempo"
            break
        fila = bd.con.execute(
            "SELECT id, copete_en FROM discursos WHERE copete_en<>'' "
            "AND (copete_es IS NULL OR copete_es='') "
            "ORDER BY fecha DESC LIMIT 1").fetchone()
        if not fila:
            break
        try:
            es = traductor.traducir_uno(fila["copete_en"]).strip()
            # Un copete vacío volvería a entrar en la próxima vuelta y
            # dejaría el programa girando sobre el mismo discurso.
            bd.actualizar(fila["id"], copete_es=es or fila["copete_en"])
            hechos += 1
            _avisar(avisar, "copete", {"id": fila["id"], "hechos": hechos,
                                       "de": pendientes})
        except ErrorDeTraduccion as e:
            fallos.append({"id": fila["id"], "detalle": str(e)})
            bd.anotar("copete_error", f"id {fila['id']}: {e}")
            if len(fallos) >= 3:
                motivo_corte = "falló tres veces seguidas"
                break

    quedan = bd.con.execute(
        "SELECT COUNT(*) FROM discursos WHERE copete_en<>'' "
        "AND (copete_es IS NULL OR copete_es='')").fetchone()[0]
    return {"hechos": hechos, "quedan": quedan, "fallos": fallos,
            "motivo": motivo_corte, "minutos": (time.time() - comenzo) / 60}


def traducir_archivo_completo(
    bd: Base,
    avisar=None,
    horas: float = 0.0,
    desde_anio: str = "",
    max_palabras: int = 0,
) -> dict:
    """Traduce todo lo que falte, del más nuevo al más viejo.

    Pensado para dejarlo corriendo de noche: se puede cortar con Ctrl+C y
    seguir después, porque cada discurso se guarda apenas termina. Con
    `horas` se corta solo al cumplirse ese tiempo.
    """
    import time

    traductor = obtener()
    listo, motivo = traductor.disponible()
    if not listo:
        raise ErrorDeTraduccion(motivo)

    condiciones = ["es_putin=1", "(bloques_es IS NULL OR length(bloques_es)<=2)",
                   "palabras>0",
                   "(motor_es IS NULL OR motor_es NOT LIKE 'falló:%')"]
    args: list = []
    if desde_anio:
        condiciones.append("substr(fecha,1,4)>=?")
        args.append(str(desde_anio))
    if max_palabras:
        condiciones.append("palabras<=?")
        args.append(int(max_palabras))
    sql_donde = " AND ".join(condiciones)

    fila = bd.con.execute(
        f"SELECT COUNT(*) n, COALESCE(SUM(palabras),0) p FROM discursos "
        f"WHERE {sql_donde}",
        args,
    ).fetchone()
    pendientes, palabras_pendientes = fila["n"], fila["p"]

    comenzo = time.time()
    limite = comenzo + horas * 3600 if horas else None
    hechos = palabras_hechas = 0
    fallos: list[dict] = []
    _avisar(avisar, "arranque", {"pendientes": pendientes,
                                 "palabras": palabras_pendientes})

    while True:
        if limite and time.time() >= limite:
            motivo_corte = "se cumplió el tiempo"
            break
        siguiente = bd.con.execute(
            f"SELECT id, titulo_en, palabras FROM discursos WHERE {sql_donde} "
            f"ORDER BY fecha DESC, id DESC LIMIT 1",
            args,
        ).fetchone()
        if not siguiente:
            motivo_corte = "no quedó nada pendiente"
            break
        try:
            traducir_discurso(bd, siguiente["id"], traductor)
            hechos += 1
            palabras_hechas += siguiente["palabras"]
        except ErrorDeTraduccion as e:
            fallos.append({"id": siguiente["id"], "detalle": str(e)})
            bd.anotar("traduccion_error", f"id {siguiente['id']}: {e}")
            # Se marca para que la consulta de arriba ya no lo devuelva: si no,
            # el mismo discurso roto se repite y arruina toda la tanda.
            bd.actualizar(siguiente["id"], motor_es=f"falló: {str(e)[:80]}")
            if len(fallos) >= 5:
                motivo_corte = "demasiados errores seguidos"
                break
            continue
        transcurrido = time.time() - comenzo
        ritmo = palabras_hechas / transcurrido if transcurrido > 0 else 0
        faltan = max(0, palabras_pendientes - palabras_hechas)
        _avisar(
            avisar,
            "discurso",
            {
                "id": siguiente["id"],
                "titulo": siguiente["titulo_en"],
                "palabras": siguiente["palabras"],
                "hechos": hechos,
                "de": pendientes,
                "ritmo": ritmo,
                "faltan_horas": (faltan / ritmo / 3600) if ritmo > 0 else 0,
                "transcurrido": transcurrido,
            },
        )

    restantes = bd.con.execute(
        f"SELECT COUNT(*) FROM discursos WHERE {sql_donde}", args
    ).fetchone()[0]
    resumen = {
        "traducidos": hechos,
        "palabras": palabras_hechas,
        "pendientes": restantes,
        "fallos": fallos,
        "motivo": motivo_corte,
        "minutos": round((time.time() - comenzo) / 60, 1),
    }
    bd.anotar("traducir_todo", str(resumen)[:400])

    # Avisar que terminó: la tanda puede durar horas y nadie está mirando.
    try:
        from . import alertas
        if hechos or resumen["pendientes"]:
            titulo_aviso = (
                "Traducción terminada" if not resumen["pendientes"]
                else "Tanda de traducción terminada"
            )
            cuerpo = (
                f"{hechos} discursos traducidos en {resumen['minutos']:.0f} minutos.\n"
                f"Quedan {resumen['pendientes']} sin traducir."
            )
            if resumen["pendientes"]:
                cuerpo += "\nVolvé a ejecutar TRADUCIR_DE_NOCHE.bat para seguir."
            alertas.aviso_escritorio(titulo_aviso, cuerpo)
            cfg_aviso = config.leer()
            if cfg_aviso.get("alerta_telegram_token"):
                alertas.telegram(f"<b>{titulo_aviso}</b>\n{cuerpo}", cfg_aviso)
    except Exception as e:
        bd.anotar("aviso_error", str(e))
    return resumen


def importar_traducciones(bd: Base, datos: list[dict]) -> dict:
    """Carga traducciones hechas por fuera (por ejemplo, pegadas desde un chat).

    Formato aceptado por discurso:
      {"id": 81305, "titulo_es": "...", "parrafos": ["...", "..."]}
    Los párrafos tienen que venir en el mismo orden y cantidad que el original.
    """
    cargados, rechazados = 0, []
    for item in datos:
        try:
            id_ = int(item["id"])
        except (KeyError, TypeError, ValueError):
            rechazados.append({"id": item.get("id"), "motivo": "id inválido"})
            continue
        d = bd.uno(id_)
        if not d:
            rechazados.append({"id": id_, "motivo": "no está en el archivo"})
            continue
        parrafos = item.get("parrafos") or []
        indices = [
            i
            for i, b in enumerate(d["bloques"])
            if b.get("clase") != "corte" and (b.get("texto") or "").strip()
        ]
        if len(parrafos) != len(indices):
            rechazados.append(
                {
                    "id": id_,
                    "motivo": f"vinieron {len(parrafos)} párrafos y hacen falta "
                    f"{len(indices)}",
                }
            )
            continue
        bloques_es = [dict(b) for b in d["bloques"]]
        for i, texto in zip(indices, parrafos):
            bloques_es[i]["texto"] = texto
        bd.actualizar(
            id_,
            bloques_es=bloques_es,
            titulo_es=(item.get("titulo_es") or d.get("titulo_es")),
            motor_es=item.get("motor") or "importado",
            fecha_es=datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        )
        cargados += 1
    return {"cargados": cargados, "rechazados": rechazados}


def pedido_de_traduccion(bd: Base, id_: int) -> dict:
    """Arma el paquete para traducir un discurso afuera y volver a importarlo."""
    d = bd.uno(id_)
    if not d:
        raise ValueError(f"No existe el discurso {id_}.")
    parrafos = [
        b["texto"]
        for b in d["bloques"]
        if b.get("clase") != "corte" and (b.get("texto") or "").strip()
    ]
    return {
        "id": id_,
        "titulo_en": d["titulo_en"],
        "fecha": d["fecha"],
        "url": d["url"],
        "cantidad_parrafos": len(parrafos),
        "parrafos": parrafos,
    }
