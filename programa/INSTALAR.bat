@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
title VERBOSTROIKA - Instalacion
cd /d "%~dp0"

echo.
echo ================================================================
echo   VERBOSTROIKA
echo   Archivo de los discursos de Vladimir Putin, en espanol
echo ================================================================
echo.
echo   Esto hace tres cosas:
echo     1. Revisa que tengas Python (y lo instala si falta).
echo     2. Prepara la carpeta de datos.
echo     3. Abre la aplicacion.
echo.
echo   No instala nada mas y no toca otras carpetas de la computadora.
echo.
pause

echo.
echo [1/3] Buscando Python...
set "PY="
where py >nul 2>&1 && set "PY=py -3"
if not defined PY (
  where python >nul 2>&1 && set "PY=python"
)

if defined PY (
  for /f "tokens=2 delims= " %%v in ('%PY% -V 2^>^&1') do set "VER=%%v"
  echo       Encontrado: Python !VER!
) else (
  echo       No encontre Python. Lo instalo con winget.
  where winget >nul 2>&1
  if errorlevel 1 (
    echo.
    echo   !! No tenes winget, asi que hay que instalar Python a mano:
    echo      1. Entra a  https://www.python.org/downloads/
    echo      2. Baja la version para Windows y ejecutala.
    echo      3. IMPORTANTE: marca la casilla "Add python.exe to PATH".
    echo      4. Cuando termine, volve a ejecutar este INSTALAR.bat
    echo.
    pause
    exit /b 1
  )
  winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
  echo.
  echo   Python quedo instalado. Cerra esta ventana y volve a ejecutar
  echo   INSTALAR.bat para que Windows tome el cambio.
  echo.
  pause
  exit /b 0
)

echo.
echo [2/3] Preparando el archivo...
echo       Si es la primera vez, tiene que descomprimir los 9.106
echo       discursos. Tarda uno o dos minutos. No cierres la ventana.
echo.
%PY% -m verbostroika estado
if errorlevel 1 (
  echo.
  echo   !! Algo fallo al preparar el programa. Proba DIAGNOSTICO.bat
  echo.
  pause
  exit /b 1
)

echo.
echo [3/3] Abriendo la aplicacion...
echo.
echo   Se va a abrir en el navegador, con las 9.106 transcripciones ya
echo   cargadas y los titulos en espanol.
echo.
echo   Para que los discursos tambien esten en espanol, ejecuta una vez
echo   INSTALAR_TRADUCTOR_SIN_INTERNET.bat y despues deja corriendo
echo   TRADUCIR_DE_NOCHE.bat mientras dormis.
echo.
echo   Para cerrar el programa: cerra esta ventana negra.
echo.
%PY% -m verbostroika servir
pause
