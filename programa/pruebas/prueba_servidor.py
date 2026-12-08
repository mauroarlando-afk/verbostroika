"""Prueba de la base y de la API local, sembrando desde la muestra del feed.

No toca internet: carga las transcripciones de la muestra, levanta el servidor
en un puerto libre y consulta cada recurso.
"""

import json
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from verbostroika import archivo, config  # noqa: E402
from verbostroika.db import Base  # noqa: E402
from verbostroika.fuentes import kremlin  # noqa: E402
from verbostroika.servidor import Manejador  # noqa: E402

fallas: list[str] = []


def ok(cond, mensaje):
    print(("  ok: " if cond else "  FALLA: ") + mensaje)
    if not cond:
        fallas.append(mensaje)


# --- sembrar una base de prueba aparte
BD_PRUEBA = config.CARPETA_DATOS / "prueba.db"
for sufijo in ("", "-wal", "-shm"):
    p = Path(str(BD_PRUEBA) + sufijo)
    if p.exists():
        p.unlink()
config.ARCHIVO_BD = BD_PRUEBA

print("== Siembra desde la muestra del feed")
crudo = (RAIZ / "pruebas/muestras/feed_muestra.xml").read_bytes()
with Base(BD_PRUEBA) as bd:
    tipos = {81305: "press_conferences", 81239: "statements", 5675: "speeches"}
    for entrada in kremlin.entradas_del_feed(crudo):
        d = archivo.clasificar_discurso(
            kremlin.armar_discurso(entrada, tipo=tipos.get(entrada["id"]))
        )
        bd.guardar_discurso(d, marcar_nuevo=True)
    bd.con.commit()
    e = bd.estado()
    ok(e["total"] == 3, f"3 discursos guardados ({e['total']})")
    ok(e["de_putin"] == 2, f"2 con Putin hablando ({e['de_putin']})")
    ok(e["nuevos"] == 3, f"3 marcados como nuevos ({e['nuevos']})")

    print("\n== Búsqueda")
    r = bd.buscar(q="China")
    ok(r["total"] >= 1, f"busca por palabra del título o del texto ({r['total']})")
    r = bd.buscar(q='"collective security"')
    ok(r["total"] >= 1, f"busca frase exacta entre comillas ({r['total']})")
    r = bd.buscar(q="Masadykov -China")
    ok(r["total"] == 1, f"excluye con el signo menos ({r['total']})")
    r = bd.buscar(q="zzzznoexiste")
    ok(r["total"] == 0, "una búsqueda sin resultados devuelve 0, no error")
    r = bd.buscar(solo_putin=False)
    ok(r["total"] == 3, f"con 'todos' aparece también Medvédev ({r['total']})")
    r = bd.buscar(anio="2009", solo_putin=False)
    ok(r["total"] == 1, f"filtra por año ({r['total']})")
    r = bd.buscar(tipo="press_conferences")
    ok(r["total"] == 1, f"filtra por tipo ({r['total']})")

    print("\n== Un discurso")
    d = bd.uno(81305)
    ok(d is not None and d["titulo_en"].startswith("Press conference"), "lee uno")
    v = bd.vecinos(81305)
    ok(v["anterior"] and v["anterior"]["id"] == 81239,
       f"el anterior por fecha es el de la OTSC ({v['anterior']})")
    ok(v["siguiente"] is None, "el más nuevo no tiene siguiente")

    print("\n== Importar una traducción hecha afuera")
    pedido = archivo.pedido_de_traduccion(bd, 81239)
    ok(pedido["cantidad_parrafos"] >= 4,
       f"el pedido junta los párrafos ({pedido['cantidad_parrafos']})")
    r = archivo.importar_traducciones(
        bd,
        [{"id": 81239, "titulo_es": "Palabras de apertura en la OTSC",
          "parrafos": ["Colegas, amigos,"] * pedido["cantidad_parrafos"]}],
    )
    ok(r["cargados"] == 1, f"carga la traducción ({r})")
    d = bd.uno(81239)
    ok(d["traducido"] is True, "queda marcado como traducido")
    ok(d["titulo_es"] == "Palabras de apertura en la OTSC", "guarda el título")
    r = archivo.importar_traducciones(
        bd, [{"id": 81239, "parrafos": ["uno", "dos"]}]
    )
    ok(r["cargados"] == 0 and r["rechazados"],
       "rechaza una traducción con distinta cantidad de párrafos")
    r = bd.buscar(solo_traducidos=True)
    ok(r["total"] == 1, f"filtra los traducidos ({r['total']})")
    r = bd.buscar(q="amigos")
    ok(r["total"] == 1, f"la búsqueda encuentra el texto en español ({r['total']})")

    print("\n== Volver a leer una página no borra lo ganado")
    bd.con.execute("UPDATE discursos SET lugar='Moscú', etiquetas='[{\"n\":1}]' "
                   "WHERE id=81239")
    bd.con.commit()
    for entrada in kremlin.entradas_del_feed(crudo):
        if entrada["id"] == 81239:
            bd.guardar_discurso(kremlin.armar_discurso(entrada))
    bd.con.commit()
    d = bd.uno(81239)
    ok(d["titulo_es"] == "Palabras de apertura en la OTSC",
       f"conserva el título en español ({d['titulo_es']!r})")
    ok(d["tipo"] == "statements", f"conserva el tipo ({d['tipo']!r})")
    ok(d["lugar"] == "Moscú", f"conserva el lugar ({d['lugar']!r})")
    ok(d["etiquetas"] != [], "conserva las etiquetas oficiales")
    ok(d["bloques_es"] != [], "conserva la traducción del cuerpo")

    print("\n== Buscar excluyendo, sin ningún término positivo")
    r = bd.buscar(q="-China", solo_putin=False)
    ok(r["total"] == 2, f"'-China' devuelve todo menos China ({r['total']})")
    r = bd.buscar(q="-zzzznoexiste", solo_putin=False)
    ok(r["total"] == 3, f"excluir algo que no está no saca nada ({r['total']})")

