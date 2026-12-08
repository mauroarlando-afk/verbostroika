"""Motores de traducción. Solo biblioteca estándar; Argos es opcional."""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from .. import config
from . import glosario

MOTORES = {
    "claude": "Claude (API de Anthropic) — la mejor calidad, se paga por uso",
    "deepl": "DeepL — muy buena, 500.000 caracteres gratis por mes",
    "argos": "Argos Translate — sin internet, sin límite, calidad razonable",
    "ninguno": "Sin traductor — la app muestra el original en inglés",
}


class ErrorDeTraduccion(RuntimeError):
    pass


class Traductor:
    nombre = "ninguno"
    etiqueta = "Sin traductor"

    def disponible(self) -> tuple[bool, str]:
        return False, "No hay traductor configurado."

    def traducir_muchos(self, textos: list[str]) -> list[str]:
        raise ErrorDeTraduccion("No hay traductor configurado.")

    # ------------------------------------------------------------------ apoyo
    def traducir_uno(self, texto: str) -> str:
        if not (texto or "").strip():
            return texto
        return self.traducir_muchos([texto])[0]

    @staticmethod
    def _pulir(textos: list[str]) -> list[str]:
        return [glosario.aplicar(t) for t in textos]


# --------------------------------------------------------------------- Claude
class TraductorClaude(Traductor):
    nombre = "claude"
    etiqueta = "Claude (Anthropic)"
    URL = "https://api.anthropic.com/v1/messages"
    LIMITE_BLOQUE = 12000  # caracteres por pedido

    def __init__(self, clave: str, modelo: str = "claude-opus-5"):
        self.clave = (clave or "").strip()
        self.modelo = modelo or "claude-opus-5"

    def disponible(self) -> tuple[bool, str]:
        if not self.clave:
            return False, (
                "Falta la clave de Anthropic. Ponela con: "
                "VERBOSTROIKA configurar --motor-nuevos claude --clave TU_CLAVE"
            )
        return True, "Listo."

    def _pedir(self, cuerpo: dict) -> dict:
        datos = json.dumps(cuerpo).encode("utf-8")
        pedido = urllib.request.Request(
            self.URL,
            data=datos,
            headers={
                "content-type": "application/json",
                "x-api-key": self.clave,
                "anthropic-version": "2023-06-01",
                "user-agent": config.AGENTE,
            },
        )
        ultimo = None
        for intento in range(4):
            try:
                with urllib.request.urlopen(pedido, timeout=180) as r:
                    return json.loads(r.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                detalle = e.read().decode("utf-8", "replace")[:300]
                if e.code in (429, 500, 502, 503, 529):
                    ultimo = f"{e.code}: {detalle}"
                    time.sleep(min(60, 3 * (2**intento)))
                    continue
                if e.code == 401:
                    raise ErrorDeTraduccion(
                        "Anthropic rechazó la clave (401). Revisá la clave."
                    ) from e
                raise ErrorDeTraduccion(f"Anthropic devolvió {e.code}: {detalle}") from e
            except Exception as e:
                ultimo = str(e)
                time.sleep(min(60, 3 * (2**intento)))
        raise ErrorDeTraduccion(f"No se pudo hablar con Anthropic: {ultimo}")

    def traducir_muchos(self, textos: list[str]) -> list[str]:
        salida: list[str] = []
        for grupo in _agrupar(textos, self.LIMITE_BLOQUE, 40):
            salida.extend(self._traducir_grupo(grupo))
        return self._pulir(salida)

    def _traducir_grupo(self, grupo: list[str]) -> list[str]:
        numerados = "\n".join(
            f"<p n=\"{i}\">{t}</p>" for i, t in enumerate(grupo, 1)
        )
        sistema = (
            "Sos traductor profesional de discurso político ruso al español. "
            "Traducís del inglés (traducción oficial del Kremlin) al español "
            "neutro, claro y periodístico, apto para publicar en un medio "
            "argentino.\n"
            "Reglas: traducí literal en el contenido y natural en la forma; "
            "mantené el registro del orador, incluida la ironía y la dureza; "
            "no suavices, no censures y no agregues explicaciones, notas, "
            "aclaraciones ni corchetes; no resumas; conservá nombres propios, "
            "cifras y fechas exactamente; usá comillas latinas «» para las "
            "citas internas.\n" + glosario.instruccion() + "\n"
            "Devolvé EXACTAMENTE un bloque <p n=\"N\"> por cada bloque "
            "recibido, con el mismo número, en el mismo orden, sin texto "
            "fuera de los bloques."
        )
        respuesta = self._pedir(
            {
                "model": self.modelo,
                "max_tokens": 16000,
                "temperature": 0,
                "system": sistema,
                "messages": [{"role": "user", "content": numerados}],
            }
        )
        texto = "".join(
            p.get("text", "") for p in respuesta.get("content", []) if isinstance(p, dict)
        )
        partes = dict(
            (int(n), t.strip())
            for n, t in re.findall(
                r'<p n="(\d+)">(.*?)</p>', texto, re.S
            )
        )
        if len(partes) != len(grupo):
            # Si el formato no vino completo, traduzco de a uno.
            if len(grupo) == 1:
                limpio = re.sub(r"</?p[^>]*>", "", texto).strip()
                if not limpio:
                    raise ErrorDeTraduccion("Claude devolvió una respuesta vacía.")
                return [limpio]
            return [self._traducir_grupo([t])[0] for t in grupo]
        return [partes[i] for i in range(1, len(grupo) + 1)]


# ---------------------------------------------------------------------- DeepL
class TraductorDeepL(Traductor):
    nombre = "deepl"
    etiqueta = "DeepL"
    LIMITE_BLOQUE = 24000
    MAXIMO_TEXTOS = 45

    def __init__(self, clave: str):
        self.clave = (clave or "").strip()

    @property
    def url(self) -> str:
        libre = self.clave.endswith(":fx")
        return (
            "https://api-free.deepl.com/v2/translate"
            if libre
            else "https://api.deepl.com/v2/translate"
        )

    def disponible(self) -> tuple[bool, str]:
        if not self.clave:
            return False, (
                "Falta la clave de DeepL. Se saca gratis en "
                "deepl.com/pro-api y se pone con: "
                "VERBOSTROIKA configurar --motor-nuevos deepl --clave TU_CLAVE"
            )
        return True, "Listo."

    def traducir_muchos(self, textos: list[str]) -> list[str]:
        salida: list[str] = []
        for grupo in _agrupar(textos, self.LIMITE_BLOQUE, self.MAXIMO_TEXTOS):
            salida.extend(self._traducir_grupo(grupo))
        return self._pulir(salida)

    def _traducir_grupo(self, grupo: list[str]) -> list[str]:
        campos = [("source_lang", "EN"), ("target_lang", "ES"),
                  ("preserve_formatting", "1"), ("split_sentences", "1")]
        campos += [("text", t) for t in grupo]
        datos = urllib.parse.urlencode(campos).encode("utf-8")
        pedido = urllib.request.Request(
            self.url,
            data=datos,
            headers={
                "Authorization": f"DeepL-Auth-Key {self.clave}",
                "Content-Type": "application/x-www-form-urlencoded",
                "User-Agent": config.AGENTE,
            },
        )
        ultimo = None
        for intento in range(4):
            try:
                with urllib.request.urlopen(pedido, timeout=120) as r:
                    cuerpo = json.loads(r.read().decode("utf-8"))
                return [t.get("text", "") for t in cuerpo.get("translations", [])]
            except urllib.error.HTTPError as e:
                detalle = e.read().decode("utf-8", "replace")[:300]
                if e.code == 403:
                    raise ErrorDeTraduccion(
                        "DeepL rechazó la clave (403). Revisá la clave."
                    ) from e
                if e.code == 456:
                    raise ErrorDeTraduccion(
                        "Se agotó la cuota mensual de DeepL. Podés esperar al "
                        "próximo mes, pasar a otro motor con "
                        "'VERBOSTROIKA configurar --motor claude' o instalar el "
                        "traductor sin internet."
                    ) from e
                if e.code in (429, 500, 502, 503):
                    ultimo = f"{e.code}: {detalle}"
                    time.sleep(min(60, 3 * (2**intento)))
                    continue
                raise ErrorDeTraduccion(f"DeepL devolvió {e.code}: {detalle}") from e
            except Exception as e:
                ultimo = str(e)
                time.sleep(min(60, 3 * (2**intento)))
        raise ErrorDeTraduccion(f"No se pudo hablar con DeepL: {ultimo}")


# ---------------------------------------------------------------------- Argos
class TraductorArgos(Traductor):
    nombre = "argos"
    etiqueta = "Argos Translate (sin internet)"

    def __init__(self):
        self._traduccion = None

    def _cargar(self):
        if self._traduccion is not None:
            return self._traduccion
        try:
            from argostranslate import package, translate
        except ImportError as e:
            raise ErrorDeTraduccion(
                "Argos Translate no está instalado. Ejecutá "
                "INSTALAR_TRADUCTOR_SIN_INTERNET.bat una sola vez."
            ) from e
        idiomas = translate.get_installed_languages()
        origen = next((l for l in idiomas if l.code == "en"), None)
        destino = next((l for l in idiomas if l.code == "es"), None)
        if not origen or not destino:
            try:
                package.update_package_index()
                disponibles = package.get_available_packages()
                paquete = next(
                    p for p in disponibles if p.from_code == "en" and p.to_code == "es"
                )
                package.install_from_path(paquete.download())
                idiomas = translate.get_installed_languages()
                origen = next(l for l in idiomas if l.code == "en")
                destino = next(l for l in idiomas if l.code == "es")
            except Exception as e:
                raise ErrorDeTraduccion(
                    "Falta el paquete inglés→español de Argos y no se pudo "
                    f"bajar: {e}"
                ) from e
        self._traduccion = origen.get_translation(destino)
        return self._traduccion

    def disponible(self) -> tuple[bool, str]:
        try:
            self._cargar()
            return True, "Listo (traduce sin internet)."
        except ErrorDeTraduccion as e:
            return False, str(e)

    def traducir_muchos(self, textos: list[str]) -> list[str]:
        motor = self._cargar()
        salida = []
        for t in textos:
            salida.append(motor.translate(t) if (t or "").strip() else t)
        return self._pulir(salida)


# ------------------------------------------------------------------- fábrica
def obtener(cfg: dict | None = None, motor: str | None = None) -> Traductor:
    cfg = cfg or config.leer()
    motor = (motor or cfg.get("motor_traduccion") or "ninguno").lower()
    if motor == "claude":
        return TraductorClaude(cfg.get("clave_anthropic", ""),
                               cfg.get("modelo_anthropic", "claude-opus-5"))
    if motor == "deepl":
        return TraductorDeepL(cfg.get("clave_deepl", ""))
    if motor == "argos":
        return TraductorArgos()
    return Traductor()


def _agrupar(textos: list[str], limite_caracteres: int, limite_items: int):
    grupo: list[str] = []
    cuenta = 0
    for t in textos:
        largo = len(t or "")
        if grupo and (cuenta + largo > limite_caracteres or len(grupo) >= limite_items):
            yield grupo
            grupo, cuenta = [], 0
        grupo.append(t or "")
        cuenta += largo
    if grupo:
        yield grupo


# ------------------------------------------------------- traducir un discurso
def traducir_bloques(
    bloques: list[dict], traductor: Traductor, avisar=None
) -> list[dict]:
    """Traduce los párrafos manteniendo la estructura de oradores."""
    indices = [
        i
        for i, b in enumerate(bloques)
        if b.get("clase") != "corte" and (b.get("texto") or "").strip()
    ]
    originales = [bloques[i]["texto"] for i in indices]
    if avisar:
        avisar(0, len(originales))
    traducidos = traductor.traducir_muchos(originales)
    if len(traducidos) != len(originales):
        raise ErrorDeTraduccion(
            f"El traductor devolvió {len(traducidos)} párrafos de "
            f"{len(originales)}; no se guarda una traducción incompleta."
        )
    salida: list[dict] = []
    por_indice = dict(zip(indices, traducidos))
    for i, b in enumerate(bloques):
        nuevo = dict(b)
        if i in por_indice:
            nuevo["texto"] = por_indice[i]
        salida.append(nuevo)
    if avisar:
        avisar(len(originales), len(originales))
    return salida
