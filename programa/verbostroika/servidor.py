"""Servidor local de VERBOSTROIKA: API en JSON + la app web.

Escucha solo en 127.0.0.1 salvo que se pida lo contrario, no acepta pedidos de
otros dominios y no publica nada a internet.
"""

from __future__ import annotations

import json
import mimetypes
import posixpath
import threading
import traceback
import urllib.parse
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import alertas, archivo, config
from .db import Base
from .temas import clasificador
from .texto import bloques_a_texto
from .traduccion import ErrorDeTraduccion, MOTORES, obtener

mimetypes.add_type("application/manifest+json", ".webmanifest")
mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("text/javascript", ".js")

TAREA: dict = {"nombre": None, "estado": "libre", "mensaje": "", "hechos": 0,
               "total": 0, "resultado": None, "error": None}
_CERROJO = threading.Lock()


def _arrancar_tarea(nombre: str, funcion) -> bool:
    with _CERROJO:
        if TAREA["estado"] == "corriendo":
            return False
        TAREA.update(
            {"nombre": nombre, "estado": "corriendo", "mensaje": "Arrancando…",
             "hechos": 0, "total": 0, "resultado": None, "error": None}
        )

    def envoltura():
        try:
            resultado = funcion()
            TAREA.update(
                {"estado": "listo", "resultado": resultado, "mensaje": "Terminado"}
            )
        except Exception as e:
            TAREA.update(
                {"estado": "error", "error": str(e), "mensaje": "Falló"}
            )
            try:
                with Base() as bd:
                    bd.anotar("tarea_error", f"{nombre}: {e}\n{traceback.format_exc()}")
            except Exception:
                pass

    threading.Thread(target=envoltura, daemon=True).start()
    return True


