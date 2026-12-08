"""Muestra el final de un archivo de texto. Solo lee.

Existe para que los .bat no tengan que meter código de Python entre
comillas y paréntesis: eso es justo lo que los rompe en Windows.
"""
import io
import sys

COLA = 4000

if len(sys.argv) < 2:
    print("falta el archivo")
    raise SystemExit(1)
try:
    texto = io.open(sys.argv[1], encoding="utf-8", errors="replace").read()
except OSError as e:
    print(f"no se pudo leer: {e}")
    raise SystemExit(1)
if len(texto) > COLA:
    print("[... se muestra solo el final ...]")
    texto = texto[-COLA:]
sys.stdout.write(texto)
