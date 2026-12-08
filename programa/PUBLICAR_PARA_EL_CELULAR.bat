@echo off
chcp 65001 >nul
title VERBOSTROIKA - Publicar para el celular
cd /d "%~dp0"
set "PY=py -3"
where py >nul 2>&1 || set "PY=python"
set "REPO=verbostroika"
set "USUARIO=mauroarlando-afk"

echo.
echo   Esto arma la copia para el celular y la publica en GitHub Pages,
echo   que da una direccion con candado (https). Sin eso, Android no deja
echo   instalar la app en el telefono.
echo.
echo   Repositorio:  %USUARIO%/%REPO%
echo   Direccion:    https://%USUARIO%.github.io/%REPO%/
echo.
echo   Ojo: el repositorio queda PUBLICO. El Kremlin autoriza republicar
echo   sus materiales citando la fuente, y la app la cita en cada discurso
echo   y en cada PDF. Si preferis que no sea publico, cerra esta ventana.
echo.
pause

where git >nul 2>&1
if errorlevel 1 goto sin_git
goto con_git

:sin_git
echo.
echo   No tenes git instalado. Bajalo de https://git-scm.com/download/win
echo   y volve a ejecutar este archivo.
goto fin

:con_git

echo.
echo [1/3] Preparando la carpeta del sitio...
if not exist "%~dp0sitio\.git" goto clonar
rem Que la carpeta tenga .git no alcanza: puede ser un repositorio hecho
rem con git init, sin la historia de GitHub. Si subiera desde ahi, GitHub
rem rechaza el envio. Se comprueba que conozca la rama main de origin.
git -C "%~dp0sitio" rev-parse --verify --quiet refs/remotes/origin/main >nul 2>&1
if not errorlevel 1 goto ya_hay_repo
echo       La carpeta sitio tiene un repositorio que no es el de GitHub.
echo       La vuelvo a bajar, asi no se pisa lo que ya esta publicado.
goto clonar

:clonar
echo       Bajando el repositorio de GitHub. La primera vez tarda unos
echo       minutos: son 145 MB.
if exist "%~dp0sitio" rmdir /s /q "%~dp0sitio"
git clone https://github.com/%USUARIO%/%REPO%.git "%~dp0sitio"
if errorlevel 1 goto arrancar_de_cero
goto ya_hay_repo

:arrancar_de_cero
echo.
echo       No pude bajar el repositorio. Arranco uno nuevo: si el
echo       repositorio ya existia en GitHub, cerra esta ventana y avisame,
echo       porque asi se pisaria lo que hay publicado.
echo.
pause
if not exist "%~dp0sitio" mkdir "%~dp0sitio"
cd /d "%~dp0sitio"
git init -b main
git remote add origin https://github.com/%USUARIO%/%REPO%.git
cd /d "%~dp0"

:ya_hay_repo

echo.
echo [2/3] Armando la copia...
%PY% -m verbostroika publicar --destino "%~dp0sitio"
if errorlevel 1 goto error
cd /d "%~dp0sitio"
git add -A
rem El error de git commit se guarda en un archivo y se mira, en vez de
rem mandarlo a la basura: antes, cuando el commit fallaba de verdad, esto
rem decia "no habia cambios para guardar" y el envio no se hacia nunca.
set "SALIDAGIT=%TEMP%\verbostroika_git.txt"
git commit -m "Archivo de discursos actualizado" > "%SALIDAGIT%" 2>&1
if not errorlevel 1 goto hubo_commit
findstr /C:"nothing to commit" "%SALIDAGIT%" >nul && goto sin_cambios
findstr /C:"nothing added to commit" "%SALIDAGIT%" >nul && goto sin_cambios
findstr /C:"Please tell me who you are" "%SALIDAGIT%" >nul && goto sin_identidad
findstr /C:"unable to auto-detect email" "%SALIDAGIT%" >nul && goto sin_identidad
goto commit_fallo

:sin_cambios
echo       (no habia cambios nuevos para guardar)
goto sigue_subida

:hubo_commit
echo       Cambios guardados.

:sigue_subida

echo.
echo [3/3] Subiendo a GitHub...
where gh >nul 2>&1
if not errorlevel 1 (
  gh repo view %USUARIO%/%REPO% >nul 2>&1
  if errorlevel 1 (
    echo       El repositorio no existe todavia. Lo creo.
    gh repo create %USUARIO%/%REPO% --public --source=. --remote=origin
  )
)
rem Ahora hay dos que publican: esta computadora y la tarea automatica de
rem GitHub. Si la tarea publico algo despues de la ultima vez que corriste
rem esto, GitHub rechaza el envio. Asi que primero se traen esos cambios y
rem los tuyos se ponen arriba.
echo       Trayendo lo que haya publicado la tarea automatica...
git pull --rebase --autostash origin main
if errorlevel 1 goto choque
git push -u origin main
if errorlevel 1 goto no_subio
goto subio

:choque
echo.
echo   No pude juntar lo tuyo con lo que publico la tarea automatica.
echo   No se subio nada y no se perdio nada. Avisame y lo resuelvo.
echo.
pause
exit /b 1

:no_subio
echo.
echo   No se pudo subir. Suele ser por una de estas dos cosas:
echo     - El repositorio %USUARIO%/%REPO% no existe. Crealo en
echo       https://github.com/new  -- publico, sin README.
echo     - Git no tiene tu usuario cargado: corre  git config --global user.name
echo       y  git config --global user.email, y despues  gh auth login
goto fin

:subio

echo.
echo   Listo. Ahora, una sola vez:
echo     1. Entra a https://github.com/%USUARIO%/%REPO%/settings/pages
echo     2. En "Source" elegi "Deploy from a branch".
echo     3. Rama: main. Carpeta: / (root). Guardar.
echo     4. Espera un minuto y abri desde el celular:
echo        https://%USUARIO%.github.io/%REPO%/
echo     5. En el navegador del celular: menu, "Agregar a la pantalla de inicio".
echo.
goto fin

:sin_identidad
echo.
echo   ==================================================================
echo    GIT NO SABE QUIEN SOS, y por eso no pudo guardar los cambios.
echo    Se arregla una sola vez. Copia estas dos lineas en esta misma
echo    ventana, cambiando el nombre y el mail por los tuyos:
echo.
echo      git config --global user.name "Mauro Arlando"
echo      git config --global user.email "tu@mail.com"
echo.
echo    Despues volve a ejecutar este archivo.
echo   ==================================================================
goto fin

:commit_fallo
echo.
echo   ==================================================================
echo    NO SE PUDO GUARDAR LOS CAMBIOS. El error exacto de git es este:
echo.
type "%SALIDAGIT%"
echo   ==================================================================
goto fin

:error
echo.
echo   Fallo al armar la copia. Proba DIAGNOSTICO.bat
:fin
echo.
pause
