"""Lector del archivo oficial de transcripciones del Kremlin.

Usa el feed Atom público (`/events/president/transcripts/feed`), que entrega el
texto completo de cada transcripción. Son 20 entradas por página y la última
página llega al 31 de diciembre de 1999, así que con el feed se baja todo el
archivo sin tocar una sola página HTML.

La licencia del sitio (en.kremlin.ru/about/copyrights) autoriza reproducir los
materiales sin límite de cantidad ni de plazo, con la única condición de citar
la fuente. El programa respeta robots.txt (el feed y las transcripciones no
están excluidos) y espera entre pedidos para no castigar al servidor.
"""

from __future__ import annotations

import gzip
import random
import re
import threading
import time
import urllib.error
import urllib.request
from html import unescape
from html.parser import HTMLParser
from xml.etree import ElementTree

from .. import config
from ..texto import MARCA_CORTE, bloques_a_texto, contar_palabras, copete

ATOM = "{http://www.w3.org/2005/Atom}"
RE_ID = re.compile(r"/transcripts/(\d+)")
RE_ULTIMA = re.compile(r'href="[^"]*?/feed/page/(\d+)"\s+rel="last"')
RE_ETIQUETA_OFICIAL = re.compile(
    r'href="/catalog/(keywords|countries|persons|regions)/([^/"]+)/events"[^>]*>'
    r"([^<]{1,80})<"
)
RE_LUGAR = re.compile(
    r'<div class="read__place[^"]*"><i></i>([^<]{1,120})</div>'
)

PREGUNTAS = (
    "question",
    "remark",
    "reply",
    "comment",
    "from the audience",
    "voice",
)


class ErrorDeFuente(RuntimeError):
    pass


# ---------------------------------------------------------------------- red
def _abrir(url: str, tiempo: float = 45.0) -> bytes:
    pedido = urllib.request.Request(
        url,
        headers={
            "User-Agent": config.AGENTE,
            "Accept": "application/atom+xml, application/xml, text/html;q=0.8",
            "Accept-Encoding": "gzip",
            "Accept-Language": "en",
            "Connection": "close",
        },
    )
    with urllib.request.urlopen(pedido, timeout=tiempo) as r:
        crudo = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            crudo = gzip.decompress(crudo)
        return crudo


# ---------------------------------------------------------- el ritmo del sitio
#
# La cortesía se mide en PEDIDOS POR SEGUNDO, no en cuántos hilos hay.
# Antes cada hilo dormía 1,2 s después de su pedido: con un hilo eso daba
# menos de un pedido por segundo, pero con seis daba cuatro, y además no
# servía de nada cuando el sitio tardaba un minuto en contestar. Ahora el
# freno es uno solo para todo el programa, y los hilos pueden subir sin
# que el sitio reciba más de lo acordado.
#
# Menos de un pedido por segundo es menos de lo que hace una persona
# navegando. El robots.txt del Kremlin no pide ninguna demora y no excluye
# las transcripciones.
RITMO_MAXIMO = 1.0           # pedidos por segundo, para todo el programa
_turno = threading.Lock()
_proximo = 0.0


def _esperar_turno() -> None:
    """Deja pasar un pedido por vez, respetando el ritmo de todo el programa."""
    global _proximo
    with _turno:
        ahora = time.monotonic()
        espera = max(0.0, _proximo - ahora)
        _proximo = max(ahora, _proximo) + 1.0 / RITMO_MAXIMO
    if espera:
        time.sleep(espera)


def pedir(ruta: str, intentos: int = 4, pausa: float = 1.2) -> bytes:
    """Pide una ruta del sitio, con reintentos y a un ritmo parejo.

    `pausa` se mantiene por compatibilidad y ya no se usa para dormir
    después de cada pedido: el ritmo lo marca _esperar_turno(), que vale
    para todos los hilos juntos.
    """
    ultimo: Exception | None = None
    for intento in range(intentos):
        bases = (config.BASE_KREMLIN.replace("http://", "https://"),
                 config.BASE_KREMLIN)
        for base in bases:
            url = ruta if ruta.startswith("http") else base + ruta
            try:
                _esperar_turno()
                datos = _abrir(url)
                return datos
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    raise ErrorDeFuente(f"No existe: {url}") from e
                ultimo = e
            except Exception as e:  # red, DNS, TLS, timeout
                ultimo = e
        espera = min(30.0, 2.0 * (2**intento)) + random.random()
        time.sleep(espera)
    raise ErrorDeFuente(
        f"No se pudo leer {ruta} después de {intentos} intentos: {ultimo}"
    )


def ruta_feed(subseccion: str = "", pagina: int = 1) -> str:
    base = config.RUTA_TRANSCRIPCIONES + (f"/{subseccion}" if subseccion else "")
    return f"{base}/feed" + (f"/page/{pagina}" if pagina > 1 else "")


