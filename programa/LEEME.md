# VERBOSTROIKA

Archivo de los discursos, entrevistas, conferencias de prensa y artículos de
Vladímir Putin, bajados del sitio oficial del Kremlin, clasificados por
temática y listos para leer, buscar, convertir en PDF y compartir.

El archivo es de lo que dijo Putin **como presidente**: 9.106 transcripciones
entre el 31 de diciembre de 1999 y hoy. Entre mayo de 2008 y mayo de 2012 el
presidente fue Dmitri Medvédev; ese período no entra, y los discursos de
Medvédev tampoco.

## Para arrancar

1. Doble clic en **INSTALAR.bat**. Revisa que tengas Python, lo instala si
   falta, y abre la aplicación en el navegador.
2. En la app, tocar **Bajar el archivo**. Son 9.106 transcripciones. Se puede
   cortar y seguir después.
3. Elegir los traductores. Los 9.106 títulos ya están en español, pero el
   cuerpo de cada discurso viene en inglés. Van dos motores, uno por trabajo:
   - **El fondo de archivo** lo hace Argos, que traduce en tu propia
     computadora, sin límite y sin costo. Se instala con
     **INSTALAR_TRADUCTOR_SIN_INTERNET.bat** y después se deja corriendo con
     **TRADUCIR_DE_NOCHE.bat**: traduce el discurso completo, del más nuevo al
     más viejo. Son unas 52 horas, o sea unas seis noches. Se corta con Ctrl+C
     sin perder nada y la próxima vez sigue donde iba.
   - **Los discursos nuevos** van por DeepL, que traduce mejor. Son pocos por
     día: entran holgados en los 500.000 caracteres gratis por mes. La clave se
     saca en deepl.com/pro-api y se carga en Ajustes.
   - Cualquier discurso que abras y todavía no esté traducido, se traduce en el
     momento. Y si querés uno mejor, el botón **Rehacer mejor** lo rehace con
     DeepL.

El manual completo, con el paso a paso y los gráficos, está en
`documentacion/VERBOSTROIKA - Manual de uso.pdf`.

## Los archivos para hacer doble clic

| Archivo | Para qué |
|---|---|
| `INSTALAR.bat` | La primera vez: instala lo que falte y abre la app |
| `VERBOSTROIKA.bat` | Abrir la app todos los días |
| `ACTUALIZAR_AHORA.bat` | Buscar discursos nuevos en este momento |
| `PROGRAMAR_ALERTAS.bat` | Que Windows revise solo cada 2 horas y te avise |
| `TRADUCIR_DE_NOCHE.bat` | Traducir el archivo entero, discurso completo |
| `PUBLICAR_PARA_EL_CELULAR.bat` | Publicarlo en GitHub Pages e instalarlo en el teléfono |
| `DIAGNOSTICO.bat` | Revisar que todo funcione, si algo falla |
| `INSTALAR_TRADUCTOR_SIN_INTERNET.bat` | Opcional: traducir sin internet ni costo |

## La línea de comandos

```
VERBOSTROIKA estado                     qué hay en el archivo
VERBOSTROIKA bajar --tipos              bajar todo el archivo
VERBOSTROIKA actualizar --avisar        buscar discursos nuevos y avisar
VERBOSTROIKA servir                     abrir la app
VERBOSTROIKA traducir 81305             traducir un discurso
VERBOSTROIKA traducir --lote 20         traducir los 20 más recientes
VERBOSTROIKA traducir --todo --horas 9  traducir todo el archivo, de a tandas
VERBOSTROIKA copetes                    traducir solo los resúmenes (atajo opcional)
VERBOSTROIKA titulos --todos            traducir todos los títulos que falten
VERBOSTROIKA publicar                   armar la copia para el celular
VERBOSTROIKA clasificar --todo          rehacer la clasificación temática
VERBOSTROIKA configurar --motor argos
VERBOSTROIKA configurar --motor-nuevos deepl --clave TU_CLAVE
VERBOSTROIKA exportar 81305             guardar un discurso como texto
VERBOSTROIKA pedido 81305               armar un pedido de traducción
VERBOSTROIKA importar traduccion.json   cargar una traducción hecha afuera
VERBOSTROIKA diagnostico                revisar que todo funcione
```

En Windows se escribe `py -3 -m verbostroika <comando>` desde esta carpeta.

## Qué hay en cada carpeta

| Carpeta | Qué guarda |
|---|---|
| `verbostroika/` | El programa |
| `web/` | La aplicación que se ve en el navegador |
| `datos/` | La base de datos, la configuración y el registro |
| `salida/` | Lo que exportás desde la línea de comandos |
| `pruebas/` | Las pruebas automáticas |
| `documentacion/` | El manual, lo que falta y lo que tiene |
| `herramientas/` | Guiones auxiliares |
| `sitio/` | La copia para el celular, cuando la armás |

## La fuente y la licencia

Los textos son del sitio oficial del Presidente de Rusia (kremlin.ru), que
autoriza reproducirlos sin límite de cantidad ni de plazo con la única
condición de citar la fuente. Por eso cada PDF, cada pantalla y cada texto
copiado lleva la fuente y el enlace al original.

El código es tuyo, con licencia MIT (`LICENCIA.txt`). Los detalles de
licencias, datos personales y seguridad están en `AVISOS_DE_TERCEROS.txt`.

## Las pruebas

```
py -3 -I pruebas/prueba_taxonomia.py
py -3 -I pruebas/prueba_kremlin.py
py -3 -I pruebas/prueba_clasificador.py
py -3 -I pruebas/prueba_servidor.py
py -3 -I pruebas/prueba_titulos.py
```

No necesitan internet: trabajan sobre muestras reales guardadas en
`pruebas/muestras/`.
