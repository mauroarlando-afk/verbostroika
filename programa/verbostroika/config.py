"""Configuración de VERBOSTROIKA.

Todo vive en la carpeta del programa: no escribe nada fuera de ella.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

# La carpeta de datos (base, ajustes, registro) se puede mover con una
# variable de entorno. Hace falta para la publicación automática en los
# servidores de GitHub: ahí la carpeta del programa es el repositorio, y
# la base de 500 MB no puede quedar adentro. En una computadora normal no
# se usa y todo sigue en la carpeta «datos» de siempre.
CARPETA_DATOS = Path(os.environ.get("VERBOSTROIKA_DATOS") or (RAIZ / "datos"))
CARPETA_WEB = RAIZ / "web"
CARPETA_SALIDA = RAIZ / "salida"
ARCHIVO_BD = CARPETA_DATOS / "verbostroika.db"
ARCHIVO_CONFIG = CARPETA_DATOS / "configuracion.json"
ARCHIVO_REGISTRO = CARPETA_DATOS / "registro.log"

NOMBRE = "VERBOSTROIKA"
VERSION = "1.0"

AGENTE = (
    "VERBOSTROIKA/1.0 (archivo personal de discursos; "
    "lector de feed Atom publico; contacto: usuario local)"
)

# Fuente oficial. La licencia del sitio (en.kremlin.ru/about/copyrights) autoriza
# la reproduccion sin limite de cantidad ni de plazo, con la unica condicion de
# citar la fuente original. Por eso la atribucion es obligatoria en cada PDF.
BASE_KREMLIN = "http://en.kremlin.ru"
RUTA_TRANSCRIPCIONES = "/events/president/transcripts"
ATRIBUCION = "Fuente: Sitio oficial del Presidente de Rusia (kremlin.ru)"

SUBSECCIONES = {
    "messages": "Mensaje a la Asamblea Federal",
    "statements": "Declaración",
    "deliberations": "Reunión de trabajo",
    "speeches": "Discurso",
    "comminity_meetings": "Encuentro con la gente",
    "press_conferences": "Conferencia de prensa",
    "interviews": "Entrevista",
    "articles": "Artículo de autor",
}

# Mandatos presidenciales, para atribuir el orador cuando la transcripción no
# lleva etiquetas de orador.
PRESIDENCIAS = [
    ("1999-12-31", "2008-05-07", "Vladímir Putin"),
    ("2008-05-07", "2012-05-07", "Dmitri Medvédev"),
    ("2012-05-07", "2100-01-01", "Vladímir Putin"),
]

PREDETERMINADO = {
    # Dos motores, porque son dos trabajos distintos:
    #
    #   motor_traduccion  el fondo de archivo. Son 79 millones de
    #                     caracteres, así que tiene que ser Argos: traduce
    #                     en la propia computadora, sin límite ni costo.
    #   motor_nuevos      los discursos que entran de ahora en adelante y
    #                     el botón de «rehacer mejor» de un discurso
    #                     suelto. Son pocos por día: entran holgados en el
    #                     medio millón de caracteres gratis de DeepL, que
    #                     traduce bastante mejor.
    "motor_traduccion": "argos",        # deepl | claude | argos | ninguno
    "motor_nuevos": "deepl",            # el mismo juego de opciones
    "clave_deepl": "",
    "clave_anthropic": "",
    "modelo_anthropic": "claude-opus-5",
    "traducir_titulos_al_listar": True,
    "traducir_nuevos_automaticamente": True,
    "puerto": 7717,
    "escuchar_en_red_local": False,
    "pausa_entre_pedidos_seg": 1.2,
    "alerta_telegram_token": "",
    "alerta_telegram_chat": "",
    # Si está puesto, los avisos enlazan al sitio publicado en vez de al
    # programa local. Ejemplo: https://mauroarlando-afk.github.io/verbostroika
    "sitio_publico": "",
    "aviso_escritorio": True,
    "maximo_palabras_traduccion_automatica": 12000,
}


def _asegurar_carpetas() -> None:
    for carpeta in (CARPETA_DATOS, CARPETA_SALIDA):
        carpeta.mkdir(parents=True, exist_ok=True)


def leer() -> dict:
    _asegurar_carpetas()
    datos = dict(PREDETERMINADO)
    if ARCHIVO_CONFIG.exists():
        try:
            datos.update(json.loads(ARCHIVO_CONFIG.read_text("utf-8")))
        except (ValueError, OSError):
            pass
    # Las variables de entorno pisan el archivo, para no dejar claves en disco.
    if os.environ.get("DEEPL_API_KEY"):
        datos["clave_deepl"] = os.environ["DEEPL_API_KEY"]
    if os.environ.get("ANTHROPIC_API_KEY"):
        datos["clave_anthropic"] = os.environ["ANTHROPIC_API_KEY"]
    return datos


def guardar(datos: dict) -> None:
    _asegurar_carpetas()
    actual = {}
    if ARCHIVO_CONFIG.exists():
        try:
            actual = json.loads(ARCHIVO_CONFIG.read_text("utf-8"))
        except (ValueError, OSError):
            actual = {}
    actual.update(datos)
    ARCHIVO_CONFIG.write_text(
        json.dumps(actual, ensure_ascii=False, indent=2), "utf-8"
    )
    try:  # en Windows no hay chmod real, pero en otros sistemas protege la clave
        os.chmod(ARCHIVO_CONFIG, 0o600)
    except OSError:
        pass


def orador_por_fecha(fecha_iso: str) -> str:
    for desde, hasta, nombre in PRESIDENCIAS:
        if desde <= fecha_iso < hasta:
            return nombre
    return "Vladímir Putin"


def huecos_sin_putin() -> list[dict]:
    """Los tramos del período cubierto en los que Putin NO fue presidente.

    Se deduce de PRESIDENCIAS, que es lo mismo que decide qué entra al
    archivo: así el pie de la pantalla no puede decir una cosa distinta de
    la que hace el programa.
    """
    huecos = []
    for desde, hasta, nombre in PRESIDENCIAS:
        if nombre != "Vladímir Putin":
            huecos.append({
                "desde": desde, "hasta": hasta, "quien": nombre,
                "anios": f"{desde[:4]}-{hasta[:4]}",
            })
    return huecos


def era_presidente(fecha_iso: str) -> bool:
    """Si ese día Putin era presidente de Rusia.

    El archivo guarda discursos de Putin PRESIDENTE, igual que VERBOSIERRA
    corta el día que asumió Milei. Entre el 7 de mayo de 2008 y el 7 de mayo
    de 2012 Putin fue primer ministro y el presidente era Medvédev: lo que
    dijo en esos cuatro años no entra, aunque kremlin.ru lo publique.

    Hoy el sitio no trae nada de ese período, porque era el sitio de
    Medvédev. Esto está igual: una regla escrita vale más que una
    casualidad, y si mañana el Kremlin republica archivo viejo, el programa
    ya sabe qué hacer.
    """
    if not fecha_iso:
        return True
    return orador_por_fecha(fecha_iso[:10]) == "Vladímir Putin"
