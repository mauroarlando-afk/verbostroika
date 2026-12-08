"""El traductor de lugares del Kremlin.

No traduce con un modelo: traduce por tabla, justamente para que el mismo
lugar diga siempre lo mismo y el filtro por lugar agrupe bien.
"""

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from verbostroika.traduccion.lugares import traducir  # noqa: E402

fallas: list[str] = []


def igual(entra, espera):
    sale = traducir(entra)
    if sale == espera:
        print(f"  ok: {entra!r} -> {sale!r}")
    else:
        fallas.append(f"{entra!r}: esperaba {espera!r} y salió {sale!r}")
        print(f"  FALLA: {entra!r} -> {sale!r} (esperaba {espera!r})")


print("== Los lugares que más se repiten")
igual("The Kremlin, Moscow", "El Kremlin, Moscú")
igual("Moscow", "Moscú")
igual("Novo-Ogaryovo, Moscow Region", "Novo-Ogariovo, Región de Moscú")
igual("St Petersburg", "San Petersburgo")
igual("Sochi", "Sochi")

print("== 'Moscow Region' no se parte en 'Moscú Region'")
igual("Moscow Region", "Región de Moscú")

print("== Lo que no está en la tabla se deja como vino")
igual("Ulan Bator", "Ulan Bator")
igual("Vladivostok, Primorye Territory", "Vladivostok, Primorye Territory")

print("== Vacíos y nulos no rompen")
igual("", "")
igual(None, "")
igual("   Moscow  ", "Moscú")

print("== Es idempotente: traducir dos veces no cambia nada")
una = traducir("The Kremlin, Moscow")
dos = traducir(una)
if una == dos:
    print(f"  ok: {una!r} queda igual al repetir")
else:
    fallas.append(f"no es idempotente: {una!r} -> {dos!r}")
    print(f"  FALLA: {una!r} -> {dos!r}")

print()
if fallas:
    for f in fallas:
        print(" -", f)
    print(f"{len(fallas)} falla(s)")
    raise SystemExit(1)
print("Todo en orden.")