def cantidad_de_paginas(subseccion: str = "") -> int:
    crudo = pedir(ruta_feed(subseccion)).decode("utf-8", "replace")
    m = RE_ULTIMA.search(crudo)
    return int(m.group(1)) if m else 1


# -------------------------------------------------------- lectura del contenido
class _LectorContenido(HTMLParser):
    """Convierte el HTML de una transcripción en bloques con orador."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.bloques: list[dict] = []
        self.foto: str | None = None
        self._buf: list[str] = []
        self._negrita: list[str] = []
        self._en_negrita = False
        self._en_parrafo = False
        self._clase = "parrafo"
        self._orador_actual: str | None = None
        self._clase_turno = "parrafo"

    # --- utilidades
    def _cerrar_parrafo(self) -> None:
        # El feed trae el texto con cortes de renglón duros: todo espacio en
        # blanco (saltos incluidos) vale como un espacio simple.
        texto = re.sub(r"\s+", " ", "".join(self._buf).replace(" ", " ")).strip()
        negrita = re.sub(
            r"\s+", " ", "".join(self._negrita).replace(" ", " ")
        ).strip()
        self._buf, self._negrita = [], []
        self._en_parrafo = False
        clase, self._clase = self._clase, "parrafo"
        if not texto:
            return
        if texto in ("<…>", "<...>", "…", "<…", MARCA_CORTE) or re.fullmatch(
            r"[<(\[]\s*(\.{3}|…)\s*[>)\]]", texto
        ):
            self.bloques.append(
                {"clase": "corte", "texto": MARCA_CORTE,
                 "orador": self._orador_actual}
            )
            return
        orador = None
        inicio = False
        if negrita and texto.startswith(negrita):
            etiqueta = negrita.rstrip(" :")
            resto = texto[len(negrita):].lstrip(" :")
            # la etiqueta es un rótulo de orador solo si lleva dos puntos
            parece_rotulo = negrita.rstrip().endswith(":") or texto[
                len(negrita):
            ].lstrip().startswith(":")
            if parece_rotulo and 1 <= len(etiqueta) <= 90:
                orador = etiqueta
                texto = resto
                inicio = True
                es_pregunta = any(p in etiqueta.lower() for p in PREGUNTAS)
                clase = "pregunta" if es_pregunta else clase
                # El turno sigue hasta el próximo rótulo: los párrafos
                # siguientes son del mismo orador y de la misma clase.
                self._orador_actual = etiqueta
                self._clase_turno = "pregunta" if es_pregunta else "parrafo"
        if not texto:
            return
        if not inicio and clase == "parrafo":
            clase = self._clase_turno
        self.bloques.append(
            {
                "clase": clase,
                "texto": texto,
                "orador": orador if inicio else self._orador_actual,
                **({"inicio": True} if inicio else {}),
            }
        )

    # --- eventos del parser
    def handle_starttag(self, tag, attrs):
        at = dict(attrs)
        if tag == "img":
            if not self.foto and at.get("src"):
                self.foto = at["src"]
            return
        if tag in ("p", "div", "li", "blockquote", "h2", "h3", "h4"):
            if self._en_parrafo:
                self._cerrar_parrafo()
            self._en_parrafo = True
            if tag == "blockquote":
                self._clase = "cita"
            elif tag in ("h2", "h3", "h4"):
                self._clase = "subtitulo"
            return
        if tag in ("b", "strong"):
            self._en_negrita = True
            return
        if tag == "br":
            self._buf.append(" ")

    def handle_endtag(self, tag):
        if tag in ("b", "strong"):
            self._en_negrita = False
            return
        if tag in ("p", "div", "li", "blockquote", "h2", "h3", "h4"):
            if self._en_parrafo:
                self._cerrar_parrafo()

    def handle_data(self, data):
        if not data:
            return
        self._buf.append(data)
        if self._en_negrita:
            self._negrita.append(data)

    def close(self):
        super().close()
        if self._en_parrafo or self._buf:
            self._cerrar_parrafo()


def parsear_contenido(html: str) -> tuple[list[dict], str | None]:
    lector = _LectorContenido()
    lector.feed(html or "")
    lector.close()
    return lector.bloques, lector.foto


# ---------------------------------------------------------------- orador
def _normalizar_orador(etiqueta: str) -> str:
    e = etiqueta.strip()
    bajo = e.lower()
    if "putin" in bajo:
        return "Vladímir Putin"
    if "medvedev" in bajo:
        return "Dmitri Medvédev"
    return e


def identificar_oradores(bloques: list[dict], fecha: str) -> tuple[list[dict], str, bool, int]:
    """Normaliza los rótulos y decide de quién es la transcripción.

    Devuelve (bloques, orador principal, es_putin, palabras de Putin).
    """
    for b in bloques:
        if b.get("clase") == "pregunta":
            b["orador"] = "Pregunta"
        elif b.get("orador"):
            b["orador"] = _normalizar_orador(b["orador"])

    con_rotulo = [
        b["orador"]
        for b in bloques
        if b.get("inicio") and b.get("orador") and b.get("clase") != "pregunta"
    ]
    presidente = config.orador_por_fecha(fecha)

    if not con_rotulo:
        # Discurso sin rótulos: es del presidente en ejercicio ese día.
        for b in bloques:
            if b.get("clase") != "pregunta":
                b["orador"] = presidente
        texto = bloques_a_texto(bloques, orador=presidente)
        palabras = contar_palabras(texto)
        return bloques, presidente, presidente == "Vladímir Putin" and palabras > 0, (
            palabras if presidente == "Vladímir Putin" else 0
        )

    # Con rótulos: protagonista = quien más habla, no quien aparece primero.
    por_orador: dict[str, int] = {}
    for b in bloques:
        if b.get("clase") in ("corte", "pregunta") or not b.get("orador"):
            continue
        por_orador[b["orador"]] = por_orador.get(b["orador"], 0) + contar_palabras(
            b.get("texto") or ""
        )
    if not por_orador:
        return bloques, presidente, presidente == "Vladímir Putin", 0
    principal = max(por_orador, key=lambda k: por_orador[k])
    palabras_putin = por_orador.get("Vladímir Putin", 0)
    return bloques, principal, palabras_putin > 0, palabras_putin


# ---------------------------------------------------------------- feed Atom
def _texto(nodo, etiqueta: str) -> str:
    hijo = nodo.find(ATOM + etiqueta)
    return (hijo.text or "").strip() if hijo is not None else ""


def entradas_del_feed(crudo: bytes) -> list[dict]:
    try:
        raiz = ElementTree.fromstring(crudo)
    except ElementTree.ParseError as e:
        raise ErrorDeFuente(f"El feed no se pudo interpretar: {e}") from e
    salida: list[dict] = []
    for e in raiz.findall(ATOM + "entry"):
        ident = _texto(e, "id")
        m = RE_ID.search(ident)
        if not m:
            continue
        enlace = ident
        for l in e.findall(ATOM + "link"):
            if l.get("rel") in (None, "alternate"):
                enlace = l.get("href") or enlace
                break
        contenido = e.find(ATOM + "content")
        salida.append(
            {
                "id": int(m.group(1)),
                "url": enlace,
                "titulo_en": unescape(_texto(e, "title")),
                "publicado": _texto(e, "published"),
                "actualizado": _texto(e, "updated"),
                "html": (contenido.text or "") if contenido is not None else "",
            }
        )
    return salida


def armar_discurso(entrada: dict, tipo: str | None = None) -> dict:
    publicado = entrada.get("publicado") or entrada.get("actualizado") or ""
    fecha = publicado[:10] or "1999-12-31"
    hora = publicado[11:16] if len(publicado) >= 16 else None
    bloques, foto = parsear_contenido(entrada.get("html", ""))
    bloques, orador, es_putin, palabras_putin = identificar_oradores(bloques, fecha)
    texto = bloques_a_texto(bloques)
    return {
        "id": entrada["id"],
        "url": entrada["url"],
        "titulo_en": entrada["titulo_en"],
        "fecha": fecha,
        "hora": hora,
        "publicado": publicado,
        "actualizado": entrada.get("actualizado"),
        "tipo": tipo,
        "orador": orador,
        "es_putin": es_putin,
        "foto": foto,
        "bloques": bloques,
        "copete_en": copete(bloques),
        "palabras": contar_palabras(texto),
        "palabras_putin": palabras_putin,
    }


def leer_pagina(subseccion: str = "", pagina: int = 1, pausa: float = 1.2) -> list[dict]:
    crudo = pedir(ruta_feed(subseccion, pagina), pausa=pausa)
    return entradas_del_feed(crudo)


# ------------------------------------------------- enriquecer con la página HTML
def enriquecer(id_: int, pausa: float = 1.2) -> dict:
    """Lee la página HTML de una transcripción para sacar el lugar y las
    etiquetas oficiales del Kremlin (temas, países, personas)."""
    crudo = pedir(f"{config.RUTA_TRANSCRIPCIONES}/{id_}", pausa=pausa)
    html = crudo.decode("utf-8", "replace")
    lugar = None
    m = RE_LUGAR.search(html)
    if m:
        lugar = unescape(m.group(1)).replace(" ", " ").strip()
    etiquetas: list[dict] = []
    vistas = set()
    for clase, clave, nombre in RE_ETIQUETA_OFICIAL.findall(html):
        nombre = unescape(nombre).replace(" ", " ").strip()
        if not nombre or (clase, nombre) in vistas:
            continue
        vistas.add((clase, nombre))
        etiquetas.append({"clase": clase, "clave": clave, "nombre": nombre})
    return {"lugar": lugar, "etiquetas": etiquetas}
