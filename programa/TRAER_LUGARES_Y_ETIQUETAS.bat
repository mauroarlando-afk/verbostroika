@echo off
chcp 65001 >nul
title VERBOSTROIKA - Lugares y etiquetas
cd /d "%~dp0"
set "PY=py -3"
where py >nul 2>&1 || set "PY=python"
echo.
echo ==============================================================
echo   TRAER EL LUGAR Y LAS ETIQUETAS DE CADA DISCURSO
echo ==============================================================
echo.
echo   El lugar (El Kremlin, Shenzhen, San Petersburgo) y las
echo   etiquetas oficiales del Kremlin (personas, paises, temas)
echo   estan en la pagina de cada discurso, no en el listado.
echo.
echo   Hasta ahora eso se traia solo para los discursos nuevos, asi
echo   que los 9.106 viejos quedaron sin esos datos. Esto los trae.
echo.
echo   Son unas 8 horas. Pide de a seis paginas a la vez, con pausa:
echo   el sitio recibe menos de un pedido por segundo.
echo.
echo   Se puede cortar con Ctrl+C y seguir despues: cada uno se
echo   guarda apenas llega.
echo.
echo   CONVIENE CORRERLO CUANDO LA TRADUCCION YA TERMINO, para no
echo   pelearle la maquina.
echo.
echo   Mientras corra, Windows NO se va a suspender.
echo.
pause
%PY% -m verbostroika enriquecer
echo.
echo   Si quedaron discursos sin datos, volve a ejecutar este
echo   archivo para seguir.
echo.
pause
