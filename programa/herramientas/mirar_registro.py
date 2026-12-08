"""Mira el registro interno del programa y qué quedó sin traducir.

No cambia nada: solo lee, y abre la base en modo de solo lectura para que
no haya forma de tocarla por accidente. Sirve para entender por qué un
discurso entró al archivo sin traducción, que es algo que el diagnóstico no
muestra: el diagnóstico dice si el traductor está listo, no qué pasó con
cada discurso.

Las claves de los traductores NO se imprimen: solo si están puestas o no.
"""
import json
import sqlite3
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
base = RAIZ / "datos" / "verbostroika.db"
con = sqlite3.connect(f"file:{base}?mode=ro", uri=True)
con.row_factory = sqlite3.Row

print("Base:", base)

# --- los ajustes que deciden si un discurso nuevo se traduce o no
print()
print("--- ajustes de traduccion ---")
cfg_archivo = RAIZ / "datos" / "configuracion.json"
if not cfg_archivo.exists():
    print(f"  no existe {cfg_archivo.name}: el programa usa los valores de fabrica")
else:
    try:
        cfg = json.loads(cfg_archivo.read_text(encoding="utf-8"))
    except Exception as e:
        cfg = {}
        print(f"  no se pudo leer config.json: {e}")
    for clave in ("traducir_nuevos_automaticamente", "motor_nuevos",
                  "motor_traduccion", "maximo_palabras_traduccion_automatica"):
        if clave in cfg:
            print(f"  {clave} = {cfg[clave]!r}")
        else:
            print(f"  {clave} = (no esta en el archivo: usa el valor de fabrica)")
    for clave in ("clave_deepl", "clave_anthropic"):
        print(f"  {clave}: {'puesta' if cfg.get(clave) else 'vacia'}")

print()
print("--- ultimas 40 anotaciones del registro ---")
for f in con.execute(
        "SELECT cuando, clase, detalle FROM registro ORDER BY id DESC LIMIT 40"):
    print(f"  [{f['cuando']}] {f['clase']}: {f['detalle']}")

print()
print("--- discursos sin traducir ---")
print("  (es_putin=0 significa que Putin no habla: esos no se traducen a proposito)")
filas = con.execute(
    "SELECT id, fecha, palabras, es_putin, lugar, "
    "       substr(titulo_en,1,62) t FROM discursos "
    "WHERE COALESCE(bloques_es,'')='' OR bloques_es='[]' "
    "ORDER BY fecha DESC").fetchall()
print(f"  son {len(filas)} en total")
de_putin = [f for f in filas if f["es_putin"]]
print(f"  de los cuales {len(de_putin)} son de Putin (esos SI deberian estar traducidos)")
for f in filas[:30]:
    marca = "" if f["es_putin"] else "   [no es de Putin]"
    sin_lugar = "   [sin lugar]" if not f["lugar"] else ""
    print(f"  id {f['id']} [{f['fecha']}] {f['palabras']} palabras"
          f" - {f['t']}{marca}{sin_lugar}")

print()
print("--- titulos sin traducir ---")
n = con.execute("SELECT COUNT(*) FROM discursos "
                "WHERE COALESCE(titulo_es,'')=''").fetchone()[0]
print(f"  son {n}")

print()
print("--- recientes a los que les falta el lugar y el tipo ---")
print("  (eso pasa cuando la actualizacion se corto antes de leer su pagina)")
for f in con.execute(
        "SELECT id, fecha, substr(titulo_en,1,62) t FROM discursos"
        " WHERE lugar IS NULL AND (tipo IS NULL OR tipo='')"
        " ORDER BY fecha DESC LIMIT 15"):
    print(f"  id {f['id']} [{f['fecha']}] - {f['t']}")

con.close()
