"""Línea de comandos de VERBOSTROIKA."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import traceback
import urllib.error
from datetime import datetime
from pathlib import Path

from . import alertas, archivo, config, publicar, servidor
from .db import Base
from .fuentes import kremlin
from .temas import clasificador
from .texto import bloques_a_texto
from .traduccion import ErrorDeTraduccion, MOTORES, obtener

ANCHO = 78

# ------------------------------------------------- corridas sin ventana
#
# La tarea programada de Windows corre el programa con pythonw.exe, que es
# el Python sin ventana: no abre una consola negra cada dos horas, que es
# justo lo que uno quiere de una tarea automática. El problema es que sin
# consola `sys.stdout` y `sys.stderr` valen None, y entonces CUALQUIER cosa
# que quiera escribir -- un print del programa, o un aviso que imprima por
# su cuenta una biblioteca como el traductor -- revienta con AttributeError
# y mata la corrida en el lugar donde estaba. El discurso ya quedó guardado
# y lo que venía después (el lugar, la traducción) no se hace, sin que
# quede un solo renglón explicando nada.
#
# Así que cuando no hay consola la salida se desvía a datos/CORRIDAS.txt.
# Eso arregla el corte, porque ya hay dónde escribir, y además deja el
# rastro de cada corrida automática: cuándo arrancó, qué hizo y, si algo
# falla, el error completo.
ARCHIVO_CORRIDAS = config.CARPETA_DATOS / "CORRIDAS.txt"
TOPE_CORRIDAS = 1_000_000   # 1 MB; más que eso se recorta
COLA_CORRIDAS = 200_000     # lo que se conserva al recortar

_sin_consola = False


def _hay_consola() -> bool:
    """¿Se puede escribir en la salida? Con pythonw.exe no."""
    for flujo in (sys.stdout, sys.stderr):
        if flujo is None:
            return False
        if getattr(flujo, "closed", False):
            return False
    return True


def _recortar_corridas() -> None:
    """Deja el archivo en un tamaño razonable, conservando lo último."""
    try:
        if ARCHIVO_CORRIDAS.stat().st_size <= TOPE_CORRIDAS:
            return
        with open(ARCHIVO_CORRIDAS, "rb") as f:
            f.seek(-COLA_CORRIDAS, os.SEEK_END)
            cola = f.read()
        cola = cola.split(b"\n", 1)[-1]  # no cortar un renglón por la mitad
        with open(ARCHIVO_CORRIDAS, "wb") as f:
            f.write(b"[... se recorto lo mas viejo de este archivo ...]\n")
            f.write(cola)
    except OSError:
        pass


def _desviar_salida_si_no_hay_consola() -> None:
    """Manda la salida a datos/CORRIDAS.txt cuando no hay consola."""
    global _sin_consola
    if _hay_consola():
        return
    try:
        config.CARPETA_DATOS.mkdir(parents=True, exist_ok=True)
        _recortar_corridas()
        f = open(ARCHIVO_CORRIDAS, "a", encoding="utf-8", errors="replace",
                 buffering=1)
    except OSError:
        # Si ni eso se puede, al menos que escribir no mate la corrida.
        f = open(os.devnull, "w", encoding="utf-8")
    sys.stdout = f
    sys.stderr = f
    _sin_consola = True


def titulo(texto: str) -> None:
    print()
    print("=" * ANCHO)
    print(f" {texto}")
    print("=" * ANCHO)


def _miles(n) -> str:
    try:
        return f"{int(n):,}".replace(",", ".")
    except (TypeError, ValueError):
        return str(n)


# ----------------------------------------------------------------- comandos
def cmd_estado(args) -> int:
    with Base() as bd:
        e = bd.estado()
    cfg = config.leer()
    traductor = obtener(cfg)
    listo, motivo = traductor.disponible()
    titulo(f"{config.NOMBRE} {config.VERSION}")
    print(f"  Discursos en el archivo    {_miles(e['total'])}")
    print(f"  Con Putin hablando         {_miles(e['de_putin'])}")
    print(f"  Traducidos al español      {_miles(e['traducidos'])}")
    print(f"  Sin leer (nuevos)          {_miles(e['nuevos'])}")
    print(f"  Período                    {e['desde'] or '—'} a {e['hasta'] or '—'}")
    print(f"  Palabras archivadas        {_miles(e['palabras'])}")
    print(f"  Última actualización       {e['ultima_actualizacion'] or 'nunca'}")
    if not e["ingesta_completa"]:
        print(
            f"  Bajada del archivo         incompleta "
            f"(página {e['ingesta_pagina'] or 0} de {e['ingesta_paginas'] or '?'})"
        )
    else:
        print("  Bajada del archivo         completa")
    print(f"  Búsqueda avanzada          {'sí' if e['busqueda_avanzada'] else 'no'}")
    print(f"  Traductor                  {traductor.etiqueta}")
    if not listo:
        print(f"                             {motivo}")
    print(f"  Carpeta de datos           {config.CARPETA_DATOS}")
    return 0


def cmd_bajar(args) -> int:
    titulo("Bajando el archivo del Kremlin")
    with Base() as bd:
        paginas = bd.marca("ingesta_paginas")
    print(f"  Son {paginas or 'unas 555'} páginas de feed, 20 discursos cada una.")
    print("  Se puede cortar con Ctrl+C y después retomar con el mismo comando.")
    print()
    comenzo = time.time()

    def avisar(clase, datos):
        if clase == "inicio":
            print(f"  Desde la página {datos['desde']} hasta la {datos['hasta']}.")
            return
        if clase == "error":
            print(f"  ! página {datos['pagina']}: {datos['detalle']}")
            return
        hechas = datos["pagina"]
        de = datos["de"]
        transcurrido = time.time() - comenzo
        print(
            f"\r  página {hechas}/{de} · {datos['altas']} nuevos · "
            f"{datos['actualizados']} actualizados · "
            f"{int(transcurrido)}s transcurridos   ",
            end="",
            flush=True,
        )

    with Base() as bd:
        try:
            r = archivo.ingestar(
                bd,
                desde_pagina=args.desde,
                hasta_pagina=args.hasta,
                avisar=avisar,
                reiniciar=args.reiniciar,
                hilos=args.hilos,
            )
        except KeyboardInterrupt:
            print("\n  Cortado. Volvé a ejecutar el mismo comando para seguir.")
            return 1
        except kremlin.ErrorDeFuente as e:
            print(f"\n  No se pudo llegar al sitio del Kremlin: {e}")
            print("  Revisá tu conexión y volvé a intentar.")
            return 2
        print()
        print(
            f"  Listo: {r['altas']} nuevos, {r['actualizados']} actualizados, "
            f"{r['fallos']} con problemas."
        )
        if args.tipos:
            titulo("Etiquetando el tipo de cada transcripción")

            def avisar_tipos(clase, datos):
                print(
                    f"\r  {datos['subseccion']}: página {datos['pagina']}/"
                    f"{datos['de']}      ",
                    end="",
                    flush=True,
                )

            t = archivo.pasada_de_tipos(bd, avisar=avisar_tipos, hilos=args.hilos)
            print(f"\n  {t['etiquetados']} etiquetas puestas.")
    return 0


def cmd_actualizar(args) -> int:
    with Base() as bd:
        try:
            r = archivo.actualizar(bd)
        except kremlin.ErrorDeFuente as e:
            print(f"No se pudo consultar el feed: {e}")
            return 2
    if not r["nuevos"]:
        print("Sin novedades: no hay discursos nuevos.")
        return 0
    print(f"{r['nuevos']} discurso(s) nuevo(s), {r['traducidos']} traducido(s):")
    for d in r["detalle"]:
        marca = "" if d["es_putin"] else "  (no habla Putin)"
        # El título en español si ya quedó traducido, que es lo normal, y
        # el inglés solo si todavía no. Antes mostraba siempre el inglés
        # aunque el discurso hubiera entrado traducido.
        nombre = d.get("titulo_es") or d["titulo_en"]
        falta = "" if d.get("traducido", True) else "  (sin traducir todavía)"
        print(f"  [{d['fecha']}] {nombre}{marca}{falta}")
    if args.avisar:
        aviso = alertas.avisar_de_nuevos(
            [d for d in r["detalle"] if d["es_putin"]] or r["detalle"]
        )
        print(f"Aviso: {json.dumps(aviso, ensure_ascii=False)[:300]}")
    return 0


def cmd_clasificar(args) -> int:
    titulo("Clasificando por temática")

    def avisar(clase, datos):
        print(f"\r  {datos['hechos']}/{datos['de']}      ", end="", flush=True)

    with Base() as bd:
        r = archivo.clasificar_todo(bd, avisar=avisar, solo_faltantes=not args.todo)
    print(f"\n  {r['clasificados']} discursos clasificados (léxico {r['version']}).")
    return 0


class SinSuspender:
    """Mientras esto esté abierto, Windows no suspende la máquina.

    Es lo que hace falta para dejar la traducción toda la noche: la
    pantalla se puede apagar, pero el equipo tiene que seguir trabajando.
    No cambia ninguna configuración de Windows; es un pedido que vale solo
    mientras el programa corre y se suelta solo al terminar, aunque se
    corte con Ctrl+C o se cierre la ventana. En Linux y en Mac no hace
    nada: la traducción anda igual.
    """

    CONTINUO = 0x80000000
    SISTEMA = 0x00000001

    def __init__(self) -> None:
        self.puesto = False

    def __enter__(self):
        if sys.platform != "win32":
            return self
        try:
            import ctypes
            ok = ctypes.windll.kernel32.SetThreadExecutionState(
                self.CONTINUO | self.SISTEMA)
            self.puesto = bool(ok)
        except Exception:
            self.puesto = False
        return self

    def __exit__(self, *_):
        if not self.puesto:
            return
        try:
            import ctypes
            ctypes.windll.kernel32.SetThreadExecutionState(self.CONTINUO)
        except Exception:
            pass


def _correr_copetes(bd, horas: float = 0.0) -> dict:
    """La pasada de los copetes, con su barra de avance."""
    def avisar(clase, d):
        if clase == "arranque":
            print(f"  Resúmenes por traducir: {_miles(d['pendientes'])}.")
            return
        print(f"\r  {d['hechos']}/{d['de']} resúmenes", end="", flush=True)

    r = archivo.traducir_copetes(bd, avisar=avisar, horas=horas)
    print(f"\r  Resúmenes traducidos ahora: {_miles(r['hechos'])} "
          f"en {r['minutos']:.0f} minutos. Quedan {_miles(r['quedan'])}.")
    for f in r["fallos"]:
        print(f"    falló el {f['id']}: {f['detalle']}")
    return r


def cmd_enriquecer(args) -> int:
    """Trae el lugar y las etiquetas oficiales de los discursos viejos."""
    titulo("Trayendo el lugar y las etiquetas del Kremlin")
    print("  Esto lee la página de cada discurso en kremlin.ru y guarda el")
    print("  lugar y las etiquetas oficiales (personas, países, temas).")
    print(f"  Pide {args.hilos} páginas a la vez, a menos de un pedido por")
    print("  segundo en total, para no castigar el sitio.")
    print("  Se puede cortar con Ctrl+C: lo traído queda guardado.")
    print()

    def avisar(clase, d):
        if clase == "arranque":
            print(f"  Faltan {_miles(d['pendientes'])} discursos.\n")
            return
        marca = d["lugar"] or "sin lugar"
        if d["etiquetas"]:
            marca += f" · {d['etiquetas']} etiq."
        print(f"\r  {d['hechos']}/{d['de']} · {marca[:26]:28} · "
              f"faltan ~{d['faltan_horas']:.1f} h · {d['titulo'][:30]:32}",
              end="", flush=True)

    with Base() as bd:
        with SinSuspender() as vigilia:
            if vigilia.puesto:
                print("  Mientras esto corra, Windows no se va a suspender.\n")
            r = archivo.enriquecer_archivo(
                bd, avisar=avisar, horas=args.horas or 0,
                rehacer=bool(getattr(args, "rehacer", False)),
                hilos=args.hilos)
    print("\n")
    print(f"  Listos ahora: {_miles(r['hechos'])} en {r['minutos']:.0f} minutos.")
    print(f"  Con lugar: {_miles(r['con_lugar'])} · "
          f"con etiquetas: {_miles(r['con_etiquetas'])}")
    print(f"  Quedan: {_miles(r['quedan'])}. Cortó porque {r['motivo']}.")
    for f in r["fallos"][:5]:
        print(f"    falló el {f['id']}: {f['detalle'][:70]}")
    return 0


def cmd_copetes(args) -> int:
    """Traduce solo los resúmenes: el archivo entero en español, rápido."""
    traductor = obtener()
    listo, motivo = traductor.disponible()
    if not listo:
        print(f"El traductor no está listo: {motivo}")
        return 2
    titulo("Traduciendo los resúmenes de la lista")
    print(f"  Motor: {traductor.etiqueta}")
    print("  Esto es lo que se lee en la lista y en el buscador. El cuerpo")
    print("  de cada discurso se traduce aparte, al abrirlo o de noche.")
    print()
    with Base() as bd:
        try:
            r = _correr_copetes(bd, horas=getattr(args, "horas", 0) or 0)
        except ErrorDeTraduccion as e:
            print(f"  No se pudo traducir: {e}")
            return 2
    return 0 if not r["fallos"] else 1


def cmd_traducir(args) -> int:
    traductor = obtener()
    listo, motivo = traductor.disponible()
    if not listo:
        print(f"El traductor no está listo: {motivo}")
        return 2
    with Base() as bd:
        if getattr(args, "todo", False):
            horas = args.horas or 0
            titulo("Traduciendo todo el archivo al español")
            print(f"  Motor: {traductor.etiqueta}")
            print("  Se traduce el discurso completo, del más nuevo al más "
                  "viejo.")
            if horas:
                print(f"  Corta solo cuando pasen {horas} horas.")
            print("  Se puede cortar con Ctrl+C: lo traducido queda guardado.")
            print()

            def avisar(clase, d):
                if clase == "arranque":
                    print(f"  Faltan {_miles(d['pendientes'])} discursos "
                          f"({_miles(d['palabras'])} palabras).\n")
                    return
                faltan = d["faltan_horas"]
                print(
                    f"\r  {d['hechos']}/{d['de']} · {_miles(d['palabras'])} pal. · "
                    f"{d['ritmo']:.0f} pal/seg · faltan ~{faltan:.1f} h · "
                    f"{d['titulo'][:34]:36}",
                    end="",
                    flush=True,
                )

            try:
                with SinSuspender() as vigilia:
                    if vigilia.puesto:
                        print("  Mientras esto corra, Windows no se va a "
                              "suspender. La pantalla sí se puede apagar.\n")
                    r = archivo.traducir_archivo_completo(
                        bd, avisar=avisar, horas=horas,
                        desde_anio=args.desde_anio or "",
                    )
            except ErrorDeTraduccion as e:
                print(f"\n  No se pudo traducir: {e}")
                return 2
            print("\n")
            print(f"  Traducidos ahora: {_miles(r['traducidos'])} "
                  f"({_miles(r['palabras'])} palabras) en {r['minutos']} minutos.")
            print(f"  Quedan pendientes: {_miles(r['pendientes'])}.")
            print(f"  Terminó porque {r['motivo']}.")
            for f in r["fallos"]:
                print(f"  ! {f['id']}: {f['detalle'][:120]}")
            return 0 if not r["fallos"] else 1

        if args.id:
            d = bd.uno(args.id)
            if not d:
                print(f"No existe el discurso {args.id} en el archivo.")
                return 2
            print(f"Traduciendo con {traductor.etiqueta}: {d['titulo_en']}")
            print(f"  {d['palabras']} palabras. Puede tardar un rato.")

            def avisar(hechos, total):
                print(f"\r  párrafos: {hechos}/{total}   ", end="", flush=True)

            try:
                r = archivo.traducir_discurso(bd, args.id, traductor, avisar=avisar)
            except ErrorDeTraduccion as e:
                print(f"\n  No se pudo traducir: {e}")
                return 2
            print(f"\n  Listo: {r['parrafos']} párrafos.")
            return 0

        cantidad = args.lote or 10
        print(f"Traduciendo los {cantidad} discursos más recientes sin traducir…")

        def avisar_lote(clase, datos):
            print(f"  [{datos['hechos']}/{datos['de']}] {datos['titulo'][:60]}")

        try:
            r = archivo.traducir_lote(bd, cantidad, avisar=avisar_lote)
        except ErrorDeTraduccion as e:
            print(f"No se pudo traducir: {e}")
            return 2
        print(f"Traducidos: {r['traducidos']}. Fallos: {len(r['fallos'])}.")
        for f in r["fallos"]:
            print(f"  ! {f['id']}: {f['detalle']}")
    return 0


def cmd_titulos(args) -> int:
    if getattr(args, "rehacer", False):
        titulo("Rehaciendo los títulos con las reglas nuevas")
        def avisar(clase, d):
            print(f"\r  mirados {d['hechos']}/{d['de']}      ",
                  end="", flush=True)
        with Base() as bd:
            r = archivo.rehacer_titulos(bd, avisar=avisar,
                                        probar=args.probar)
        print()
        if args.probar:
            print(f"  Cambiarían {_miles(r['cambios'])} de "
                  f"{_miles(r['mirados'])} títulos. No se tocó nada.")
        else:
            print(f"  {_miles(r['cambios'])} títulos rehechos, de "
                  f"{_miles(r['mirados'])} mirados.")
        for m in r["muestra"][:10]:
            print(f"\n    antes:   {m['antes']}")
            print(f"    después: {m['despues']}")
        if r["cambios"] > len(r["muestra"]):
            print(f"\n  (se muestran {min(10, len(r['muestra']))} de "
                  f"{_miles(r['cambios'])})")
        return 0
    if not args.solo_reglas:
        traductor = obtener()
        listo, motivo = traductor.disponible()
        if not listo and not args.todos:
            print(f"El traductor no está listo: {motivo}")
            return 2
    if args.todos:
        titulo("Traduciendo todos los títulos")
        def avisar(clase, d):
            print(f"\r  {d['hechos']}/{d['de']}      ", end="", flush=True)
        with Base() as bd:
            r = archivo.traducir_todos_los_titulos(
                bd, avisar=avisar, usar_motor=not args.solo_reglas)
        print(f"\n  {_miles(r['traducidos'])} títulos traducidos.")
        if r.get("error"):
            print(f"  ! se cortó: {r['error']}")
            return 1
        return 0
    with Base() as bd:
        filas = bd.buscar(por_pagina=args.cantidad, pagina=1)["items"]
        hechos = archivo.traducir_titulos(bd, [f["id"] for f in filas], traductor)
    print(f"{hechos} títulos traducidos.")
    return 0


def cmd_reparar_ingles(args) -> int:
    """Arregla lo que el traductor dejó en inglés en discursos ya traducidos.

    Son tres cosas distintas: los vocativos ("Colleagues,"), las oraciones
    que el motor copió tal cual, y el cargo del orador, que nunca pasó por
    el traductor. Se puede cortar con Ctrl+C: la próxima vez sigue donde
    quedó.
    """
    from . import reparar_todo

    traductor = obtener()
    listo, motivo = traductor.disponible()
    if not listo:
        print(f"El traductor no está listo: {motivo}")
        print("Corré primero INSTALAR_TRADUCTOR_SIN_INTERNET.bat")
        return 2

    titulo("Probando el arreglo" if args.probar else "Arreglando lo que quedó en inglés")
    if not args.probar:
        print("  Esto puede tardar. Se puede cortar con Ctrl+C y seguir después.\n")

    def avisar(_clase, d):
        print(f"\r  mirados {_miles(d['hechos'])}/{_miles(d['de'])}  "
              f"arreglados {_miles(d['cambiados'])}      ", end="", flush=True)

    # Si el motor falla en una oración puntual, se deja esa oración como
    # está y la pasada sigue. Cortar todo por una sola sería peor.
    memoria: dict[str, str] = {}

    def traducir(texto: str) -> str:
        if texto in memoria:
            return memoria[texto]
        try:
            salida = traductor.traducir_uno(texto)
        except Exception:
            salida = texto
        if len(memoria) < 100_000:
            memoria[texto] = salida
        return salida

    with Base() as bd:
        r = reparar_todo.reparar_base(
            bd, traducir, avisar=avisar, probar=args.probar,
            limite=args.limite, desde_cero=args.desde_cero)
    print()
    print(f"  discursos mirados:   {_miles(r['mirados'])}")
    print(f"  discursos arreglados:{_miles(r['cambiados'])}")
    print(f"  vocativos:           {_miles(r.get('vocativos', 0))}")
    print(f"  oraciones en inglés: {_miles(r.get('oraciones', 0))}")
    print(f"  cargos del orador:   {_miles(r.get('cargos', 0))}")
    print(f"  títulos:             {_miles(r.get('titulos', 0))}")
    print(f"  signos de apertura:  {_miles(r.get('signos', 0))}")
    if r.get("sin_arreglo"):
        print(f"  oraciones que el traductor no pudo: "
              f"{_miles(r['sin_arreglo'])} (quedan en inglés)")
    for m in r.get("muestra", [])[:8]:
        print(f"\n    {m['que']} del {m['id']}")
        print(f"      antes:   {m['antes'][:90]}")
        print(f"      después: {m['despues'][:90]}")
    if args.probar:
        print("\n  No se tocó nada.")
    else:
        print("\n  Para verlo en el celular corré después "
              "PUBLICAR_PARA_EL_CELULAR.bat")
    return 0


def cmd_configurar(args) -> int:
    cambios = {}
    if args.motor:
        if args.motor not in MOTORES:
            print(f"Motor desconocido. Opciones: {', '.join(MOTORES)}")
            return 2
        cambios["motor_traduccion"] = args.motor
    if args.motor_nuevos:
        if args.motor_nuevos not in MOTORES:
            print(f"Motor desconocido. Opciones: {', '.join(MOTORES)}")
            return 2
        cambios["motor_nuevos"] = args.motor_nuevos
    if args.clave:
        # La clave es del motor que se esté tocando en este mismo comando.
        motor = (args.motor or args.motor_nuevos
                 or config.leer().get("motor_traduccion"))
        if motor == "deepl":
            cambios["clave_deepl"] = args.clave
        elif motor == "claude":
            cambios["clave_anthropic"] = args.clave
        else:
            print("La clave es solo para los motores 'deepl' y 'claude'.")
            return 2
    if args.telegram_token:
        cambios["alerta_telegram_token"] = args.telegram_token
    if args.telegram_chat:
        cambios["alerta_telegram_chat"] = args.telegram_chat
    if args.puerto:
        cambios["puerto"] = args.puerto
    if args.red is not None:
        cambios["escuchar_en_red_local"] = bool(args.red)
    if not cambios:
        cfg = config.leer()
        titulo("Configuración")
        print(f"  Motor del archivo     {cfg['motor_traduccion']}")
        print(f"  Motor de los nuevos   {cfg.get('motor_nuevos', '(el mismo)')}")
        print(f"  Clave DeepL           {'puesta' if cfg['clave_deepl'] else 'falta'}")
        print(
            f"  Clave Anthropic       "
            f"{'puesta' if cfg['clave_anthropic'] else 'falta'}"
        )
        print(f"  Puerto                {cfg['puerto']}")
        print(
            f"  Aviso por Telegram    "
            f"{'configurado' if cfg['alerta_telegram_token'] else 'no'}"
        )
        print()
        print("  Motores disponibles:")
        for k, v in MOTORES.items():
            print(f"    {k:9} {v}")
        return 0
    config.guardar(cambios)
    print("Configuración guardada.")
    traductor = obtener()
    listo, motivo = traductor.disponible()
    print(f"Traductor: {traductor.etiqueta} — {'listo' if listo else motivo}")
    return 0


def cmd_servir(args) -> int:
    with Base() as bd:
        e = bd.estado()
    if not e["total"]:
        print("El archivo está vacío. Primero bajá los discursos:")
        print("   VERBOSTROIKA bajar --tipos")
        print()
    servidor.servir(puerto=args.puerto, abrir=not args.sin_abrir, en_red=args.red)
    return 0


def cmd_exportar(args) -> int:
    with Base() as bd:
        d = bd.uno(args.id)
    if not d:
        print(f"No existe el discurso {args.id}.")
        return 2
    idioma = args.idioma
    bloques = d["bloques_es"] if (idioma == "es" and d["bloques_es"]) else d["bloques"]
    if idioma == "es" and not d["bloques_es"]:
        print("  (no está traducido; se exporta el original en inglés)")
    titulo_doc = (d["titulo_es"] if idioma == "es" else None) or d["titulo_en"]
    partes = [
        titulo_doc,
        "",
        f"{d['fecha']}{(' · ' + d['lugar']) if d['lugar'] else ''}",
        f"Orador: {d['orador']}",
        "",
        bloques_a_texto(bloques),
        "",
        "—",
        f"{config.ATRIBUCION}",
        d["url"],
    ]
    config._asegurar_carpetas()
    destino = Path(args.salida) if args.salida else (
        config.CARPETA_SALIDA / f"{d['fecha']}_{d['id']}_{idioma}.txt"
    )
    destino.write_text("\n".join(partes), "utf-8")
    print(f"Escrito: {destino}")
    return 0


def cmd_pedido(args) -> int:
    with Base() as bd:
        try:
            p = archivo.pedido_de_traduccion(bd, args.id)
        except ValueError as e:
            print(e)
            return 2
    config._asegurar_carpetas()
    destino = config.CARPETA_SALIDA / f"pedido_traduccion_{args.id}.json"
    destino.write_text(json.dumps(p, ensure_ascii=False, indent=1), "utf-8")
    print(f"Escrito: {destino}")
    print(f"  {p['cantidad_parrafos']} párrafos para traducir.")
    print("  Cuando tengas la traducción, cargala con:")
    print(f"    VERBOSTROIKA importar archivo_con_la_traduccion.json")
    return 0


def cmd_importar(args) -> int:
    ruta = Path(args.archivo)
    if not ruta.is_file():
        print(f"No encuentro el archivo {ruta}.")
        return 2
    try:
        datos = json.loads(ruta.read_text("utf-8"))
    except ValueError as e:
        print(f"El archivo no es JSON válido: {e}")
        return 2
    if isinstance(datos, dict):
        datos = datos.get("items") or [datos]
    with Base() as bd:
        r = archivo.importar_traducciones(bd, datos)
    print(f"Cargadas: {r['cargados']}.")
    for x in r["rechazados"]:
        print(f"  ! {x['id']}: {x['motivo']}")
    return 0


def cmd_publicar(args) -> int:
    destino = Path(args.destino) if args.destino else (config.RAIZ / "sitio")
    titulo("Armando la copia para el celular")
    print(f"  Destino: {destino}")
    print("  Un archivo por discurso: el celular baja solo el que abrís.")
    print()

    def avisar(d):
        print(f"\r  {d['hechos']}/{d['de']} discursos      ", end="", flush=True)

    r = publicar.exportar(destino, avisar=avisar, desde_anio=args.desde_anio or "")
    print()
    print(f"  {_miles(r['discursos'])} discursos, "
          f"{_miles(r['traducidos'])} en español, {r['megas']} MB.")
    print()
    print("  Para publicarlo y poder instalarlo en el celular:")
    print("    1. Subí esta carpeta a un repositorio de GitHub.")
    print("    2. En el repositorio: Settings, Pages, Deploy from a branch,")
    print("       rama main y carpeta / (root).")
    print("    3. Abrí la dirección que te da GitHub desde el celular y elegí")
    print("       «Agregar a la pantalla de inicio».")
    return 0


def cmd_programar(args) -> int:
    """Crea la tarea de Windows que revisa si hay discursos nuevos."""
    if os.name != "nt":
        print("Este comando es para Windows. En otro sistema usá cron.")
        return 2
    ejecutable = Path(sys.executable)
    sin_consola = ejecutable.with_name("pythonw.exe")
    if sin_consola.exists():
        ejecutable = sin_consola
    raiz = config.RAIZ
    accion = f'"{ejecutable}" -m verbostroika actualizar --avisar'
    nombre = "VERBOSTROIKA - avisar discursos nuevos"
    if args.borrar:
        r = subprocess.run(
            ["schtasks", "/delete", "/tn", nombre, "/f"],
            capture_output=True, text=True
        )
        print(r.stdout.strip() or r.stderr.strip())
        return 0 if r.returncode == 0 else 2
    comando = [
        "schtasks", "/create", "/tn", nombre,
        "/tr", accion,
        "/sc", "hourly", "/mo", str(args.cada_horas),
        "/st", "08:05",
        "/f",
    ]
    r = subprocess.run(comando, capture_output=True, text=True, cwd=str(raiz))
    if r.returncode != 0:
        print("No se pudo crear la tarea programada:")
        print((r.stderr or r.stdout).strip()[:500])
        print()
        print("Probá abrir la consola como administrador y repetir, o usá el")
        print("Programador de tareas de Windows con esta acción:")
        print(f"   {accion}")
        print(f"   Iniciar en: {raiz}")
        return 2
    print(f"Tarea creada: revisa si hay discursos nuevos cada {args.cada_horas} h.")
    print("  Para ver o cambiarla: Programador de tareas de Windows.")
    print(f"  Para borrarla: VERBOSTROIKA programar-alertas --borrar")
    return 0


def cmd_probar_alerta(args) -> int:
    with Base() as bd:
        muestra = bd.nuevos(1)
    if not muestra:
        muestra = [
            {
                "id": 0,
                "fecha": time.strftime("%Y-%m-%d"),
                "titulo_en": "Prueba de aviso",
                "titulo_es": "Prueba de aviso de VERBOSTROIKA",
                "url": "http://en.kremlin.ru/events/president/transcripts",
            }
        ]
    r = alertas.avisar_de_nuevos(muestra)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0


def cmd_diagnostico(args) -> int:
    titulo("Diagnóstico")
    problemas = 0

    print("1. Python")
    print(f"   {sys.version.split()[0]} en {sys.executable}")
    if sys.version_info < (3, 10):
        print("   ! Hace falta Python 3.10 o más nuevo.")
        problemas += 1

    print("2. Carpetas")
    for carpeta in (config.CARPETA_DATOS, config.CARPETA_WEB):
        existe = carpeta.exists()
        print(f"   {'ok' if existe else '!!'} {carpeta}")
        problemas += 0 if existe else 1

    print("3. Base de datos")
    try:
        with Base() as bd:
            e = bd.estado()
            print(f"   ok {_miles(e['total'])} discursos; búsqueda avanzada: "
                  f"{'sí' if bd.fts else 'no (se usa búsqueda simple)'}")
            integridad = bd.con.execute("PRAGMA quick_check").fetchone()[0]
            print(f"   {'ok' if integridad == 'ok' else '!!'} integridad: {integridad}")
    except Exception as ex:
        print(f"   !! no se pudo abrir: {ex}")
        problemas += 1

    print("4. Conexión con kremlin.ru")
    try:
        crudo = kremlin.pedir(kremlin.ruta_feed(), pausa=0)
        entradas = kremlin.entradas_del_feed(crudo)
        print(f"   ok el feed respondió con {len(entradas)} entradas")
        if not entradas:
            print("   !! el feed vino vacío: puede haber cambiado el sitio")
            problemas += 1
        else:
            d = kremlin.armar_discurso(entradas[0])
            print(f"   ok última: [{d['fecha']}] {d['titulo_en'][:52]}")
            print(f"   {'ok' if d['bloques'] else '!!'} se leyeron "
                  f"{len(d['bloques'])} párrafos ({d['palabras']} palabras)")
            if not d["bloques"]:
                problemas += 1
            con_orador = [b for b in d["bloques"] if b.get("orador")]
            print(f"   {'ok' if con_orador else '!!'} se identificó el orador en "
                  f"{len(con_orador)} de {len(d['bloques'])} párrafos")
            paginas = kremlin.cantidad_de_paginas()
            print(f"   {'ok' if paginas > 100 else '!!'} el archivo tiene "
                  f"{paginas} páginas de feed")
            if paginas <= 100:
                print("   !! esperaba más de 500: puede haber cambiado el formato")
                problemas += 1
    except (kremlin.ErrorDeFuente, urllib.error.URLError) as ex:
        print(f"   !! sin acceso: {ex}")
        print("      Puede ser tu conexión, un corte del sitio o un bloqueo.")
        problemas += 1

    print("5. Clasificador temático")
    print(f"   ok léxico {clasificador.VERSION_TAXONOMIA} con "
          f"{len(clasificador.TEMAS)} temas y "
          f"{sum(len(t['terminos']) for t in clasificador.TEMAS)} términos")
    if not clasificador.TEMAS:
        print("   !! falta el archivo temas/taxonomia.py")
        problemas += 1

    print("6. Traductor")
    traductor = obtener()
    listo, motivo = traductor.disponible()
    print(f"   {'ok' if listo else '!!'} {traductor.etiqueta}: {motivo}")

    print("7. Avisos de Windows")
    if os.name == "nt":
        r = subprocess.run(
            ["schtasks", "/query", "/tn", "VERBOSTROIKA - avisar discursos nuevos"],
            capture_output=True, text=True,
        )
        if r.returncode == 0:
            print("   ok la tarea programada existe")
        else:
            print("   -- no hay tarea programada "
                  "(creala con: VERBOSTROIKA programar-alertas)")
    else:
        print("   -- no es Windows")

    print()
    if problemas:
        print(f"{problemas} problema(s) encontrado(s).")
        return 1
    print("Todo en orden.")
    return 0


# --------------------------------------------------------------------- menú
def principal(argv=None) -> int:
    _desviar_salida_si_no_hay_consola()
    p = argparse.ArgumentParser(
        prog="VERBOSTROIKA",
        description="Archivo de los discursos de Vladímir Putin, en español.",
    )
    sub = p.add_subparsers(dest="comando")

    s = sub.add_parser("estado", help="qué hay en el archivo")
    s.set_defaults(func=cmd_estado)

    s = sub.add_parser("bajar", help="bajar el archivo completo del Kremlin")
    s.add_argument("--desde", type=int, default=0, help="página del feed inicial")
    s.add_argument("--hasta", type=int, default=0, help="página del feed final")
    s.add_argument("--reiniciar", action="store_true", help="empezar de cero")
    s.add_argument("--hilos", type=int, default=1,
                   help="pedir varias páginas a la vez (hasta 6); útil con "
                        "conexión lenta")
    s.add_argument("--tipos", action="store_true",
                   help="además etiquetar el tipo de cada transcripción")
    s.set_defaults(func=cmd_bajar)

    s = sub.add_parser("actualizar", help="buscar discursos nuevos")
    s.add_argument("--avisar", action="store_true", help="mostrar el aviso de Windows")
    s.set_defaults(func=cmd_actualizar)

    s = sub.add_parser("clasificar", help="asignar temáticas")
    s.add_argument("--todo", action="store_true", help="rehacer todo el archivo")
    s.set_defaults(func=cmd_clasificar)

    s = sub.add_parser("traducir", help="traducir al español")
    s.add_argument("id", type=int, nargs="?", help="identificador del discurso")
    s.add_argument("--lote", type=int, help="traducir los N más recientes")
    s.add_argument("--todo", action="store_true",
                   help="traducir todo el archivo, del más nuevo al más viejo")
    s.add_argument("--horas", type=float, default=0,
                   help="cortar solo al cumplirse estas horas")
    s.add_argument("--desde-anio", dest="desde_anio",
                   help="traducir solo de ese año en adelante")
    s.set_defaults(func=cmd_traducir)

    s = sub.add_parser(
        "enriquecer",
        help="traer el lugar y las etiquetas oficiales de los discursos viejos")
    s.add_argument("--horas", type=float, default=0,
                   help="cortar solo al cumplirse estas horas")
    s.add_argument("--rehacer", action="store_true",
                   help="volver a pedirlos todos, incluso los que ya tienen")
    s.add_argument("--hilos", type=int, default=12,
                   help="cuántas páginas pedir a la vez (1 a 24, por omisión 12)")
    s.set_defaults(func=cmd_enriquecer)

    s = sub.add_parser(
        "copetes",
        help="traducir solo los resúmenes: el archivo en español, en horas")
    s.add_argument("--horas", type=float, default=0,
                   help="cortar solo al cumplirse estas horas")
    s.set_defaults(func=cmd_copetes)

    s = sub.add_parser("titulos", help="traducir títulos de los más recientes")
    s.add_argument("--cantidad", type=int, default=60)
    s.add_argument("--todos", action="store_true",
                   help="traducir todos los títulos que falten")
    s.add_argument("--solo-reglas", dest="solo_reglas", action="store_true",
                   help="usar solo el traductor de títulos por reglas")
    s.add_argument("--rehacer", action="store_true",
                   help="volver a traducir los títulos que ya están, con "
                        "las reglas nuevas")
    s.add_argument("--probar", action="store_true",
                   help="con --rehacer: mostrar qué cambiaría sin tocar nada")
    s.set_defaults(func=cmd_titulos)

    s = sub.add_parser("reparar-ingles",
                       help="arreglar lo que quedó en inglés en lo ya traducido")
    s.add_argument("--probar", action="store_true",
                   help="mostrar qué cambiaría sin tocar nada")
    s.add_argument("--limite", type=int, default=None,
                   help="mirar nada más esta cantidad de discursos")
    s.add_argument("--desde-cero", dest="desde_cero", action="store_true",
                   help="empezar de nuevo en vez de seguir donde quedó")
    s.set_defaults(func=cmd_reparar_ingles)

    s = sub.add_parser("configurar", help="motor de traducción, claves, avisos")
    s.add_argument("--motor", choices=list(MOTORES),
                   help="motor para el fondo de archivo")
    s.add_argument("--motor-nuevos", dest="motor_nuevos",
                   choices=list(MOTORES),
                   help="motor para los discursos nuevos y para rehacer uno")
    s.add_argument("--clave")
    s.add_argument("--telegram-token")
    s.add_argument("--telegram-chat")
    s.add_argument("--puerto", type=int)
    s.add_argument("--red", type=int, choices=[0, 1],
                   help="1 para permitir abrir la app desde el celular en tu red")
    s.set_defaults(func=cmd_configurar)

    s = sub.add_parser("servir", help="abrir la app")
    s.add_argument("--puerto", type=int)
    s.add_argument("--sin-abrir", action="store_true")
    s.add_argument("--red", action="store_true")
    s.set_defaults(func=cmd_servir)

    s = sub.add_parser("exportar", help="guardar un discurso como texto")
    s.add_argument("id", type=int)
    s.add_argument("--idioma", choices=["es", "en"], default="es")
    s.add_argument("--salida")
    s.set_defaults(func=cmd_exportar)

    s = sub.add_parser("pedido", help="armar un pedido de traducción para afuera")
    s.add_argument("id", type=int)
    s.set_defaults(func=cmd_pedido)

    s = sub.add_parser("importar", help="cargar traducciones hechas afuera")
    s.add_argument("archivo")
    s.set_defaults(func=cmd_importar)

    s = sub.add_parser("publicar", help="armar la copia para el celular")
    s.add_argument("--destino")
    s.add_argument("--desde-anio", dest="desde_anio")
    s.set_defaults(func=cmd_publicar)

    s = sub.add_parser("programar-alertas", help="tarea de Windows que avisa")
    s.add_argument("--cada-horas", type=int, default=2)
    s.add_argument("--borrar", action="store_true")
    s.set_defaults(func=cmd_programar)

    s = sub.add_parser("probar-alerta", help="mostrar un aviso de prueba")
    s.set_defaults(func=cmd_probar_alerta)

    s = sub.add_parser("diagnostico", help="revisar que todo funcione")
    s.set_defaults(func=cmd_diagnostico)

    args = p.parse_args(argv)
    if not getattr(args, "func", None):
        p.print_help()
        return 0
    if _sin_consola:
        print()
        print("=" * 60)
        print(f"{datetime.now().astimezone().isoformat(timespec='seconds')}"
              f"  corrida automatica: {args.comando}")
    try:
        return args.func(args)
    except KeyboardInterrupt:
        print("\nCortado.")
        return 130
    except Exception:
        # Sin consola nadie ve el error: sin esto la corrida se moría
        # muda y no quedaba rastro de por qué.
        if _sin_consola:
            print("SE CORTO CON ESTE ERROR:")
            traceback.print_exc()
            print("(el archivo quedó hasta acá; la corrida siguiente "
                  "completa lo que faltó)")
            return 2
        raise


if __name__ == "__main__":
    raise SystemExit(principal())
