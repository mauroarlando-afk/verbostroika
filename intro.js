/* VERBOSTROIKA — la entrada.
 *
 * Tres segundos, mudos: el sello, el nombre y la bajada. Nada más.
 *
 * LA ENTRADA NO HACE NINGÚN RUIDO, A PROPÓSITO. Antes sonaban los primeros
 * compases de La Internacional, sintetizados en el momento. Se sacó todo:
 * la música y también el botón para prenderla. Dos razones, y las dos
 * valen: un programa que arranca haciendo ruido es un problema en una
 * oficina, y esa melodía es un símbolo político que no tiene nada que ver
 * con lo que el programa guarda, que son discursos del presidente ruso
 * actual.
 *
 * Se saltea con un clic o con cualquier tecla, y se apaga en Ajustes.
 */
(() => {
  "use strict";

  const CLAVE_ENTRADA = "verbostroika.entrada";   // "si" | "no"

  const leer = (clave, pordefecto) => {
    try { return localStorage.getItem(clave) || pordefecto; }
    catch (e) { return pordefecto; }
  };
  const guardar = (clave, valor) => {
    try { localStorage.setItem(clave, valor); } catch (e) { /* sin memoria */ }
  };

  // ---------------------------------------------------------------- pantalla
  //
  // La portada se muestra ANTES de que el programa pida nada, así que
  // además de presentar, tapa la espera de la carga. Por eso se va cuando
  // se cumplen las dos cosas: que haya estado el tiempo mínimo, y que los
  // datos estén listos. Con un tope, para que una conexión mala no deje a
  // nadie encerrado mirando el sello.
  let avisarListo = () => {};

  function mostrar() {
    const portada = document.getElementById("portada");
    if (!portada) return;
    portada.hidden = false;
    document.body.dataset.entrada = "1";

    const pocoMovimiento =
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const MINIMO = pocoMovimiento ? 1200 : 4000;
    const TOPE = pocoMovimiento ? 4000 : 10000;

    let cerrada = false;
    const cerrar = () => {
      if (cerrada) return;
      cerrada = true;
      portada.dataset.saliendo = "1";
      setTimeout(() => {
        portada.hidden = true;
        delete document.body.dataset.entrada;
        portada.removeAttribute("data-saliendo");
        const q = document.getElementById("q");
        if (q) q.focus({ preventScroll: true });
      }, 520);
      document.removeEventListener("keydown", porTecla, true);
    };

    const porTecla = (ev) => {
      if (ev.key === "Tab") return;
      cerrar();
    };

    portada.addEventListener("click", cerrar);
    document.addEventListener("keydown", porTecla, true);

    // Sin música, seis segundos de sello quieto eran una eternidad.
    let cumplioMinimo = false;
    let datosListos = false;
    const siCorresponde = () => {
      if (cumplioMinimo && datosListos) cerrar();
    };
    avisarListo = () => { datosListos = true; siCorresponde(); };
    setTimeout(() => { cumplioMinimo = true; siCorresponde(); }, MINIMO);
    setTimeout(cerrar, TOPE);
  }

  window.Entrada = {
    mostrar,
    listo: () => avisarListo(),
    activa: () => leer(CLAVE_ENTRADA, "si") === "si",
    configurar: (entrada) => {
      guardar(CLAVE_ENTRADA, entrada ? "si" : "no");
    },
  };
})();
