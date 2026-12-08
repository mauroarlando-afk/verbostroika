"""Pasada de reparacion sobre el archivo entero.

Junta las tres reparaciones:

  1. Vocativos ("Colleagues," -> "Colegas,") y signos de apertura.
  2. Oraciones que quedaron en ingles dentro de los parrafos.
  3. El campo `orador`, que nunca paso por el traductor.
  4. Los titulos a medio traducir, que se rehacen desde `titulo_en`.

Funciona sobre un diccionario de discursos, asi que sirve igual para la
base de datos de la computadora y para la copia publicada del celular.
"""

from __future__ import annotations

from . import reparacion as rep
from .cargos import traducir_cargo


# Palabras inglesas que aparecen en los titulos y que el motor dejo sin
# traducir. No son palabras de funcion ni de contenido general, asi que no
# estan en las listas de `reparacion`: van aca.
TITULO_EN = frozenset("""
replies reply remarks speech address answers questions interview
meeting meetings talks visit ceremony session sitting conference
forum summit congress exhibition opening closing anniversary
businessmen businessman entrepreneurs journalists media press
russian russia soviet state military army navy air space
week day year month holiday victory awards awarding
excerpts beginning concluding joint news statement greetings
congratulations message speeches chairmanship presidency
""".split())


# Nombres de los programas fijos del Kremlin. El traductor les desarma el
# orden ("Results of the Year with Vladimir Putin programme" quedaba como
# "los resultados del año con programa Vladímir Putin") porque son nombres
# propios con la palabra «programa» atras. Cuando el titulo en ingles es uno
# de estos, se usa la traduccion de aca y no se llama al traductor.
import re as _re

TITULOS_FIJOS: list[tuple[str, str]] = [
    (r"^Direct Line with Vladimir Putin$",
     "Línea Directa con Vladímir Putin"),
    (r"^Results of the Year with Vladimir Putin$",
     "Balance del Año con Vladímir Putin"),
    (r"^Vladimir Putin[’']s annual news conference$",
     "Conferencia de prensa anual de Vladímir Putin"),
    (r"^Answers to journalists[’'] questions following Direct Line$",
     "Respuestas a las preguntas de los periodistas después de Línea Directa"),
    (r"^Meeting on preparations for the Results of the Year "
     r"with Vladimir Putin programme$",
     "Reunión sobre los preparativos del programa "
     "«Balance del Año con Vladímir Putin»"),
    (r"^Meeting on preparations for the Direct Line with Vladimir Putin "
     r"programme$",
     "Reunión sobre los preparativos del programa "
     "«Línea Directa con Vladímir Putin»"),
]

_FIJOS = [(_re.compile(p, _re.IGNORECASE), v) for p, v in TITULOS_FIJOS]


def titulo_fijo(titulo_en: str) -> str | None:
    """Si el título en inglés es uno de los programas conocidos, devuelve su
    nombre en castellano. Si no, devuelve None.

    Los títulos de kremlin.ru traen espacios duros (los que no cortan
    renglón) en lugar de espacios normales, así que primero se normalizan:
    sin esto la tabla no reconocía ningún título.
    """
    t = (titulo_en or "").replace("\u00a0", " ").replace("\u2009", " ")
    t = _re.sub(r"\s+", " ", t).strip()
    for patron, valor in _FIJOS:
        if patron.match(t):
            return valor
    return None


def _ingles_en_titulo(titulo_es: str, titulo_en: str) -> bool:
    """Un titulo quedo a medio traducir si comparte con el ingles una palabra
    que no es palabra valida del castellano."""
    if not titulo_es or not titulo_en:
        return False
    en = {p.lower() for p in rep._PALABRA.findall(titulo_en)}
    for p in rep._PALABRA.findall(titulo_es):
        pl = p.lower()
        if len(pl) < 4 or pl not in en:
            continue
        # Para los titulos NO se usa la lista de contenido general: tiene
        # palabras que son validas en castellano ("industrial", "regional",
        # "federal") y marcaban como roto un titulo que estaba bien.
        if pl in rep.FUNCIONALES_EN or pl in TITULO_EN:
            return True
    return False


