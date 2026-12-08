@echo off
chcp 65001 >nul
title VERBOSTROIKA - Que paso
cd /d "%~dp0"
set "PY=py -3"
where py >nul 2>&1 || set "PY=python"
set "SALIDA=%~dp0datos\QUE_PASO.txt"
echo.
echo   Esto mira el registro interno, corre el diagnostico y la
echo   actualizacion, y guarda TODO en datos\QUE_PASO.txt, errores
echo   incluidos. No cambia ningun ajuste. Puede tardar unos minutos.
echo.
echo   Las claves de los traductores no se escriben en el informe:
echo   solo dice si estan puestas o no.
echo.
pause
echo.
echo   Trabajando. No cierres esta ventana.
echo.
> "%SALIDA%" echo ===== QUE PASO =====
>> "%SALIDA%" echo Fecha: %DATE% %TIME%
>> "%SALIDA%" echo.
>> "%SALIDA%" echo ----- version de Python -----
%PY% -V >> "%SALIDA%" 2>&1
>> "%SALIDA%" echo.
>> "%SALIDA%" echo ----- registro interno ANTES de actualizar -----
%PY% -X utf8 -I herramientas\mirar_registro.py >> "%SALIDA%" 2>&1
>> "%SALIDA%" echo.
>> "%SALIDA%" echo ----- diagnostico -----
%PY% -X utf8 -m verbostroika diagnostico >> "%SALIDA%" 2>&1
>> "%SALIDA%" echo.
>> "%SALIDA%" echo ----- actualizar -----
%PY% -X utf8 -m verbostroika actualizar >> "%SALIDA%" 2>&1
>> "%SALIDA%" echo.
>> "%SALIDA%" echo ----- registro interno DESPUES de actualizar -----
%PY% -X utf8 -I herramientas\mirar_registro.py >> "%SALIDA%" 2>&1
>> "%SALIDA%" echo.
>> "%SALIDA%" echo ----- publicar para el celular -----
%PY% -X utf8 -m verbostroika publicar --destino "%~dp0salida" >> "%SALIDA%" 2>&1
>> "%SALIDA%" echo.
>> "%SALIDA%" echo ===== FIN =====
echo.
echo   Listo. Quedo guardado en:
echo   %SALIDA%
echo.
echo   Avisame y lo leo yo desde aca. No hace falta que copies nada.
echo.
pause