class Manejador(BaseHTTPRequestHandler):
    server_version = f"{config.NOMBRE}/{config.VERSION}"
    protocol_version = "HTTP/1.1"

    # ------------------------------------------------------------- utilidades
    def log_message(self, formato, *args):  # silencioso salvo errores
        if not str(args[1] if len(args) > 1 else "").startswith("2"):
            super().log_message(formato, *args)

    def _host_confiable(self) -> bool:
        host = (self.headers.get("Host") or "").split(":")[0].lower()
        if host in ("localhost", "127.0.0.1", "[::1]", "::1", ""):
            return True
        # Cuando se habilita la red local, solo direcciones privadas.
        if config.leer().get("escuchar_en_red_local"):
            return (
                host.startswith("192.168.")
                or host.startswith("10.")
                or host.startswith("172.")
                or host.endswith(".local")
            )
        return False

    def _json(self, datos, codigo: int = 200) -> None:
        cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(cuerpo)

    def _error(self, codigo: int, mensaje: str) -> None:
        self._json({"error": mensaje}, codigo)

    def _cuerpo(self) -> dict:
        largo = int(self.headers.get("Content-Length") or 0)
        if not largo:
            return {}
        crudo = self.rfile.read(largo)
        try:
            return json.loads(crudo.decode("utf-8"))
        except ValueError:
            return {}

    # ------------------------------------------------------------------- GET
    def do_GET(self):
        if not self._host_confiable():
            return self._error(HTTPStatus.FORBIDDEN, "Origen no permitido.")
        partes = urllib.parse.urlsplit(self.path)
        ruta = urllib.parse.unquote(partes.path)
        consulta = urllib.parse.parse_qs(partes.query)
        try:
            if ruta.startswith("/api/"):
                return self._api_get(ruta, consulta)
            return self._estatico(ruta)
        except BrokenPipeError:
            pass
        except Exception as e:
            self._error(HTTPStatus.INTERNAL_SERVER_ERROR, f"{e}")

    def do_POST(self):
        if not self._host_confiable():
            return self._error(HTTPStatus.FORBIDDEN, "Origen no permitido.")
        partes = urllib.parse.urlsplit(self.path)
        ruta = urllib.parse.unquote(partes.path)
        try:
            return self._api_post(ruta, self._cuerpo())
        except BrokenPipeError:
            pass
        except Exception as e:
            self._error(HTTPStatus.INTERNAL_SERVER_ERROR, f"{e}")

    # --------------------------------------------------------------- API GET
    def _api_get(self, ruta: str, c: dict):
        uno = lambda k, d="": (c.get(k, [d])[0] or d)  # noqa: E731

        if ruta == "/api/estado":
            with Base() as bd:
                est = bd.estado()
            cfg = config.leer()
            traductor = obtener(cfg)
            listo, motivo = traductor.disponible()
            # El motor de los nuevos se informa aparte: es el que usa el
            # botón de «rehacer mejor» y solo sirve si está configurado.
            bueno = obtener(cfg, cfg.get("motor_nuevos"))
            bueno_listo, bueno_motivo = bueno.disponible()
            est.update(
                {
                    "nombre": config.NOMBRE,
                    "version": config.VERSION,
                    "atribucion": config.ATRIBUCION,
                    "motor": cfg.get("motor_traduccion", "ninguno"),
                    "motor_etiqueta": traductor.etiqueta,
                    "motor_listo": listo,
                    "motor_motivo": motivo,
                    "motor_nuevos": (cfg.get("motor_nuevos")
                                     if bueno_listo else ""),
                    "motor_nuevos_etiqueta": bueno.etiqueta,
                    "motor_nuevos_motivo": bueno_motivo,
                    # Los años que el archivo NO cubre porque Putin no era
                    # presidente. Sale de config, que es lo que decide qué
                    # se guarda: una sola verdad para las dos cosas.
                    "sin_putin": config.huecos_sin_putin(),
                    "tarea": TAREA,
                }
            )
            return self._json(est)

        if ruta == "/api/temas":
            with Base() as bd:
                cuenta = bd.conteo_por_tema()
            catalogo = clasificador.catalogo()
            for t in catalogo:
                t["cantidad"] = cuenta.get(t["id"], 0)
            catalogo.sort(key=lambda t: t["cantidad"], reverse=True)
            return self._json({"temas": catalogo})

        if ruta == "/api/facetas":
            with Base() as bd:
                return self._json(
                    {
                        "anios": bd.conteo_por_anio(),
                        "tipos": [
                            {
                                "id": t["tipo"],
                                "nombre": config.SUBSECCIONES.get(
                                    t["tipo"], "Sin clasificar"
                                ),
                                "cantidad": t["n"],
                            }
                            for t in bd.conteo_por_tipo()
                        ],
                    }
                )

        if ruta == "/api/discursos":
            with Base() as bd:
                return self._json(
                    bd.buscar(
                        q=uno("q"),
                        tema=uno("tema"),
                        anio=uno("anio"),
                        tipo=uno("tipo"),
                        solo_putin=uno("todos") != "1",
                        solo_nuevos=uno("nuevos") == "1",
                        solo_traducidos=uno("traducidos") == "1",
                        orden=uno("orden", "fecha_desc"),
                        pagina=int(uno("pagina", "1") or 1),
                        por_pagina=min(60, int(uno("por_pagina", "24") or 24)),
                    )
                )

        if ruta.startswith("/api/discursos/"):
            try:
                id_ = int(ruta.rsplit("/", 1)[1])
            except ValueError:
                return self._error(HTTPStatus.BAD_REQUEST, "Identificador inválido.")
            with Base() as bd:
                d = bd.uno(id_)
                if not d:
                    return self._error(HTTPStatus.NOT_FOUND, "No está en el archivo.")
                d["vecinos"] = bd.vecinos(id_)
                if d.get("nuevo"):
                    bd.marcar_visto(id_)
                    d["nuevo"] = 0
            d["temas_detalle"] = [
                {**t, "nombre": clasificador.nombre_de(t["id"])} for t in d["temas"]
            ]
            d["atribucion"] = config.ATRIBUCION
            d["tipo_nombre"] = config.SUBSECCIONES.get(d.get("tipo") or "", "")
            return self._json(d)

        if ruta.startswith("/api/pedido-traduccion/"):
            try:
                id_ = int(ruta.rsplit("/", 1)[1])
            except ValueError:
                return self._error(HTTPStatus.BAD_REQUEST, "Identificador inválido.")
            with Base() as bd:
                try:
                    return self._json(archivo.pedido_de_traduccion(bd, id_))
                except ValueError as e:
                    return self._error(HTTPStatus.NOT_FOUND, str(e))

        if ruta == "/api/tarea":
            return self._json(TAREA)

        if ruta == "/api/configuracion":
            cfg = config.leer()
            return self._json(
                {
                    "motor_traduccion": cfg.get("motor_traduccion"),
                    "motor_nuevos": cfg.get("motor_nuevos"),
                    "motores": MOTORES,
                    "tiene_clave_deepl": bool(cfg.get("clave_deepl")),
                    "tiene_clave_anthropic": bool(cfg.get("clave_anthropic")),
                    "modelo_anthropic": cfg.get("modelo_anthropic"),
                    "traducir_nuevos_automaticamente": cfg.get(
                        "traducir_nuevos_automaticamente"
                    ),
                    "aviso_escritorio": cfg.get("aviso_escritorio"),
                    "tiene_telegram": bool(
                        cfg.get("alerta_telegram_token")
                        and cfg.get("alerta_telegram_chat")
                    ),
                    "puerto": cfg.get("puerto"),
                }
            )

        if ruta == "/api/nuevos":
            with Base() as bd:
                return self._json({"items": bd.nuevos()})

        return self._error(HTTPStatus.NOT_FOUND, "No existe ese recurso.")

    # -------------------------------------------------------------- API POST
    def _api_post(self, ruta: str, cuerpo: dict):
        if ruta == "/api/actualizar":
            def tarea():
                with Base() as bd:
                    def avisar(clase, datos):
                        TAREA["mensaje"] = (
                            f"Revisando página {datos.get('pagina', '?')} del feed"
                        )
                        TAREA["hechos"] = datos.get("nuevos", 0)
                    r = archivo.actualizar(bd, avisar=avisar)
                    if r["nuevos"]:
                        r["aviso"] = alertas.avisar_de_nuevos(r["detalle"])
                    return r

            if not _arrancar_tarea("actualizar", tarea):
                return self._error(HTTPStatus.CONFLICT, "Ya hay una tarea corriendo.")
            return self._json({"tarea": "actualizar"})

        if ruta == "/api/bajar":
            hasta = int(cuerpo.get("hasta") or 0)
            con_tipos = bool(cuerpo.get("tipos"))

            def tarea():
                with Base() as bd:
                    def avisar(clase, datos):
                        if clase == "pagina":
                            TAREA.update(
                                {
                                    "hechos": datos["pagina"],
                                    "total": datos["de"],
                                    "mensaje": f"{datos['altas']} discursos nuevos "
                                    f"guardados",
                                }
                            )
                        elif clase == "tipos":
                            TAREA["mensaje"] = (
                                f"Etiquetando {datos['subseccion']} "
                                f"({datos['pagina']}/{datos['de']})"
                            )
                    r = archivo.ingestar(bd, hasta_pagina=hasta, avisar=avisar)
                    if con_tipos:
                        r.update(archivo.pasada_de_tipos(bd, avisar=avisar))
                    return r

            if not _arrancar_tarea("bajar", tarea):
                return self._error(HTTPStatus.CONFLICT, "Ya hay una tarea corriendo.")
            return self._json({"tarea": "bajar"})

        if ruta.startswith("/api/traducir/"):
            try:
                id_ = int(ruta.rsplit("/", 1)[1])
            except ValueError:
                return self._error(HTTPStatus.BAD_REQUEST, "Identificador inválido.")

            motor = cuerpo.get("motor") or None
            forzar = bool(cuerpo.get("forzar"))

            def tarea():
                with Base() as bd:
                    def avisar(hechos, total):
                        TAREA.update(
                            {
                                "hechos": hechos,
                                "total": total,
                                "mensaje": f"Traduciendo {total} párrafos",
                            }
                        )
                    traductor = obtener(motor=motor) if motor else None
                    return archivo.traducir_discurso(
                        bd, id_, traductor=traductor, avisar=avisar, forzar=forzar
                    )

            if not _arrancar_tarea(f"traducir:{id_}", tarea):
                return self._error(HTTPStatus.CONFLICT, "Ya hay una tarea corriendo.")
            return self._json({"tarea": f"traducir:{id_}"})

        if ruta == "/api/traducir-lote":
            cantidad = int(cuerpo.get("cantidad") or 10)

            def tarea():
                with Base() as bd:
                    def avisar(clase, datos):
                        TAREA.update(
                            {
                                "hechos": datos.get("hechos", 0),
                                "total": datos.get("de", 0),
                                "mensaje": datos.get("titulo", "")[:90],
                            }
                        )
                    return archivo.traducir_lote(bd, cantidad, avisar=avisar)

            if not _arrancar_tarea("traducir-lote", tarea):
                return self._error(HTTPStatus.CONFLICT, "Ya hay una tarea corriendo.")
            return self._json({"tarea": "traducir-lote"})

        if ruta == "/api/importar-traducciones":
            datos = cuerpo.get("items") or []
            if not isinstance(datos, list) or not datos:
                return self._error(
                    HTTPStatus.BAD_REQUEST,
                    "Mandá una lista en 'items' con {id, titulo_es, parrafos}.",
                )
            with Base() as bd:
                return self._json(archivo.importar_traducciones(bd, datos))

        if ruta == "/api/visto":
            with Base() as bd:
                if cuerpo.get("todos"):
                    return self._json({"marcados": bd.marcar_todo_visto()})
                id_ = int(cuerpo.get("id") or 0)
                bd.marcar_visto(id_)
                return self._json({"marcados": 1})

        if ruta == "/api/configuracion":
            permitidos = {
                "motor_traduccion", "motor_nuevos",
                "clave_deepl", "clave_anthropic",
                "modelo_anthropic", "traducir_nuevos_automaticamente",
                "aviso_escritorio", "alerta_telegram_token",
                "alerta_telegram_chat", "traducir_titulos_al_listar",
            }
            cambios = {k: v for k, v in cuerpo.items() if k in permitidos}
            if not cambios:
                return self._error(HTTPStatus.BAD_REQUEST, "No hay nada para cambiar.")
            config.guardar(cambios)
            traductor = obtener()
            listo, motivo = traductor.disponible()
            return self._json(
                {"guardado": True, "motor_listo": listo, "motor_motivo": motivo}
            )

        if ruta == "/api/probar-alerta":
            with Base() as bd:
                muestra = bd.nuevos(1) or [
                    {
                        "id": 0,
                        "fecha": "—",
                        "titulo_en": "Prueba de aviso de VERBOSTROIKA",
                        "titulo_es": "Prueba de aviso de VERBOSTROIKA",
                        "url": "http://en.kremlin.ru/events/president/transcripts",
                    }
                ]
            return self._json(alertas.avisar_de_nuevos(muestra))

        if ruta == "/api/texto-plano":
            id_ = int(cuerpo.get("id") or 0)
            idioma = cuerpo.get("idioma") or "es"
            with Base() as bd:
                d = bd.uno(id_)
            if not d:
                return self._error(HTTPStatus.NOT_FOUND, "No está en el archivo.")
            bloques = d["bloques_es"] if (idioma == "es" and d["bloques_es"]) else d["bloques"]
            return self._json(
                {
                    "titulo": (d["titulo_es"] if idioma == "es" else None)
                    or d["titulo_en"],
                    "texto": bloques_a_texto(bloques),
                    "atribucion": f"{config.ATRIBUCION} — {d['url']}",
                }
            )

        return self._error(HTTPStatus.NOT_FOUND, "No existe ese recurso.")

    # ------------------------------------------------------------- estáticos
    def _estatico(self, ruta: str):
        if ruta in ("/", ""):
            ruta = "/index.html"
        limpio = posixpath.normpath(ruta).lstrip("/")
        if limpio.startswith(".."):
            return self._error(HTTPStatus.FORBIDDEN, "Ruta no permitida.")
        archivo_local = (config.CARPETA_WEB / limpio).resolve()
        try:
            archivo_local.relative_to(config.CARPETA_WEB.resolve())
        except ValueError:
            return self._error(HTTPStatus.FORBIDDEN, "Ruta no permitida.")
        if not archivo_local.is_file():
            # La app usa rutas con # así que cualquier otra cosa va al index.
            archivo_local = config.CARPETA_WEB / "index.html"
            if not archivo_local.is_file():
                return self._error(
                    HTTPStatus.NOT_FOUND,
                    "Falta la carpeta web/ del programa.",
                )
        datos = archivo_local.read_bytes()
        tipo = mimetypes.guess_type(str(archivo_local))[0] or "application/octet-stream"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{tipo}; charset=utf-8" if tipo.startswith(
            ("text/", "application/javascript", "text/javascript")) else tipo)
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Referrer-Policy", "no-referrer"
        )
        self.end_headers()
        self.wfile.write(datos)


def servir(puerto: int | None = None, abrir: bool = True, en_red: bool | None = None):
    cfg = config.leer()
    puerto = int(puerto or cfg.get("puerto", 7717))
    en_red = cfg.get("escuchar_en_red_local") if en_red is None else en_red
    direccion = "0.0.0.0" if en_red else "127.0.0.1"
    servidor = ThreadingHTTPServer((direccion, puerto), Manejador)
    url = f"http://127.0.0.1:{puerto}/"
    print(f"{config.NOMBRE} escuchando en {url}")
    if en_red:
        print(
            "  También en la red local. Ojo: en la red local el navegador no "
            "permite compartir archivos, así que el PDF se descarga."
        )
    print("  Para cerrar: Ctrl+C")
    if abrir:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nCerrado.")
    finally:
        servidor.server_close()