def reparar_discurso(d: dict, traducir) -> tuple[dict, dict]:
    """Repara un discurso. Devuelve (campos_a_guardar, cuenta).

    `campos_a_guardar` queda vacio si no hubo nada que cambiar.
    """
    cuenta = {"vocativos": 0, "oraciones": 0, "sin_arreglo": 0,
              "cargos": 0, "titulos": 0, "signos": 0}
    campos: dict = {}

    # --- titulo
    t_es, t_en = d.get("titulo_es") or "", d.get("titulo_en") or ""
    fijo = titulo_fijo(t_en)
    if fijo and fijo != t_es.strip():
        campos["titulo_es"] = fijo
        cuenta["titulos"] = 1
    elif _ingles_en_titulo(t_es, t_en):
        nuevo, como = rep.traducir_con_reintentos(t_en, traducir)
        nuevo = (nuevo or "").strip()
        # El control general de `traducir_con_reintentos` no alcanza para los
        # titulos: son de tres o cuatro palabras y el detector de ingles no
        # decide sobre textos tan cortos. Entonces "Russia-ASEAN Summit"
        # pasaba como "Rusia-ASEAN Summit", peor que el titulo que ya habia.
        # Aca se le aplica al resultado el mismo criterio que detecto el
        # problema: si todavia comparte una palabra inglesa con el original,
        # no sirve y se deja el titulo que estaba.
        if (como != "sin_arreglo" and nuevo and nuevo != t_es.strip()
                and not _ingles_en_titulo(nuevo, t_en)):
            campos["titulo_es"] = nuevo
            cuenta["titulos"] = 1

    # --- orador del discurso
    orador = (d.get("orador") or "").strip()
    if orador:
        nuevo, hubo = traducir_cargo(orador)
        if hubo:
            campos["orador"] = nuevo
            cuenta["cargos"] += 1

    # --- bloques
    bloques = d.get("bloques_es") or []
    if bloques:
        nuevos = []
        toco = False
        for b in bloques:
            b = dict(b)
            o = (b.get("orador") or "").strip()
            if o:
                n, hubo = traducir_cargo(o)
                if hubo:
                    b["orador"] = n
                    cuenta["cargos"] += 1
                    toco = True
            if b.get("clase") != "corte":
                antes = b.get("texto") or ""
                texto, det = rep.reparar_bloque(antes, traducir)
                texto = rep.abrir_signos(texto)
                if texto != antes:
                    b["texto"] = texto
                    toco = True
                    if texto.count("¿") + texto.count("¡") > antes.count("¿") + antes.count("¡"):
                        cuenta["signos"] += 1
                cuenta["vocativos"] += det.get("vocativos", 0)
                cuenta["oraciones"] += (det.get("directo", 0) + det.get("clausulas", 0)
                                        + det.get("cuna", 0))
                cuenta["sin_arreglo"] += det.get("sin_arreglo", 0)
            nuevos.append(b)
        if toco:
            campos["bloques_es"] = nuevos

    return campos, cuenta


def sumar(total: dict, parcial: dict) -> None:
    for k, v in parcial.items():
        total[k] = total.get(k, 0) + v


# Clave de la tabla `ingesta` donde se anota hasta donde se llego, para poder
# cortar la pasada y seguirla despues sin empezar de cero.
MARCA = "reparacion_ingles_hasta"


def reparar_base(bd, traducir, avisar=None, probar: bool = False,
                 limite: int | None = None, desde_cero: bool = False) -> dict:
    """Repara todos los discursos de la base.

    Va de id mas chico a mas grande y anota el ultimo id hecho, asi se puede
    cortar con Ctrl+C y seguir mas tarde desde donde quedo.
    """
    ultimo = 0 if (probar or desde_cero) else int(bd.marca(MARCA) or 0)
    filas = bd.con.execute(
        "SELECT id FROM discursos WHERE id>? ORDER BY id", (ultimo,)
    ).fetchall()
    ids = [f["id"] for f in filas]
    if limite:
        # En la prueba se miran los ULTIMOS, no los primeros: los discursos
        # viejos ya estan arreglados, asi que probar sobre ellos no muestra
        # nada. Lo que llego hace poco es lo que puede tener ingles.
        ids = ids[-limite:] if probar else ids[:limite]

    total: dict = {}
    cambiados = 0
    muestra: list[dict] = []
    for n, id_ in enumerate(ids, 1):
        d = bd.uno(id_)
        if not d:
            continue
        campos, cuenta = reparar_discurso(d, traducir)
        sumar(total, cuenta)
        if campos:
            cambiados += 1
            if len(muestra) < 12:
                if "titulo_es" in campos:
                    muestra.append({"id": id_, "que": "título",
                                    "antes": d.get("titulo_es") or "",
                                    "despues": campos["titulo_es"]})
                elif "orador" in campos:
                    muestra.append({"id": id_, "que": "orador",
                                    "antes": d.get("orador") or "",
                                    "despues": campos["orador"]})
            if not probar:
                bd.actualizar(id_, **campos)
        # La marca se anota cada 25 discursos y no en cada uno: cada
        # anotacion graba en disco, y 9.000 grabaciones de mas hacen que la
        # pasada tarde el doble. Si se corta, se repiten 25 como maximo.
        if not probar and (n % 25 == 0 or n == len(ids)):
            bd.marca(MARCA, id_)
        if avisar and n % 5 == 0:
            avisar("reparacion", {"hechos": n, "de": len(ids),
                                  "cambiados": cambiados})
    if not probar:
        bd.anotar("reparacion", f"{cambiados} discursos arreglados de {len(ids)}")
    total["cambiados"] = cambiados
    total["mirados"] = len(ids)
    total["muestra"] = muestra
    return total
