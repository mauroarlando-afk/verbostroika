@echo off
chcp 65001 >nul
title VERBOSTROIKA - Traduciendo sin limite
cd /d "%~dp0"
set "PY=py -3"
where py >nul 2>&1 || set "PY=python"
echo.
echo ==============================================================
echo   SEGUIR TRADUCIENDO, SIN LIMITE DE HORAS
echo ==============================================================
echo.
echo   Esto es igual que TRADUCIR_DE_NOCHE.bat pero sin corte: no
echo   para a las 9 horas, sigue hasta terminar el archivo entero.
echo.
echo   Sigue desde donde haya quedado. Lo ya traducido no se rehace.
echo.
echo   Mientras corra, Windows NO se va a suspender. La pantalla si
echo   se puede apagar, y podes bloquear con Windows+L: la maquina
echo   sigue trabajando igual.
echo.
echo   Para cortarlo: Ctrl+C, o cerrar esta ventana. No se pierde
echo   nada: cada discurso se guarda apenas termina.
echo.
echo   OJO: la linea de abajo se escribe siempre encima de si misma
echo   y avanza unos 4 discursos por minuto. Que parezca quieta es
echo   normal: mira el numero de la izquierda, no la forma.
echo.
pause
%PY% -m verbostroika traducir --todo
set "SALIO=%errorlevel%"
echo.
if not "%SALIO%"=="2" goto fin_ok

echo   ==================================================================
echo    NO SE TRADUJO NADA.
echo.
echo    El traductor sin internet, que se llama Argos, no esta instalado
echo    en esta computadora, o le falta el paquete de ingles a espanol.
echo.
echo    Que hacer: cerra esta ventana y hace doble clic en
echo      INSTALAR_TRADUCTOR_SIN_INTERNET.bat
echo    que esta en esta misma carpeta.
echo   ==================================================================
echo.
pause
exit /b 2

:fin_ok
echo   El programa termino con el codigo %SALIO%.
echo.
echo   Si quedaron discursos sin traducir, volve a ejecutar este
echo   archivo para seguir.
echo.
echo   Esta ventana NO se cierra sola. Cerrala vos cuando hayas leido.
echo.
pause
