@echo off
chcp 65001 >nul
setlocal
title VERBOSTROIKA - que la pantalla se apague sola

echo.
echo ==============================================================
echo   QUE LA PANTALLA SE APAGUE SOLA
echo ==============================================================
echo.
echo   Esto hace que, estando ENCHUFADA a la corriente:
echo.
echo     - La pantalla se apague sola a los 5 minutos.
echo     - La maquina NO se suspenda ni hiberne nunca.
echo.
echo   La traduccion sigue trabajando con la pantalla apagada: lo
echo   unico que se apaga es el monitor.
echo.
echo   Con bateria no cambia nada: esto es solo para cuando esta
echo   enchufada.
echo.
echo   PARA DEJAR TODO COMO ESTABA, ejecuta este mismo archivo con
echo   la palabra deshacer:
echo      APAGAR_LA_PANTALLA.bat deshacer
echo.
echo ==============================================================
echo.

if /i "%~1"=="deshacer" goto deshacer

echo   Apreta una tecla para aplicarlo, o cerra esta ventana para
echo   salir sin cambiar nada.
echo.
pause

powercfg /change monitor-timeout-ac 5
if errorlevel 1 goto sinpermiso
powercfg /change standby-timeout-ac 0
powercfg /change hibernate-timeout-ac 0
echo.
echo   Listo. La pantalla se apaga a los 5 minutos y la maquina no
echo   se suspende.
echo.
echo   Si es notebook, revisa aparte que al cerrar la tapa no se
echo   suspenda: Configuracion, Sistema, Inicio/apagado, "Al cerrar
echo   la tapa" en "No hacer nada".
echo.
pause
exit /b 0

:sinpermiso
echo.
echo   Windows no me dejo cambiar la energia, asi que NO se cambio
echo   nada. Proba de nuevo con clic derecho sobre este archivo y
echo   "Ejecutar como administrador".
echo.
pause
exit /b 1

:deshacer
echo   Apreta una tecla para volver a los valores de Windows por
echo   omision, o cerra esta ventana para no tocar nada.
echo.
pause
powercfg /change monitor-timeout-ac 10
if errorlevel 1 goto sinpermiso
powercfg /change standby-timeout-ac 30
powercfg /change hibernate-timeout-ac 180
echo.
echo   Listo. Pantalla a los 10 minutos, suspension a los 30.
echo.
pause
exit /b 0
