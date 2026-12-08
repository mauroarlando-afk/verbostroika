@echo off
chcp 65001 >nul
title Decirle a git quien sos
cd /d "%~dp0"
echo.
echo   ==================================================================
echo    Git necesita un nombre y un mail para poder guardar cambios.
echo    Sin eso se niega, y por eso la copia para el celular no se subia.
echo.
echo    Se hace UNA SOLA VEZ en esta computadora y sirve para todo.
echo    El mail no se verifica ni se manda a ningun lado: queda escrito
echo    en la configuracion de git de esta maquina y nada mas.
echo   ==================================================================
echo.
where git >nul 2>&1
if errorlevel 1 goto sin_git

echo   Lo que git tiene cargado ahora:
echo.
git config --global user.name
if errorlevel 1 echo       (no tiene nombre cargado)
git config --global user.email
if errorlevel 1 echo       (no tiene mail cargado)
echo.
echo   Escribi los tuyos. Si ya estan bien, cerra esta ventana.
echo.
set "NOMBRE="
set "MAIL="
set /p NOMBRE="  Tu nombre y apellido: "
set /p MAIL="  Tu mail: "
if not defined NOMBRE goto vacio
if not defined MAIL goto vacio

git config --global user.name "%NOMBRE%"
if errorlevel 1 goto fallo
git config --global user.email "%MAIL%"
if errorlevel 1 goto fallo

echo.
echo   Listo. Quedo cargado asi:
echo.
git config --global user.name
git config --global user.email
echo.
echo   Ahora si: doble clic en PUBLICAR_PARA_EL_CELULAR.bat
echo.
goto fin

:vacio
echo.
echo   Quedo algo en blanco, asi que no cambie nada. Volve a abrirlo.
goto fin

:sin_git
echo.
echo   No tenes git instalado. Bajalo de https://git-scm.com/download/win
echo   instalalo, y despues volve a abrir este archivo.
goto fin

:fallo
echo.
echo   Git rechazo el cambio. Arriba de este cartel esta el error exacto.

:fin
echo.
pause
