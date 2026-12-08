@echo off
chcp 65001 >nul
title VERBOSTROIKA - Traductor sin internet
cd /d "%~dp0"
set "PY=py -3"
where py >nul 2>&1 || set "PY=python"
echo.
echo   Esto instala Argos Translate: traduce ingles a espanol en tu
echo   propia computadora, sin limite, sin costo y sin mandar el texto
echo   a ningun servicio. Ocupa alrededor de 2 GB y tarda un rato.
echo.
echo   Necesita internet, una sola vez, mientras instala.
echo.
echo   Es opcional: si usas DeepL, no hace falta.
echo.
pause

echo.
echo   [1 de 4] Poniendo al dia el instalador de paquetes...
%PY% -m pip install --upgrade pip
echo.
echo   [2 de 4] Bajando el traductor...
%PY% -m pip install argostranslate
if errorlevel 1 goto fallo_pip

echo.
echo   [3 de 4] Bajando el diccionario ingles-espanol...
%PY% -c "from argostranslate import package; package.update_package_index(); p=[x for x in package.get_available_packages() if x.from_code=='en' and x.to_code=='es'][0]; package.install_from_path(p.download()); print('   Diccionario instalado.')"
if errorlevel 1 goto fallo_paquete

echo.
echo   [4 de 4] Probando que traduzca de verdad...
%PY% -c "import argostranslate.translate as t; r=t.translate('The meeting was held in Moscow.','en','es'); print('   Prueba: ' + r); raise SystemExit(0 if r.strip() else 1)"
if errorlevel 1 goto fallo_prueba

%PY% -m verbostroika configurar --motor argos
if errorlevel 1 goto fallo_config

echo.
echo   ==================================================================
echo    LISTO Y PROBADO.
echo.
echo    Arriba esta la frase de prueba traducida de verdad por el
echo    traductor que acaba de quedar instalado.
echo.
echo    Ahora abri TRADUCIR_DE_NOCHE.bat para traducir el archivo.
echo   ==================================================================
echo.
pause
exit /b 0

:fallo_pip
echo.
echo   ==================================================================
echo    NO SE PUDO INSTALAR EL TRADUCTOR.
echo.
echo    Arriba de este cartel esta el error exacto. Casi siempre es
echo    falta de internet. Fijate la conexion y volve a probar.
echo   ==================================================================
echo.
pause
exit /b 1

:fallo_paquete
echo.
echo   ==================================================================
echo    EL TRADUCTOR SE INSTALO, PERO NO EL DICCIONARIO.
echo.
echo    Arriba esta el error exacto. Sin el diccionario ingles-espanol
echo    no puede traducir nada. Volve a ejecutar este archivo: no
echo    rehace lo que ya bajo.
echo   ==================================================================
echo.
pause
exit /b 1

:fallo_prueba
echo.
echo   ==================================================================
echo    SE INSTALO TODO PERO LA PRUEBA FALLO.
echo.
echo    Esto no es normal. Copiame la pantalla entera y lo reviso.
echo    NO quedo configurado como traductor, asi que el programa no
echo    va a intentar usarlo.
echo   ==================================================================
echo.
pause
exit /b 1

:fallo_config
echo.
echo   ==================================================================
echo    EL TRADUCTOR ANDA, PERO NO QUEDO ELEGIDO EN EL PROGRAMA.
echo.
echo    Lo podes elegir a mano con esta linea, desde esta carpeta:
echo       %PY% -m verbostroika configurar --motor argos
echo   ==================================================================
echo.
pause
exit /b 1
