@echo off
chcp 65001 >nul
title VERBOSTROIKA - Arreglar los titulos viejos
cd /d "%~dp0"
set "PY=py -3"
where py >nul 2>&1 || set "PY=python"
echo.
echo   Esto vuelve a traducir los titulos que ya estan guardados, con
echo   las reglas nuevas. Primero te muestra cuantos cambiarian y como
echo   quedarian, sin tocar nada. Despues te pregunta si lo hacemos.
echo.
echo   IMPORTANTE: no lo corras al mismo tiempo que
echo   TRAER_LUGARES_Y_ETIQUETAS.bat ni que ACTUALIZAR_AHORA.bat.
echo   Los dos escriben en la misma base y se pisan.
echo.
pause
echo.
%PY% -X utf8 -m verbostroika titulos --rehacer --probar
if errorlevel 1 goto fallo
echo.
set "RESPUESTA="
set /p "RESPUESTA=Lo hacemos? Escribi SI y apreta Enter: "
if /I not "%RESPUESTA%"=="SI" goto cancelado
echo.
%PY% -X utf8 -m verbostroika titulos --rehacer
if errorlevel 1 goto fallo
echo.
echo   Listo. Los titulos quedaron arreglados.
echo   Para verlos en el celular, corre despues:
echo   PUBLICAR_PARA_EL_CELULAR.bat
echo.
pause
exit /b 0

:cancelado
echo.
echo   No se cambio nada.
echo.
pause
exit /b 0

:fallo
echo.
echo   Algo salio mal. Copiame lo que dice aca arriba.
echo.
pause
exit /b 1