# --- servidor
print("\n== API local")
sock = socket.socket()
sock.bind(("127.0.0.1", 0))
puerto = sock.getsockname()[1]
sock.close()

servidor = ThreadingHTTPServer(("127.0.0.1", puerto), Manejador)
hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
hilo.start()
time.sleep(0.4)
base = f"http://127.0.0.1:{puerto}"


def pedir(ruta, datos=None):
    pedido = urllib.request.Request(
        base + ruta,
        data=json.dumps(datos).encode() if datos is not None else None,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(pedido, timeout=20) as r:
        return r.status, json.loads(r.read().decode("utf-8"))


try:
    c, j = pedir("/api/estado")
    ok(c == 200 and j["total"] == 3, f"/api/estado ({c}, {j.get('total')})")
    ok(j["atribucion"].startswith("Fuente:"), "el estado incluye la atribución")

    c, j = pedir("/api/discursos?q=China")
    ok(c == 200 and j["total"] >= 1, f"/api/discursos con búsqueda ({j.get('total')})")
    ok("copete" in j["items"][0], "cada ítem trae copete para la tarjeta")

    c, j = pedir("/api/discursos/81305")
    ok(c == 200 and j["bloques"], "/api/discursos/<id> trae los párrafos")
    ok(j["nuevo"] == 0, "al abrirlo deja de estar marcado como nuevo")
    ok(any(b.get("orador") == "Vladímir Putin" for b in j["bloques"]),
       "los párrafos vienen con orador")

    c, j = pedir("/api/temas")
    ok(c == 200 and len(j["temas"]) == 18, f"/api/temas ({len(j.get('temas', []))})")
    ok(all("cantidad" in t for t in j["temas"]), "cada tema trae su cantidad")

    c, j = pedir("/api/facetas")
    ok(c == 200 and j["anios"], "/api/facetas trae años y tipos")

    c, j = pedir("/api/configuracion")
    ok(c == 200 and "motores" in j, "/api/configuracion lista los motores")
    ok("clave_deepl" not in j, "la configuración nunca devuelve las claves")

    c, j = pedir("/api/texto-plano", {"id": 81239, "idioma": "es"})
    ok(c == 200 and "amigos" in j["texto"], "/api/texto-plano en español")
    ok(j["atribucion"].startswith("Fuente:"), "el texto plano lleva la fuente")

    try:
        pedir("/api/discursos/999999")
        ok(False, "un id inexistente debería dar 404")
    except urllib.error.HTTPError as e:
        ok(e.code == 404, f"un id inexistente da 404 ({e.code})")

    try:
        pedir("/api/noexiste")
        ok(False, "un recurso inexistente debería dar 404")
    except urllib.error.HTTPError as e:
        ok(e.code == 404, f"un recurso inexistente da 404 ({e.code})")

    # pedido con Host ajeno: el servidor no debe contestar
    pedido = urllib.request.Request(base + "/api/estado",
                                    headers={"Host": "atacante.example"})
    try:
        urllib.request.urlopen(pedido, timeout=10)
        ok(False, "debería rechazar un Host ajeno")
    except urllib.error.HTTPError as e:
        ok(e.code == 403, f"rechaza un Host ajeno ({e.code})")

    # travesía de directorios
    try:
        with urllib.request.urlopen(
            base + "/../verbostroika/config.py", timeout=10
        ) as r:
            cuerpo = r.read(200).decode("utf-8", "replace")
        ok("CARPETA_DATOS" not in cuerpo,
           "no sirve archivos de fuera de la carpeta web")
    except urllib.error.HTTPError as e:
        ok(e.code in (403, 404), f"bloquea la travesía de directorios ({e.code})")
finally:
    servidor.shutdown()
    servidor.server_close()

print()
if fallas:
    print(f"{len(fallas)} falla(s)")
    raise SystemExit(1)
print("Todo en orden.")
