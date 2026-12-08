"""Avisa cuando hay discursos nuevos: por mail y por Telegram.

Por que escrito a mano y no con una herramienta del mercado de GitHub
---------------------------------------------------------------------
Las acciones de terceros que mandan mails reciben la clave del correo como
parametro: queda en manos de codigo ajeno que se actualiza solo. Esto usa
smtplib, que viene con Python, y la clave no sale de los servidores de
GitHub.

Como se configura
-----------------
Tres datos, guardados como secretos del repositorio (no en el codigo):
  MAIL_USUARIO  la cuenta desde la que sale el aviso (una de Gmail)
  MAIL_CLAVE    la "contrasena de aplicacion" de esa cuenta, no la normal
  MAIL_PARA     a quien le llega, separado por comas

Si falta alguno, no manda nada y no falla: solo lo dice. Asi la
publicacion automatica sigue andando aunque el mail no este configurado.

Para el aviso al celular por Telegram hacen falta dos datos mas:
  TELEGRAM_TOKEN  el del bot, el que da BotFather
  TELEGRAM_CHAT   el canal o la conversacion donde escribe el bot

Cada canal funciona por separado: si esta configurado uno solo, manda por
ese. Si no hay ninguno, lo dice y no falla.

Uso:
  python herramientas/avisar.py --ids 81481 81490 --datos ./datos
  python herramientas/avisar.py --ids 81481 --probar
  python herramientas/avisar.py --el-ultimo
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import smtplib
import ssl
import sys
import urllib.parse
import urllib.request
from email.message import EmailMessage
from email.utils import formatdate

SITIO = "https://mauroarlando-afk.github.io/verbostroika"
# Por defecto Gmail. Se puede cambiar con los secretos MAIL_SERVIDOR y
# MAIL_PUERTO, por ejemplo para mandar desde una cuenta de Outlook
# (smtp.office365.com, puerto 587).
SERVIDOR = os.environ.get("MAIL_SERVIDOR", "").strip() or "smtp.gmail.com"
PUERTO = int(os.environ.get("MAIL_PUERTO", "").strip() or 465)


def buscar(ids: list[str], carpeta: str) -> list[dict]:
    """Trae de la copia publicada los datos de los discursos avisados."""
    faltan = set(str(x) for x in ids)
    hallados: dict[str, dict] = {}
    for ruta in sorted(glob.glob(os.path.join(carpeta, "d", "*.json")), reverse=True):
        if not faltan:
            break
        with open(ruta, encoding="utf-8") as f:
            mes = json.load(f)
        for clave in list(faltan):
            if clave in mes:
                hallados[clave] = mes[clave]
                faltan.discard(clave)
    salida = []
    for clave in ids:
        d = hallados.get(str(clave))
        if not d:
            continue
        bloques = d.get("bloques_es") or []
        copete = ""
        for b in bloques:
            t = (b.get("texto") or "").strip()
            if len(t) > 60:
                copete = t
                break
        salida.append({
            "id": str(clave),
            "titulo": d.get("titulo_es") or d.get("titulo_en") or "(sin título)",
            "fecha": d.get("fecha") or "",
            "lugar": d.get("lugar") or "",
            "tipo": d.get("tipo_nombre") or "",
            "palabras": d.get("palabras") or 0,
            "copete": copete[:400],
            "enlace": f"{SITIO}/#/d/{clave}",
        })
    salida.sort(key=lambda x: x["fecha"], reverse=True)
    return salida


def _dia(fecha: str) -> str:
    """2026-12-07 -> 7 de diciembre de 2026."""
    meses = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
             "agosto", "septiembre", "octubre", "noviembre", "diciembre")
    try:
        a, m, d = fecha.split("-")
        return f"{int(d)} de {meses[int(m) - 1]} de {a}"
    except Exception:
        return fecha


def armar(discursos: list[dict]) -> tuple[str, str, str]:
    """Devuelve (asunto, texto, html)."""
    n = len(discursos)
    if n == 1:
        asunto = f"Putin: {discursos[0]['titulo'][:90]}"
    else:
        asunto = f"Putin: {n} discursos nuevos"

    lineas = []
    for d in discursos:
        lineas.append(f"{_dia(d['fecha'])}")
        lineas.append(d["titulo"])
        detalle = " · ".join(x for x in (d["tipo"], d["lugar"],
                                         f"{d['palabras']:,} palabras".replace(",", ".")) if x)
        if detalle:
            lineas.append(detalle)
        if d["copete"]:
            lineas.append(f"\n{d['copete']}")
        lineas.append(f"\nLeerlo: {d['enlace']}")
        lineas.append("")
        lineas.append("-" * 50)
        lineas.append("")
    texto = (
        f"{'Hay un discurso nuevo' if n == 1 else f'Hay {n} discursos nuevos'} "
        f"en el archivo, ya traducido al castellano.\n\n"
        + "\n".join(lineas)
        + f"\nEl archivo completo: {SITIO}\n"
    )

    filas = []
    for d in discursos:
        detalle = " &middot; ".join(
            _escapar(x) for x in (d["tipo"], d["lugar"]) if x)
        filas.append(f"""
      <tr><td style="padding:22px 0 0 0;border-top:1px solid #d8d2c6">
        <div style="font:500 12px/1.4 Georgia,serif;letter-spacing:.12em;
                    text-transform:uppercase;color:#8a0f1a">{_escapar(_dia(d['fecha']))}</div>
        <div style="font:700 21px/1.3 Georgia,serif;color:#15151a;margin:6px 0 4px">
          <a href="{d['enlace']}" style="color:#15151a;text-decoration:none">{_escapar(d['titulo'])}</a>
        </div>
        <div style="font:400 13px/1.5 Georgia,serif;color:#6b6760">{detalle}</div>
        {f'<div style="font:400 15px/1.6 Georgia,serif;color:#3a3832;margin:12px 0 0">{_escapar(d["copete"])}</div>' if d['copete'] else ''}
        <div style="margin:16px 0 22px">
          <a href="{d['enlace']}" style="font:500 14px/1 Georgia,serif;color:#8a0f1a;
             text-decoration:none;border-bottom:1px solid #c9a227;padding-bottom:3px">Leer el discurso completo</a>
        </div>
      </td></tr>""")

    html = f"""<!DOCTYPE html>
