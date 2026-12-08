@echo off
chcp 65001 >nul
title VERBOSTROIKA - Arreglar lo que quedo en ingles
cd /d "%~dp0"
set "PY=py -3"
where py >nul 2>&1 || set "PY=python"
echo.
echo   El traductor sin internet a veces devuelve la oracion en ingles
echo   tal cual, sin avisar. Esto lo arregla en tres frentes:
echo.
echo     - los vocativos ("Colleagues," quedaba sin traducir)
echo     - las oraciones sueltas en ingles dentro de los parrafos
echo     - el cargo del orador, que nunca paso por el traductor
echo       ("Defence Minister Sergei Shoigu")
echo.
echo   Primero te muestra que cambiaria, sin tocar nada. Despues te
echo   pregunta si lo hacemos.
echo.
echo   IMPORTANTE: no lo corras al mismo tiempo que
echo   TRAER_LUGARES_Y_ETIQUETAS.bat ni que ACTUALIZAR_AHORA.bat.
echo   Los dos escriben en la misma base y se pisan.
echo.
echo   Tarda un rato largo. Se puede cortar con Ctrl+C y volver a
echo   correrlo: sigue donde quedo.
echo.
pause
echo.
%PY% -X utf8 -m verbostroika reparar-ingles --probar --limite 300
if errorlevel 1 goto fallo
echo.
echo   (eso fue una prueba sobre los primeros 300 discursos)
echo.
set "RESPUESTA="
set /p "RESPUESTA=Lo hacemos sobre todo el archivo? Escribi SI y apreta Enter: "
if /I not "%RESPUESTA%"=="SI" goto cancelado
echo.
%PY% -X utf8 -m verbostroika reparar-ingles
if errorlevel 1 goto fallo
echo.
echo   Listo.
echo   Para verlo en el celular, corre despues:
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
