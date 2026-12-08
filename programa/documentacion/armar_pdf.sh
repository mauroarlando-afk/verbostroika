#!/bin/sh
# Convierte los tres documentos de VERBOSTROIKA a PDF con Chrome sin ventana.
# Uso:  sh armar_pdf.sh
# Los PDF quedan en esta misma carpeta.

set -eu

CARPETA="$(cd "$(dirname "$0")" && pwd)"
CHROME="/usr/bin/google-chrome"

if [ ! -x "$CHROME" ]; then
  echo "No encuentro Chrome en $CHROME" >&2
  exit 1
fi

armar() {
  entrada="$CARPETA/$1"
  salida="$CARPETA/$2"
  if [ ! -f "$entrada" ]; then
    echo "Falta el archivo $entrada" >&2
    exit 1
  fi
  echo "Armando: $2"
  "$CHROME" \
    --headless=new \
    --no-sandbox \
    --disable-gpu \
    --no-pdf-header-footer \
    --print-to-pdf="$salida" \
    "$entrada"
}

armar "manual.html"     "VERBOSTROIKA - Manual de uso.pdf"
armar "que-falta.html"  "VERBOSTROIKA - Lo que falta.pdf"
armar "que-tiene.html"  "VERBOSTROIKA - Lo que tiene.pdf"

echo
echo "Listo. En $CARPETA:"
ls -la "$CARPETA"/*.pdf