<html lang="es"><body style="margin:0;padding:0;background:#f3efe6">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"
       style="background:#f3efe6;padding:32px 16px">
 <tr><td align="center">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0"
         style="max-width:600px;background:#fffdf8;border:1px solid #d8d2c6">
   <tr><td style="padding:28px 32px 20px;border-bottom:3px solid #8a0f1a">
     <div style="font:700 13px/1 Georgia,serif;letter-spacing:.3em;color:#8a0f1a">VERBOSTROIKA</div>
     <div style="font:400 13px/1.5 Georgia,serif;color:#6b6760;margin-top:8px">
       {'Un discurso nuevo' if len(discursos) == 1 else f'{len(discursos)} discursos nuevos'},
       traducidos al castellano
     </div>
   </td></tr>
   <tr><td style="padding:0 32px">
     <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
       {''.join(filas)}
     </table>
   </td></tr>
   <tr><td style="padding:22px 32px 28px;background:#f3efe6;border-top:1px solid #d8d2c6">
     <a href="{SITIO}" style="font:500 14px/1 Georgia,serif;color:#15151a;text-decoration:none">
       Ver el archivo completo &rarr;</a>
     <div style="font:400 12px/1.6 Georgia,serif;color:#8a847a;margin-top:12px">
       Traducido del inglés de kremlin.ru. Aviso automático.
     </div>
   </td></tr>
  </table>
 </td></tr>
