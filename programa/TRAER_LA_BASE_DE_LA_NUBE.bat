@echo off
chcp 65001 >nul
title VERBOSTROIKA - Traer la base de la nube
cd /d "%~dp0"
set "PY=py -3"
where py >nul 2>&1 || set "PY=python"
set "USUARIO=mauroarlando-afk"
set "REPO=verbostroika"

echo.
echo   Desde que la publicacion es automatica, los discursos nuevos los
echo   trae GitHub, no esta computadora. Entonces la base de aca se queda
echo   atras y la app local muestra menos discursos que el celular.
echo.
echo   Esto la pone al dia: baja lo publicado y rearma la base con eso.
echo   Tarda un par de minutos y no hace falta traducir nada de nuevo.
echo.
echo   Lo que tenes en la base ahora se guarda al lado, por si acaso,
echo   como verbostroika-anterior.db
echo.
pause

where git >nul 2>&1
if errorlevel 1 goto sin_git

echo.
echo [1/3] Bajando lo publicado...
if exist "%~dp0sitio\.git" goto bajar
echo       Es la primera vez: clono el repositorio.
if exist "%~dp0sitio" rmdir /s /q "%~dp0sitio"
git clone https://github.com/%USUARIO%/%REPO%.git "%~dp0sitio"
if errorlevel 1 goto sin_bajar
goto armar

:bajar
cd /d "%~dp0sitio"
git fetch origin main
if errorlevel 1 goto sin_bajar
git reset --hard origin/main
if errorlevel 1 goto sin_bajar
cd /d "%~dp0"

:armar
echo.
echo [2/3] Guardando la base de ahora por si acaso...
rem Sin parentesis a proposito: los bloques if (...) con texto entre
rem comillas rompen en algunas versiones de Windows.
if not exist "%~dp0datos\verbostroika.db" goto sin_base_vieja
copy /y "%~dp0datos\verbostroika.db" "%~dp0datos\verbostroika-anterior.db" >nul
del "%~dp0datos\verbostroika.db"
:sin_base_vieja

echo.
echo [3/3] Rearmando la base con lo publicado...
%PY% -X utf8 herramientas\base_desde_publicado.py "%~dp0sitio\datos"
if errorlevel 1 goto fallo_armar

echo.
echo   Listo. La base quedo igual que el celular.
echo   Para verla, abri VERBOSTROIKA.bat
echo.
echo   Aviso: esto NO trae el texto original en ingles de los discursos
echo   viejos, porque lo publicado no lo lleva. El ingles solo hace falta
echo   si alguna vez queres volver a traducir todo con otro traductor.
echo   La copia anterior quedo en datos\verbostroika-anterior.db
echo.
pause
exit /b 0

:sin_git
echo.
echo   No tenes git instalado. Bajalo de https://git-scm.com/download/win
echo   y volve a ejecutar este archivo.
echo.
pause
exit /b 1

:sin_bajar
echo.
echo   No pude bajar lo publicado. Revisa que tengas internet.
echo   No se toco la base: sigue como estaba.
echo.
pause
exit /b 1

:fallo_armar
echo.
echo   Algo salio mal al rearmar la base. La copia anterior esta en
echo   datos\verbostroika-anterior.db  : copiame lo que dice aca arriba.
echo.
pause
exit /b 1
