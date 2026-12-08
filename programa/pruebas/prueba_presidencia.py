"""Que el archivo guarde a Putin PRESIDENTE y a nadie más.

Entre el 7 de mayo de 2008 y el 7 de mayo de 2012 Putin fue primer
ministro y el presidente era Medvédev. Lo que dijo en esos cuatro años no
entra al archivo, igual que VERBOSIERRA corta el día que asumió Milei.
"""

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from verbostroika import config  # noqa: E402

BIEN = 0
MAL = 0


def ok(condicion, que):
    global BIEN, MAL
    if condicion:
        BIEN += 1
        print(f"  ok: {que}")
    else:
        MAL += 1
        print(f"  MAL: {que}")


print("\n== Los dos mandatos de Putin entran")
ok(config.era_presidente("1999-12-31"), "el 31/12/1999, el día que asumió")
ok(config.era_presidente("2004-03-15"), "en el medio del primer mandato")
ok(config.era_presidente("2008-05-06"), "el último día del segundo mandato")
ok(config.era_presidente("2012-05-07"), "el día que volvió, en 2012")
ok(config.era_presidente("2026-11-19"), "hoy")

print("\n== Los cuatro años de Medvédev no entran")
ok(not config.era_presidente("2008-05-07"), "el 7/5/2008, el día que asumió Medvédev")
ok(not config.era_presidente("2009-01-01"), "en el medio")
ok(not config.era_presidente("2012-05-06"), "el último día")

print("\n== Casos raros")
ok(config.era_presidente(""), "sin fecha no se descarta nada")
ok(config.era_presidente("2026-11-19T10:00:00"), "con hora pegada también funciona")

print("\n== El orador que corresponde a cada fecha")
ok(config.orador_por_fecha("2010-06-01") == "Dmitri Medvédev",
   "2010 es de Medvédev")
ok(config.orador_por_fecha("2013-06-01") == "Vladímir Putin",
   "2013 es de Putin")

print("\n== El hueco que se muestra en pantalla sale de la misma tabla")
huecos = config.huecos_sin_putin()
ok(len(huecos) == 1, "hay un solo tramo sin Putin")
ok(huecos[0]["anios"] == "2008-2012", "y va de 2008 a 2012")
ok(huecos[0]["quien"] == "Dmitri Medvédev", "y era Medvédev")
ok(all(not config.era_presidente(h["desde"]) for h in huecos),
   "lo que el pie dice que falta es justo lo que el archivo descarta")

print()
if MAL:
    print(f"{MAL} fallaron, {BIEN} bien.")
    raise SystemExit(1)
print("Todo en orden.")
