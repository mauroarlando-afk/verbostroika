"""Corridas sin ventana: que la tarea programada no se muera muda.

Qué problema cubre. La tarea programada de Windows corre el programa con
pythonw.exe, el Python sin ventana, para no abrir una consola negra cada dos
horas. Sin consola, sys.stdout y sys.stderr valen None, y cualquier cosa que
quiera escribir -- un print del programa, o un aviso que imprima por su
cuenta una biblioteca como el traductor -- revienta con AttributeError y mata
la corrida donde esté. El discurso ya quedó guardado y lo que venía después
(el lugar, la traducción) no se hace, sin que quede un renglón explicando
nada.

Esta prueba simula esa situación poniendo las dos salidas en None.
"""

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from verbostroika import cli, config  # noqa: E402

fallas: list[str] = []


def ok(cond, mensaje):
    print(("  ok: " if cond else "  FALLA: ") + mensaje)
    if not cond:
        fallas.append(mensaje)


CORRIDAS = config.CARPETA_DATOS / "CORRIDAS.txt"


def limpiar():
    if CORRIDAS.exists():
        CORRIDAS.unlink()


class sin_consola:
    """Deja sys.stdout y sys.stderr en None, como pythonw.exe."""

    def __enter__(self):
        cli._sin_consola = False
        self.o, self.e = sys.stdout, sys.stderr
        sys.stdout = None
        sys.stderr = None

    def __exit__(self, *e):
        sys.stdout, sys.stderr = self.o, self.e
        cli._sin_consola = False
        return False


# ---------------------------------------------------------------------------
print("== Sin consola, un comando normal termina bien y deja rastro")
limpiar()
with sin_consola():
    rc = cli.principal(["estado"])
ok(rc == 0, f"el comando termina sin error ({rc})")
ok(CORRIDAS.exists(), "se creó datos/CORRIDAS.txt")
texto = CORRIDAS.read_text(encoding="utf-8") if CORRIDAS.exists() else ""
ok("corrida automatica: estado" in texto, "anotó qué corrida fue")
ok(len(texto) > 200, f"y guardó la salida del comando ({len(texto)} caracteres)")

print()
print("== Sin consola, si algo revienta queda anotado con el error completo")


def explota(args):
    raise RuntimeError("algo revento a mitad de camino")


guardado = cli.cmd_estado
cli.cmd_estado = explota
try:
    with sin_consola():
        rc = cli.principal(["estado"])
finally:
    cli.cmd_estado = guardado
ok(rc == 2, f"devuelve error en vez de morirse muda ({rc})")
texto = CORRIDAS.read_text(encoding="utf-8")
ok("SE CORTO CON ESTE ERROR" in texto, "dice que se cortó")
ok("algo revento a mitad de camino" in texto, "con el error textual")
ok("Traceback" in texto, "y con el traceback entero")

print()
print("== Con consola, nada cambia")
limpiar()
rc = cli.principal(["estado"])
ok(rc == 0, f"el comando termina bien ({rc})")
ok(not CORRIDAS.exists(), "y no escribe ningún archivo de corridas")

print()
print("== El archivo de corridas no crece para siempre")
limpiar()
CORRIDAS.write_text("x" * (cli.TOPE_CORRIDAS + 50_000), encoding="utf-8")
grande = CORRIDAS.stat().st_size
cli._recortar_corridas()
chico = CORRIDAS.stat().st_size
ok(chico < grande, f"recorta cuando se pasa del tope ({grande} -> {chico})")
ok(chico <= cli.COLA_CORRIDAS + 200,
   f"y deja más o menos la cola prevista ({chico})")
ok("se recorto" in CORRIDAS.read_text(encoding="utf-8")[:120],
   "avisando en el archivo que se recortó")
limpiar()

print()
if fallas:
    print(f"{len(fallas)} falla(s)")
    for f in fallas:
        print(f"  - {f}")
    raise SystemExit(1)
print("Todo en orden.")
