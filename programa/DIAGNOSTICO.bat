@echo off
chcp 65001 >nul
title VERBOSTROIKA - Diagnostico
cd /d "%~dp0"
set "PY=py -3"
where py >nul 2>&1 || set "PY=python"
%PY% -m verbostroika diagnostico
echo.
echo   Si algo dio error, copia esta pantalla y mandamela.
echo.
pause
