@echo off
chcp 65001 >nul
title VERBOSTROIKA - Ver el registro
cd /d "%~dp0"
set "PY=py -3"
where py >nul 2>&1 || set "PY=python"
set "SALIDA=%~dp0datos\REGISTRO.txt"
set "CORR=%~dp0datos\CORRIDAS.txt"
echo.
echo   Esto solo LEE: mira el registro interno y que quedo sin traducir.
echo   No actualiza, no traduce y no cambia ningun ajuste. Tarda segundos.
echo.
> "%SALIDA%" echo ===== REGISTRO =====
>> "%SALIDA%" echo Fecha: %DATE% %TIME%
>> "%SALIDA%" echo.
%PY% -X utf8 -I herramientas\mirar_registro.py >> "%SALIDA%" 2>&1
>> "%SALIDA%" echo.
>> "%SALIDA%" echo ----- corridas automaticas -----
if not exist "%CORR%" goto :sincorridas
>> "%SALIDA%" echo Hay archivo de corridas automaticas. Ultima parte:
%PY% -X utf8 -I herramientas\cola_de_archivo.py "%CORR%" >> "%SALIDA%" 2>&1
goto :fin
:sincorridas
>> "%SALIDA%" echo NO existe datos\CORRIDAS.txt
>> "%SALIDA%" echo O sea: ninguna corrida automatica escribio nada todavia.
:fin
>> "%SALIDA%" echo.
>> "%SALIDA%" echo ===== FIN =====
echo   Listo. Quedo en:
echo   %SALIDA%
echo.
echo   Avisame y lo leo yo.
echo.
pause
