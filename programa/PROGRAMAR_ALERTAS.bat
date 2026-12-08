@echo off
chcp 65001 >nul
title VERBOSTROIKA - Alertas automaticas
cd /d "%~dp0"
set "PY=py -3"
where py >nul 2>&1 || set "PY=python"
echo.
echo   Esto crea una tarea de Windows que revisa cada 2 horas si el
echo   Kremlin publico discursos nuevos y te avisa en la pantalla.
echo   La tarea sigue funcionando aunque no tengas la app abierta.
echo.
echo   Para sacarla despues:  PROGRAMAR_ALERTAS.bat borrar
echo.
if /I "%~1"=="borrar" goto borrar

%PY% -m verbostroika programar-alertas --cada-horas 2
if errorlevel 1 goto fallo
echo.
echo   Listo. La tarea quedo creada y revisa cada 2 horas.
echo.
pause
exit /b 0

:borrar
%PY% -m verbostroika programar-alertas --borrar
if errorlevel 1 goto fallo
echo.
echo   Listo. La tarea quedo borrada.
echo.
pause
exit /b 0

:fallo
echo.
echo   ==================================================================
echo    NO SE PUDO. Arriba de este cartel esta el error exacto.
echo.
echo    Lo mas comun es que Windows pida permisos de administrador
echo    para crear tareas. Proba con clic derecho sobre este archivo
echo    y "Ejecutar como administrador".
echo   ==================================================================
echo.
pause
exit /b 1
