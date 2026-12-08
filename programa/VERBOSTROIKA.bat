@echo off
chcp 65001 >nul
title VERBOSTROIKA
cd /d "%~dp0"
set "PY=py -3"
where py >nul 2>&1 || set "PY=python"
echo.
echo   VERBOSTROIKA se esta abriendo en el navegador.
echo   Para cerrarlo, cerra esta ventana.
echo.
%PY% -m verbostroika servir
if errorlevel 1 (
  echo.
  echo   Algo fallo. Proba ejecutar DIAGNOSTICO.bat para ver que pasa.
  pause
)
