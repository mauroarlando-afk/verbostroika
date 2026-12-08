"""Pruebas del arreglo de lo que quedo en ingles.

Lo que se controla:
  - los vocativos se traducen y con la mayuscula que corresponde;
  - el detector de ingles no marca castellano por error;
  - la escalera de reintentos rodea la falla del motor;
  - un arreglo a medias se rechaza (es peor que no tocar nada);
  - los cargos se traducen con el genero correcto y el nombre intacto;
  - un cargo que queda a medio traducir no se escribe.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from verbostroika import cargos, reparacion  # noqa: E402
from verbostroika.reparar_todo import _ingles_en_titulo, reparar_discurso  # noqa: E402


# --------------------------------------------------------------- vocativos
def prueba_vocativos_sueltos():
    casos = {
        "Colleagues,": "Colegas,",
        "Mr President,": "Señor Presidente,",
        "Comrade officers,": "Camaradas oficiales,",
        "Dear colleagues,": "Estimados colegas,",
        "Ladies and gentlemen,": "Señoras y señores,",
        "Colleagues!": "¡Colegas!",
    }
    for entra, sale in casos.items():
        assert reparacion.traducir_vocativos(entra)[0] == sale, entra


def prueba_vocativo_con_saludo():
    assert reparacion.traducir_vocativos("Colleagues, good afternoon.")[0] == \
        "Colegas, buenas tardes."
    assert reparacion.traducir_vocativos("Good afternoon, colleagues.")[0] == \
        "Buenas tardes, colegas."


def prueba_vocativo_despues_de_dos_puntos_va_en_mayuscula():
    # Despues de dos puntos empieza oracion nueva.
    assert reparacion.traducir_vocativos("Vladimir Putin: Colleagues,")[0] == \
        "Vladimir Putin: Colegas,"


def prueba_no_toca_lo_que_no_es_vocativo():
    for t in ["Buenas tardes a todos.", "El Presidente habló del gas.",
              "Colleagues of the Ministry attended the meeting yesterday."]:
        assert reparacion.traducir_vocativos(t)[1] == 0, t


# ----------------------------------------------------------------- signos
def prueba_signos_de_apertura():
    assert reparacion.abrir_signos("Gracias!") == "¡Gracias!"
    assert reparacion.abrir_signos("Colegas, qué hacemos?") == "Colegas, ¿qué hacemos?"
    # Si el arranque no es un vocativo, el signo va al principio.
    assert reparacion.abrir_signos("Adiós, Anatoly Alexandrovich!") == \
        "¡Adiós, Anatoly Alexandrovich!"
    # Lo que ya tiene signo no se toca.
    assert reparacion.abrir_signos("¿Qué pasó?") == "¿Qué pasó?"


# --------------------------------------------------------------- detector
def prueba_detecta_ingles():
    assert reparacion.esta_en_ingles(
        "The Supreme Court initiated and adopted laws on military tribunals.")
    assert reparacion.esta_en_ingles(
        "Mr Kuvshinnikov told the President about his decision to run for governor.")


def prueba_no_marca_castellano():
    for t in [
        "El Tribunal Supremo aprobó leyes sobre los tribunales militares.",
        "En diciembre se firmó un Acuerdo General entre los sindicatos.",
        "Rusia produce 600 mil millones de metros cúbicos de gas por año.",
        "Participaron el Ministro de Defensa y el Primer ministro.",
    ]:
        assert not reparacion.esta_en_ingles(t), t


def prueba_no_decide_sobre_textos_muy_cortos():
    # Eso lo resuelve el diccionario de vocativos, no el detector.
    assert not reparacion.esta_en_ingles("Colleagues,")
    assert not reparacion.esta_en_ingles("Thank you.")


def prueba_parte_en_oraciones_sin_cortar_en_mr():
    o = reparacion.partir_en_oraciones("Mr Putin habló. Después se fue.")
    assert len(o) == 2, o


# --------------------------------------------------------------- escalera
def prueba_escalera_usa_la_cuna_cuando_el_directo_falla():
    original = "Mr Ivanov told the President about the plan for next year."

    def motor(texto):
        # Imita a Argos: devuelve el ingles tal cual salvo que haya cuna.
        if texto.startswith("In addition, "):
            return "Además, el Sr. Ivanov le contó al Presidente el plan del año que viene."
        return texto

    salida, como = reparacion.traducir_con_reintentos(original, motor)
    assert como == "cuna", como
    assert salida.startswith("El Sr. Ivanov"), salida
    assert "Además" not in salida


def prueba_escalera_rechaza_el_arreglo_a_medias():
    original = "The Government then prepared a draft bill on the new taxes."

    def motor(texto):
        # Traduce la mitad y deja la otra mitad en ingles.
        return "El Gobierno then prepared a draft bill on the new taxes."

    salida, como = reparacion.traducir_con_reintentos(original, motor)
    assert como == "sin_arreglo", como
    assert salida == original


def prueba_escalera_deja_el_ingles_si_no_puede():
    original = "The Defence Ministry must provide all possible assistance here."
    salida, como = reparacion.traducir_con_reintentos(original, lambda t: t)
    assert como == "sin_arreglo"
    assert salida == original


# ----------------------------------------------------------------- cargos
def prueba_cargos_con_genero():
    assert cargos.traducir_cargo("Defence Minister Sergei Shoigu")[0] == \
        "Ministro de Defensa Sergei Shoigu"
    assert cargos.traducir_cargo("Healthcare Minister Veronika Skvortsova")[0] == \
        "Ministra de Salud Veronika Skvortsova"
    assert cargos.traducir_cargo("Deputy Prime Minister Tatyana Golikova")[0] == \
        "Viceprimera ministra Tatyana Golikova"
    assert cargos.traducir_cargo("Deputy Prime Minister Marat Khusnullin")[0] == \
        "Viceprimer ministro Marat Khusnullin"


def prueba_cargos_que_se_escriben_igual_en_los_dos_idiomas():
    # "Director", "General", "Federal", "Rector" y "Mayor" existen igual en
    # castellano: el control no puede rechazarlas.
    assert cargos.traducir_cargo("Gazprom CEO Alexei Miller")[0] == \
        "Director Ejecutivo de Gazprom Alexei Miller"
    assert cargos.traducir_cargo("Chief of the General Staff Valery Gerasimov")[0] == \
        "Jefe del Estado Mayor Valery Gerasimov"
    assert cargos.traducir_cargo(
        "Rector of Moscow State University Viktor Sadovnichy")[0].startswith(
        "Rector de la Universidad Estatal de Moscú")


def prueba_cargos_con_lugar():
    assert cargos.traducir_cargo("President of Kazakhstan Kassym-Jomart Tokayev")[0] == \
        "Presidente de Kazajistán Kassym-Jomart Tokayev"
    assert cargos.traducir_cargo("State Duma Speaker Vyacheslav Volodin")[0] == \
        "Presidente de la Duma Estatal Vyacheslav Volodin"


def prueba_nombres_sin_cargo_no_se_tocan():
    for n in ["Vladímir Putin", "Fyodor Lukyanov", "Dmitry Peskov", "Pregunta"]:
        assert cargos.traducir_cargo(n) == (n, False), n


def prueba_cargo_a_medias_no_se_escribe():
    # Si queda una palabra inglesa adentro, se deja el original entero.
    entra = "Chief Information Officer at Interrao Ues Dmitry Altukhov"
    assert cargos.traducir_cargo(entra) == (entra, False)
    entra2 = "Chairman of the Board of the Interregional Distribution Grid Company Pavel Livinsky"
    assert cargos.traducir_cargo(entra2)[1] is False


def prueba_genero_del_nombre():
    assert cargos.genero_del_nombre("Tatyana Golikova") == "f"
    assert cargos.genero_del_nombre("Veronika Skvortsova") == "f"
    assert cargos.genero_del_nombre("Sergei Shoigu") == "m"
    # Nombres de varon que terminan en -a.
    assert cargos.genero_del_nombre("Ilya Ivanov") == "m"
    assert cargos.genero_del_nombre("Nikita Petrov") == "m"


# ---------------------------------------------------------------- titulos
def prueba_detecta_titulo_a_medio_traducir():
    assert _ingles_en_titulo("Replies a las preguntas de los periodistas",
                             "Replies to Journalists' Questions")
    assert not _ingles_en_titulo("Respuestas a las preguntas de los periodistas",
                                 "Replies to Journalists' Questions")


# -------------------------------------------------------------- integracion
def prueba_repara_un_discurso_completo():
    d = {
        "titulo_en": "Replies to Journalists' Questions",
        "titulo_es": "Replies a las preguntas de los periodistas",
        "orador": "Defence Minister Sergei Shoigu",
        "bloques_es": [
            {"clase": "parrafo", "texto": "Colleagues,", "orador": None},
            {"clase": "parrafo", "texto": "Buenas tardes a todos.",
             "orador": "Healthcare Minister Veronika Skvortsova"},
            {"clase": "corte", "texto": "⟨…⟩", "orador": None},
        ],
    }

    def motor(texto):
        return "Respuestas a las preguntas de los periodistas"

    campos, cuenta = reparar_discurso(d, motor)
    assert campos["titulo_es"] == "Respuestas a las preguntas de los periodistas"
    assert campos["orador"] == "Ministro de Defensa Sergei Shoigu"
    assert campos["bloques_es"][0]["texto"] == "Colegas,"
    assert campos["bloques_es"][1]["orador"] == "Ministra de Salud Veronika Skvortsova"
    # El bloque de corte no se toca.
    assert campos["bloques_es"][2]["texto"] == "⟨…⟩"
    assert cuenta["vocativos"] == 1
    assert cuenta["cargos"] == 2


def prueba_discurso_ya_bien_no_se_cambia():
    d = {
        "titulo_en": "Russian-Armenian talks",
        "titulo_es": "Conversaciones ruso-armenias",
        "orador": "Vladímir Putin",
        "bloques_es": [{"clase": "parrafo",
                        "texto": "En el Kremlin se celebró una reunión.",
                        "orador": None}],
    }
    campos, _ = reparar_discurso(d, lambda t: t)
    assert campos == {}, campos


if __name__ == "__main__":
    hechas = fallas = 0
    for nombre, f in sorted(globals().items()):
        if not nombre.startswith("prueba_") or not callable(f):
            continue
        try:
            f()
            hechas += 1
            print(f"  ok   {nombre}")
        except AssertionError as e:
            fallas += 1
            print(f"  FALLA {nombre}: {e}")
    print(f"\n{hechas} pruebas pasaron, {fallas} fallaron")
    raise SystemExit(1 if fallas else 0)
