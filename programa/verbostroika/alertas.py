"""Alertas de discursos nuevos: aviso en Windows, Telegram y archivo de novedades."""

from __future__ import annotations

import json
import subprocess
import urllib.parse
import urllib.request
from datetime import datetime

from . import config

PLANTILLA_TOAST = r"""
$ErrorActionPreference = 'Stop'
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom, ContentType = WindowsRuntime] | Out-Null
$xml = New-Object Windows.Data.Xml.Dom.XmlDocument
$xml.LoadXml(@'
<toast activationType="protocol" launch="LAUNCH_URL">
  <visual><binding template="ToastGeneric">
    <text>TITULO</text>
    <text>CUERPO</text>
  </binding></visual>
</toast>
'@)
$toast = New-Object Windows.UI.Notifications.ToastNotification $xml
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('Microsoft.Windows.Explorer').Show($toast)
"""


def _escapar_xml(t: str) -> str:
    return (
        (t or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def aviso_escritorio(titulo: str, cuerpo: str, abrir: str = "") -> tuple[bool, str]:
    """Muestra un aviso de Windows. Devuelve (salió bien, detalle)."""
    guion = (
        PLANTILLA_TOAST.replace("TITULO", _escapar_xml(titulo))
        .replace("CUERPO", _escapar_xml(cuerpo))
        .replace("LAUNCH_URL", _escapar_xml(abrir or "https://en.kremlin.ru"))
    )
    try:
        r = subprocess.run(
            [
                "powershell", "-NoProfile", "-NonInteractive",
                "-ExecutionPolicy", "Bypass", "-Command", guion,
            ],
            capture_output=True,
            text=True,
            timeout=40,
        )
        if r.returncode == 0:
            return True, "aviso mostrado"
        detalle = (r.stderr or r.stdout or "").strip()[:300]
    except FileNotFoundError:
        return False, "PowerShell no está disponible (¿no es Windows?)"
    except Exception as e:
        return False, str(e)

    # Respaldo: globo del shell, que se cierra solo.
    try:
        texto = f"{titulo}\n\n{cuerpo}".replace("'", " ")
        r2 = subprocess.run(
            [
                "powershell", "-NoProfile", "-NonInteractive", "-Command",
                f"(New-Object -ComObject Wscript.Shell).Popup('{texto}',12,"
                f"'{config.NOMBRE}',64) | Out-Null",
            ],
            capture_output=True,
            text=True,
            timeout=40,
        )
        if r2.returncode == 0:
            return True, "aviso mostrado (respaldo)"
    except Exception:
        pass
    return False, detalle or "no se pudo mostrar el aviso"


def telegram(mensaje: str, cfg: dict | None = None) -> tuple[bool, str]:
    cfg = cfg or config.leer()
    token = (cfg.get("alerta_telegram_token") or "").strip()
    chat = (cfg.get("alerta_telegram_chat") or "").strip()
    if not token or not chat:
        return False, "Telegram no está configurado."
    datos = urllib.parse.urlencode(
        {
            "chat_id": chat,
            "text": mensaje[:4000],
            "parse_mode": "HTML",
            "disable_web_page_preview": "false",
        }
    ).encode()
    try:
        pedido = urllib.request.Request(
            f"https://api.telegram.org/bot{token}/sendMessage", data=datos
        )
        with urllib.request.urlopen(pedido, timeout=30) as r:
            cuerpo = json.loads(r.read().decode("utf-8"))
        return bool(cuerpo.get("ok")), "enviado"
    except Exception as e:
        return False, str(e)


def archivo_de_novedades(nuevos: list[dict], puerto: int = 0) -> str:
    config._asegurar_carpetas()
    puerto = puerto or config.leer().get("puerto", 7717)
    ruta = config.CARPETA_DATOS / "NOVEDADES.txt"
    lineas = [
        f"{config.NOMBRE} — novedades del "
        f"{datetime.now().strftime('%d/%m/%Y %H:%M')}",
        "",
    ]
    for d in nuevos:
        falta = "" if d.get("traducido", True) else "  (todavía sin traducir)"
        lineas.append(f"[{d['fecha']}] {d.get('titulo_es') or d['titulo_en']}{falta}")
        lineas.append(f"            abrir: http://127.0.0.1:{puerto}/#/d/{d['id']}")
        lineas.append(f"            original: {d['url']}")
    lineas.append("")
    lineas.append(config.ATRIBUCION)
    ruta.write_text("\n".join(lineas), "utf-8")
    return str(ruta)


def avisar_de_nuevos(nuevos: list[dict], cfg: dict | None = None) -> dict:
    """Avisa por todos los canales configurados. Nunca levanta excepción."""
    cfg = cfg or config.leer()
    if not nuevos:
        return {"avisado": False, "motivo": "no hay discursos nuevos"}

    cantidad = len(nuevos)
    primero = nuevos[0]
    titulo = (
        "1 discurso nuevo de Putin"
        if cantidad == 1
        else f"{cantidad} discursos nuevos de Putin"
    )
    nombre = primero.get("titulo_es") or primero["titulo_en"]
    cuerpo = f"{primero['fecha']} — {nombre}"
    # Si el cuerpo todavía está en inglés conviene decirlo acá, antes de que
    # lo abra. Pasa cuando el discurso es muy largo o cuando el traductor
    # bueno no está configurado.
    if primero.get("traducido") is False:
        cuerpo += "\n(todavía sin traducir)"
    if cantidad > 1:
        cuerpo += f"\ny {cantidad - 1} más"

    resultado: dict = {"cantidad": cantidad}
    puerto = cfg.get("puerto", 7717)

    publico = (cfg.get("sitio_publico") or "").strip().rstrip("/")

    def en_la_app(d: dict) -> str:
        """El enlace que abre ese discurso, ya en español.

        Si hay un sitio publicado (el del celular), se usa ese: sirve en
        cualquier aparato. Si no, el del programa local, que solo abre en
        esta computadora."""
        if publico:
            return f"{publico}/#/d/{d['id']}"
        return f"http://127.0.0.1:{puerto}/#/d/{d['id']}"

    enlace_app = en_la_app(primero)

    if cfg.get("aviso_escritorio", True):
        bien, detalle = aviso_escritorio(titulo, cuerpo, abrir=enlace_app)
        resultado["escritorio"] = {"ok": bien, "detalle": detalle}

    if cfg.get("alerta_telegram_token") and cfg.get("alerta_telegram_chat"):
        # Cada discurso con su propio enlace al programa, que es donde está
        # en español. El de kremlin.ru va detrás, como respaldo: es el
        # original en inglés y sirve para chequear contra la fuente.
        piezas = [f"<b>{titulo}</b>"]
        for d in nuevos[:10]:
            nom = d.get("titulo_es") or d["titulo_en"]
            falta = "" if d.get("traducido", True) else " (todavía sin traducir)"
            piezas.append(
                f"• {d['fecha']} — {nom}{falta}\n"
                f"<a href=\"{en_la_app(d)}\">Abrir en VERBOSTROIKA</a>"
                f" · <a href=\"{d['url']}\">original en kremlin.ru</a>"
            )
        if cantidad > 10:
            piezas.append(f"…y {cantidad - 10} más")
        bien, detalle = telegram("\n\n".join(piezas), cfg)
        resultado["telegram"] = {"ok": bien, "detalle": detalle}

    resultado["archivo"] = archivo_de_novedades(nuevos, puerto)
    resultado["avisado"] = True
    return resultado