</table>
</body></html>"""
    return asunto, texto, html


def _escapar(s: str) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def enviar(discursos: list[dict], usuario: str, clave: str,
           para: list[str]) -> None:
    asunto, texto, html = armar(discursos)
    m = EmailMessage()
    m["Subject"] = asunto
    m["From"] = f"VERBOSTROIKA <{usuario}>"
    m["To"] = ", ".join(para)
    m["Date"] = formatdate(localtime=True)
    m.set_content(texto)
    m.add_alternative(html, subtype="html")
    contexto = ssl.create_default_context()
    if PUERTO == 587:
        # Outlook y la mayoria de los servidores de empresa: se abre sin
        # cifrar y se cifra despues con STARTTLS.
        with smtplib.SMTP(SERVIDOR, PUERTO, timeout=60) as s:
            s.starttls(context=contexto)
            s.login(usuario, clave)
            s.send_message(m)
    else:
        with smtplib.SMTP_SSL(SERVIDOR, PUERTO, context=contexto, timeout=60) as s:
            s.login(usuario, clave)
            s.send_message(m)


def _mas_reciente(carpeta: str) -> str | None:
    """El número del discurso con fecha más alta, para la prueba del aviso."""
    mejor = None
    for ruta in sorted(glob.glob(os.path.join(carpeta, "d", "*.json")), reverse=True)[:2]:
        with open(ruta, encoding="utf-8") as f:
            for clave, d in json.load(f).items():
                if mejor is None or (d.get("fecha") or "") > mejor[1]:
                    mejor = (clave, d.get("fecha") or "")
    return mejor[0] if mejor else None


def armar_telegram(discursos: list[dict]) -> str:
    """El mensaje de Telegram: corto, con un enlace por discurso."""
    n = len(discursos)
    piezas = [f"<b>{'1 discurso nuevo de Putin' if n == 1 else f'{n} discursos nuevos de Putin'}</b>"]
    for d in discursos[:10]:
        piezas.append(
            f"{_dia(d['fecha'])}\n"
            f"<a href=\"{d['enlace']}\">{_escapar(d['titulo'])}</a>"
        )
    if n > 10:
        piezas.append(f"…y {n - 10} más")
    return "\n\n".join(piezas)


def enviar_telegram(discursos: list[dict], token: str, chat: str) -> tuple[bool, str]:
    """Manda el aviso por Telegram. No usa bibliotecas de terceros."""
    datos = urllib.parse.urlencode({
        "chat_id": chat,
        "text": armar_telegram(discursos),
        "parse_mode": "HTML",
        "disable_web_page_preview": "false",
    }).encode("utf-8")
    try:
        pedido = urllib.request.Request(
            f"https://api.telegram.org/bot{token}/sendMessage", data=datos)
        with urllib.request.urlopen(pedido, timeout=30) as r:
            respuesta = json.loads(r.read().decode("utf-8"))
        if respuesta.get("ok"):
            return True, "enviado"
        return False, str(respuesta.get("description") or respuesta)[:200]
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"[:200]


def principal() -> int:
    p = argparse.ArgumentParser(description="Avisa de los discursos nuevos")
    p.add_argument("--ids", nargs="*", default=[], help="números de los discursos nuevos")
    p.add_argument("--datos", default="./datos", help="carpeta publicada")
    p.add_argument("--probar", action="store_true",
                   help="armar el mail y mostrarlo, sin enviarlo")
    p.add_argument("--el-ultimo", action="store_true",
                   help="mandar el aviso del discurso más reciente, para probar")
    a = p.parse_args()

    if a.el_ultimo and not a.ids:
        ultimo = _mas_reciente(a.datos)
        if not ultimo:
            print("No encontré ningún discurso en", a.datos)
            return 0
        a.ids = [ultimo]
        print("Prueba con el discurso más reciente:", ultimo)

    if not a.ids:
        print("No hay discursos nuevos: no se manda nada.")
        return 0

    discursos = buscar(a.ids, a.datos)
    if not discursos:
        print(f"No encontré los discursos {a.ids} en {a.datos}: no se manda nada.")
        return 0

    if a.probar:
        asunto, texto, html = armar(discursos)
        print("ASUNTO:", asunto)
        print()
        print(texto)
        with open("aviso-de-prueba.html", "w", encoding="utf-8") as f:
            f.write(html)
        print("(el mail con formato quedó en aviso-de-prueba.html)")
        return 0

    hubo_alguno = False

    # --- mail
    usuario = os.environ.get("MAIL_USUARIO", "").strip()
    clave = os.environ.get("MAIL_CLAVE", "").strip()
    para = [x.strip() for x in os.environ.get("MAIL_PARA", "").split(",") if x.strip()]
    if usuario and clave and para:
        hubo_alguno = True
        try:
            enviar(discursos, usuario, clave, para)
            print(f"Mail enviado a {len(para)} destinatario(s): "
                  f"{', '.join(x.split('@')[0] + '@…' for x in para)}")
        except Exception as e:
            # Que no falle la publicacion por un problema del correo.
            print(f"No pude mandar el mail: {type(e).__name__}: {e}")
    else:
        faltan = [n for n, v in (("MAIL_USUARIO", usuario), ("MAIL_CLAVE", clave),
                                 ("MAIL_PARA", para)) if not v]
        print(f"Mail: sin configurar (falta {', '.join(faltan)}).")

    # --- telegram
    token = os.environ.get("TELEGRAM_TOKEN", "").strip()
    chat = os.environ.get("TELEGRAM_CHAT", "").strip()
    if token and chat:
        hubo_alguno = True
        bien, detalle = enviar_telegram(discursos, token, chat)
        print(f"Telegram: {'enviado' if bien else 'NO se pudo — ' + detalle}")
    else:
        faltan = [n for n, v in (("TELEGRAM_TOKEN", token),
                                 ("TELEGRAM_CHAT", chat)) if not v]
        print(f"Telegram: sin configurar (falta {', '.join(faltan)}).")

    if not hubo_alguno:
        print("Se publicó igual. Para que avise, hay que cargar los secretos.")
    return 0


if __name__ == "__main__":
    raise SystemExit(principal())
