@echo off
chcp 65001 >nul
title VERBOSTROIKA - Traduciendo el archivo
cd /d "%~dp0"
set "PY=py -3"
where py >nul 2>&1 || set "PY=python"
echo.
echo   Esto traduce el DISCURSO COMPLETO de cada uno, del mas nuevo al mas
echo   viejo, con el traductor sin internet Argos.
echo.
echo   Son entre 20 y 30 horas para los 9.106, segun la maquina. El
echo   programa te dice cuantas le faltan mientras trabaja. Se puede
echo   hacer de a tandas: cada discurso se guarda apenas termina.
echo.
echo   Mientras esto corra, Windows NO se va a suspender. La pantalla si
echo   se puede apagar sola, y podes bloquear la sesion con Windows+L: la
echo   maquina sigue trabajando igual. Cuando termina, Windows vuelve solo
echo   a como estaba.
echo.
echo   Se puede cortar cuando quieras con Ctrl+C, y tambien aguanta un
echo   corte de luz: no se pierde nada y la proxima vez sigue desde donde
echo   iba.
echo.
echo   Los discursos que entren de ahora en adelante NO pasan por aca: van
echo   por DeepL, que traduce mejor, apenas aparecen.
echo.

set "HORAS=%~1"
if not "%HORAS%"=="" goto arrancar

echo   ------------------------------------------------------------------
echo.
echo   Cuantas horas lo dejo trabajando?
echo.
echo     - Apreta ENTER para dejarlo SIN LIMITE: corta solo cuando
echo       termina el archivo entero, o cuando vos lo cortes.
echo     - O escribi un numero de horas, por ejemplo  9  para una noche,
echo       y apreta ENTER.
echo.
set /p "HORAS=   Horas, ENTER = sin limite: "

:arrancar
echo.
if "%HORAS%"=="" goto sinlimite
echo   Va a cortar solo cuando pasen %HORAS% horas.
echo.
pause
%PY% -m verbostroika traducir --todo --horas %HORAS%
goto final

:sinlimite
echo   Sin limite de tiempo. Corta cuando termine el archivo.
echo.
pause
%PY% -m verbostroika traducir --todo

:final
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
echo    que esta en esta misma carpeta. Tarda unos minutos y pide
echo    internet una sola vez. Despues volve a abrir este archivo.
echo   ==================================================================
echo.
echo   Arriba de este cartel esta el mensaje exacto del programa.
echo.
pause
exit /b 2

:fin_ok
echo   El programa termino con el codigo %SALIO%.
echo.
echo   Si quedaron discursos sin traducir, volve a ejecutar este archivo
echo   para seguir desde donde iba.
echo.
echo   Esta ventana NO se cierra sola. Cerrala vos cuando hayas leido.
echo.
pause
