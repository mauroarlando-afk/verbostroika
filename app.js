/* VERBOSTROIKA — la app.
 * Funciona de dos maneras con el mismo código: contra el programa local
 * (modo "local") o contra un archivo de datos ya armado (modo "estatico"),
 * que es el que se puede abrir desde el celular.
 */
(() => {
  "use strict";

  const $ = (s, raiz = document) => raiz.querySelector(s);
  const $$ = (s, raiz = document) => Array.from(raiz.querySelectorAll(s));

  const MESES_CORTOS = ["ene", "feb", "mar", "abr", "may", "jun",
                        "jul", "ago", "sep", "oct", "nov", "dic"];
  const TIPOS = {
    messages: "Mensaje a la Asamblea Federal",
    statements: "Declaración",
    deliberations: "Reunión de trabajo",
    speeches: "Discurso",
    comminity_meetings: "Encuentro con la gente",
    press_conferences: "Conferencia de prensa",
    interviews: "Entrevista",
    articles: "Artículo de autor",
  };

  const esc = (t) => String(t == null ? "" : t)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
  const numero = (n) => new Intl.NumberFormat("es-AR").format(Number(n) || 0);

  // La página del Kremlin de donde baja el archivo: la misma dirección que
  // usa el programa (config.BASE_KREMLIN + config.RUTA_TRANSCRIPCIONES).
  // Va en http a propósito: en.kremlin.ru por https no responde desde acá
  // (se queda esperando hasta que corta), y por eso el propio descargador
  // prueba https y cae a http. Si algún día el sitio arregla el https,
  // acá se cambia la palabra y listo.
  const FUENTE_OFICIAL = "http://en.kremlin.ru/events/president/transcripts";
  const fechaCorta = (iso) => {
    const [a, m, d] = String(iso || "").split("-");
    return d ? `${Number(d)} ${MESES_CORTOS[Number(m) - 1]}` : "";
  };
  const fechaLarga = (iso) => (window.PDF ? PDF.formatearFecha(iso) : iso);

  // ---------------------------------------------------------------- estado
  const E = {
    modo: "local",
    archivo: null,          // en modo estático
    temas: [],
    temasPorId: {},
    facetas: { anios: [], tipos: [] },
    estadoArchivo: {},
    config: {},
    lista: null,
    discurso: null,
    cargando: false,
    error: null,
    tarea: null,
    filtros: { q: "", tema: "", anio: "", tipo: "", nuevos: false,
               todos: false, traducidos: false, pagina: 1 },
  };

  // ------------------------------------------------------------ pedir datos
  async function api(ruta, datos) {
    const r = await fetch(ruta, datos === undefined ? {} : {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(datos),
    });
    const cuerpo = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(cuerpo.error || `Error ${r.status}`);
    return cuerpo;
  }

  // Fuente estática: la misma app, sin el programa local. Dos formatos:
  // "sitio"   → datos/indice.json con todo el archivo y un archivo por
  //             discurso, que se baja solo al abrirlo (la copia del celular).
  // "muestra" → datos/muestra.json con unos pocos discursos enteros.
  const Estatica = {
    datos: null,
    formato: "muestra",
    async cargar() {
      let r = await fetch("datos/indice.json");
      if (r.ok) {
        this.datos = await r.json();
        this.formato = "sitio";
        this.datos.indice.forEach((d) => {
          d._b = `${d.t} ${d.te} ${d.c} ${d.l} ${d.o}`.toLowerCase();
        });
        return this.datos;
      }
      r = await fetch("datos/muestra.json");
      if (!r.ok) throw new Error("No se encontró el archivo de datos.");
      this.datos = await r.json();
      this.formato = "muestra";
      this.datos.discursos.forEach((d) => {
        d._b = [
          d.titulo_en, d.titulo_es,
          (d.bloques || []).map((b) => b.texto).join(" "),
          (d.bloques_es || []).map((b) => b.texto).join(" "),
        ].join(" ").toLowerCase();
      });
      return this.datos;
    },
    estado() { return this.datos.estado; },
    temas() { return { temas: this.datos.temas }; },
    facetas() { return this.datos.facetas; },
    _lista() {
      return this.formato === "sitio" ? this.datos.indice : this.datos.discursos;
    },
    _normalizar(d) {
      if (this.formato !== "sitio") {
        return Object.assign({}, d, {
          copete: d.copete_es || d.copete_en || "",
          traducido: !!(d.bloques_es && d.bloques_es.length),
        });
      }
      return {
        id: d.id, fecha: d.f, hora: d.h, lugar: d.l, tipo: d.k, orador: d.o,
        palabras: d.p, titulo_es: d.t, titulo_en: d.te || d.t,
        temas: d.m.map((id) => ({ id })), copete: d.c, traducido: !!d.es,
        nuevo: 0,
      };
    },
    // Los discursos de la copia publicada vienen agrupados por mes. Se
    // guarda el mes que ya se bajó: moverse entre discursos del mismo mes
    // no vuelve a pedir nada.
    _mesEnMano: { clave: "", datos: null },
    async _mes(clave) {
      if (this._mesEnMano.clave === clave) return this._mesEnMano.datos;
      const r = await fetch(`datos/d/${encodeURIComponent(clave)}.json`);
      if (!r.ok) throw new Error("No está en esta copia del archivo.");
      const datos = await r.json();
      this._mesEnMano = { clave, datos };
      return datos;
    },
    async uno(id) {
      if (this.formato === "sitio") {
        const ficha = this.datos.indice.find((x) => String(x.id) === String(id));
        if (!ficha) throw new Error("No está en esta copia del archivo.");
        const mes = await this._mes(String(ficha.f).slice(0, 7));
        const d = mes[String(id)];
        if (!d) throw new Error("No está en esta copia del archivo.");
        const lista = this.datos.indice;
        const i = lista.findIndex((x) => String(x.id) === String(id));
        const comoVecino = (e) => (e
          ? { id: e.id, titulo_es: e.t, titulo_en: e.te || e.t } : null);
        d.vecinos = {
          anterior: comoVecino(lista[i + 1]),
          siguiente: comoVecino(i > 0 ? lista[i - 1] : null),
        };
        return d;
      }
      const d = this.datos.discursos.find((x) => String(x.id) === String(id));
      if (!d) throw new Error("No está en el archivo.");
      const lista = this.datos.discursos.slice()
        .sort((a, b) => (a.fecha < b.fecha ? -1 : 1));
      const i = lista.indexOf(d);
      return Object.assign({}, d, {
        vecinos: {
          anterior: i > 0 ? lista[i - 1] : null,
          siguiente: i < lista.length - 1 ? lista[i + 1] : null,
        },
        temas_detalle: (d.temas || []).map((t) =>
          Object.assign({}, t, {
            nombre: (E.temasPorId[t.id] || {}).nombre || t.id,
          })),
      });
    },
    buscar(f) {
      const sitio = this.formato === "sitio";
      let items = this._lista().slice();
      const fecha = (d) => (sitio ? d.f : d.fecha);
      if (!f.todos && !sitio) items = items.filter((d) => d.es_putin !== false);
      if (f.tema) {
        items = items.filter((d) => (sitio ? d.m.includes(f.tema)
          : (d.temas || []).some((t) => t.id === f.tema)));
      }
      if (f.anio) items = items.filter((d) => String(fecha(d)).startsWith(f.anio));
      if (f.tipo) items = items.filter((d) => (sitio ? d.k : d.tipo) === f.tipo);
      if (f.traducidos) {
        items = items.filter((d) => (sitio ? d.es
          : (d.bloques_es && d.bloques_es.length)));
      }
      const q = (f.q || "").trim().toLowerCase();
      if (q) {
        const frases = (q.match(/"[^"]+"/g) || []).map((x) => x.slice(1, -1));
        const sueltas = q.replace(/"[^"]*"/g, "").split(/\s+/).filter(Boolean);
        const fuera = sueltas.filter((x) => x.startsWith("-")).map((x) => x.slice(1));
        const dentro = sueltas.filter((x) => !x.startsWith("-")).concat(frases);
        items = items.filter((d) =>
          dentro.every((x) => d._b.includes(x)) &&
          !fuera.some((x) => d._b.includes(x)));
      }
      // Del más nuevo al más viejo. En la copia publicada no hay puntaje de
      // relevancia, así que cuando se busca algo el orden sigue siendo por
      // fecha: el filtro ya dejó solo lo que coincide.
      items.sort((a, b) => (fecha(a) > fecha(b) ? -1 : 1));
      const porPagina = 24;
      const pagina = Math.max(1, f.pagina || 1);
      return {
        total: items.length,
        pagina,
        paginas: Math.max(1, Math.ceil(items.length / porPagina)),
        items: items.slice((pagina - 1) * porPagina, pagina * porPagina)
          .map((d) => this._normalizar(d)),
      };
    },
  };

  const Fuente = {
    estado: () => E.modo === "local" ? api("/api/estado") : Estatica.estado(),
    temas: () => E.modo === "local" ? api("/api/temas") : Estatica.temas(),
    facetas: () => E.modo === "local" ? api("/api/facetas") : Estatica.facetas(),
    uno: (id) => E.modo === "local" ? api(`/api/discursos/${id}`) : Estatica.uno(id),
    buscar(f) {
      if (E.modo !== "local") return Estatica.buscar(f);
      const p = new URLSearchParams();
      if (f.q) p.set("q", f.q);
      if (f.tema) p.set("tema", f.tema);
      if (f.anio) p.set("anio", f.anio);
      if (f.tipo) p.set("tipo", f.tipo);
      if (f.nuevos) p.set("nuevos", "1");
      if (f.todos) p.set("todos", "1");
      if (f.traducidos) p.set("traducidos", "1");
      // El orden no se elige: si hay algo escrito en el buscador, los que
      // mejor coinciden van arriba; si no, del más nuevo al más viejo.
      p.set("orden", (f.q || "").trim() ? "relevancia" : "fecha_desc");
      p.set("pagina", String(f.pagina || 1));
      return api("/api/discursos?" + p.toString());
    },
  };

  // ------------------------------------------------------------------ rutas
  function rutaActual() {
    const h = location.hash.replace(/^#\/?/, "");
    if (h.startsWith("d/")) return { vista: "lectura", id: h.slice(2) };
    return { vista: "lista" };
  }

  function irA(ruta) { location.hash = ruta; }

  // ------------------------------------------------------------- dibujar
  const principal = $("#principal");

  function dibujarRiel() {
    // "Solo en español" servía mientras faltaba traducir: dejaba ver lo que
    // ya se podía leer. Con el archivo entero traducido no filtra nada y es
    // un botón que promete una diferencia que no existe. Se esconde solo,
    // por la misma razón que la barra de traducción, y vuelve a aparecer si
    // entran discursos nuevos sin traducir.
    const sinTraducir = (E.estadoArchivo.de_putin || E.estadoArchivo.total || 0)
      - (E.estadoArchivo.traducidos || 0);
    const soloEs = $("#solo-traducidos");
    if (soloEs && soloEs.parentElement) {
      soloEs.parentElement.hidden = sinTraducir <= 0;
      if (sinTraducir <= 0 && E.filtros.traducidos) {
        E.filtros.traducidos = false;
        soloEs.setAttribute("aria-pressed", "false");
      }
    }

    const temas = $("#temas");
    temas.innerHTML = E.temas.map((t) => `
      <button class="filtro" type="button" data-tema="${esc(t.id)}"
              aria-pressed="${E.filtros.tema === t.id}">
        <span class="filtro-cuadro" style="background:${esc(t.color)}"></span>
        <span class="filtro-nombre">${esc(t.nombre)}</span>
        <span class="filtro-cantidad">${numero(t.cantidad)}</span>
      </button>`).join("");

    const tipos = $("#tipos");
    const listaTipos = (E.facetas.tipos || []).filter((t) => t.id);
    $("#grupo-tipos").hidden = listaTipos.length === 0;
    tipos.innerHTML = listaTipos.map((t) => `
      <button class="filtro" type="button" data-tipo="${esc(t.id)}"
              aria-pressed="${E.filtros.tipo === t.id}">
        <span class="filtro-nombre">${esc(t.nombre || TIPOS[t.id] || t.id)}</span>
        <span class="filtro-cantidad">${numero(t.cantidad)}</span>
      </button>`).join("");

    const anios = $("#anios");
    anios.innerHTML = (E.facetas.anios || []).map((a) => `
      <button class="anio" type="button" data-anio="${esc(a.anio)}"
              aria-pressed="${E.filtros.anio === a.anio}"
              title="${numero(a.n)} en ${esc(a.anio)}">${esc(a.anio)}</button>`).join("");

    dibujarPlan();
    dibujarConviteTraductor();

    const e = E.estadoArchivo;
    // El archivo va de 1999 a hoy, pero tiene un agujero de cuatro años:
    // entre 2008 y 2012 Putin fue primer ministro y el presidente era
    // Medvédev. Decir "1999 a 2026" sin aclararlo haría creer que están
    // todos los años. Los huecos los manda el programa, sacados de la
    // misma tabla que decide qué discurso entra y cuál no.
    // El hueco va pegado abajo del período, más chico y más apagado: es una
    // aclaración de esa línea, no un renglón más. Antes decía "No están
    // 2008-2012: fue primer ministro", que entra como un cartel de error.
    const huecos = (e.sin_putin || []).map((h) =>
      `Se excluyen desde ${esc(h.anios.replace("-", " a "))}, `
      + `cuando fue Primer Ministro`
    ).join("; ");
    // Cuando está todo traducido, "9.106 discursos" y "9.106 traducidos" son
    // el mismo número dicho dos veces. El renglón solo aparece si falta algo.
    const faltan = (e.de_putin || 0) - (e.traducidos || 0);
    $("#riel-pie").innerHTML = `
      <strong>${numero(e.de_putin || 0)}</strong> discursos de Vladímir Putin<br>
      ${faltan > 0
        ? `<strong>${numero(e.traducidos || 0)}</strong> traducidos al español<br>`
        : ""}
      ${e.desde ? `${esc(e.desde.slice(0, 4))} a ${esc((e.hasta || "").slice(0, 4))}` : ""}
      ${huecos ? `<span class="riel-pie-nota">${huecos}</span>` : "<br>"}
      <span>Fuente: <a class="riel-pie-fuente" href="${esc(FUENTE_OFICIAL)}"
         target="_blank" rel="noopener noreferrer">kremlin.ru</a></span>`;
  }

  /** El convite a poner DeepL, el traductor bueno.
   *
   *  Argos traduce sin internet y sin límite, y por eso es el que hace los
   *  9.106 discursos viejos. Pero con los títulos cortos y los nombres
   *  propios trastabilla. DeepL regala 500.000 caracteres por mes, que
   *  para los pocos discursos que entran por día sobra de lejos. La cuenta
   *  se hace una vez y después el programa traduce solo.
   *
   *  Por eso esto aparece arriba de todo y no escondido en Ajustes: es un
   *  trámite de una sola vez que cambia la calidad de todo lo que entra.
   *  Se va para siempre apenas hay clave cargada; «Más tarde» lo calla
   *  hasta la próxima vez que se abra el programa.
   */
  let conviteCallado = false;
  function dibujarConviteTraductor() {
    const caja = document.getElementById("convite-traductor");
    if (!caja) return;
    const e = E.estadoArchivo || {};
    const yaEsta = !!e.motor_nuevos;   // el servidor lo manda vacío si no anda
    if (E.modo !== "local" || yaEsta || conviteCallado) {
      caja.hidden = true;
      caja.innerHTML = "";
      return;
    }
    caja.hidden = false;
    caja.innerHTML = `
      <div class="convite">
        <div class="convite-texto">
          <b>Los discursos nuevos pueden entrar mejor traducidos.</b>
          Hoy los traduce Argos, que trabaja en tu computadora y tropieza con
          los títulos y los nombres propios. DeepL regala 500.000 caracteres
          por mes, de sobra para lo que entra por día. Es una cuenta gratuita,
          se hace una sola vez y después el programa traduce solo.
        </div>
        <div class="convite-botones">
          <a class="boton boton-fuerte" href="https://www.deepl.com/pro-api"
             target="_blank" rel="noopener noreferrer">Crear la cuenta gratis</a>
          <button class="boton" type="button" data-accion="abrir-ajustes">
            Ya la tengo: pegar la clave</button>
          <button class="boton boton-apagado" type="button"
                  data-accion="convite-mas-tarde">Más tarde</button>
        </div>
      </div>`;
  }

  function dibujarPlan() {
    const plan = document.getElementById("plan");
    if (E.modo !== "local") { plan.hidden = true; return; }
    const e = E.estadoArchivo;
    // El avance se mide en páginas del feed leídas, no contra un total
    // fijo de discursos: el archivo guarda solo a Putin presidente, así
    // que contar contra todo lo que publica el Kremlin daría siempre
    // menos de 100% por más que esté completo.
    const leidas = Number(e.ingesta_pagina || 0);
    const todas = Number(e.ingesta_paginas || 0);
    const bajado = e.ingesta_completa ? 100
      : todas ? Math.min(100, Math.round(100 * leidas / todas))
      : (e.total ? 1 : 0);
    const base = e.de_putin || e.total || 1;
    const hechos = e.traducidos || 0;
    const traducido = Math.min(100, Math.round(100 * hechos / base));
    // Una barra llena para siempre no informa nada y ocupa el lugar más
    // visible del riel: la de bajar solo aparece mientras falta bajar.
    const filas = [];
    if (bajado < 100) {
      filas.push(`<div class="plan-fila">
        <span class="plan-nombre">Bajando el archivo <b>${bajado}%</b></span>
        <span class="plan-barra"><i style="width:${bajado}%"></i></span>
      </div>`);
    }
    if (traducido < 100) {
      // El número, no el porcentaje. Con 9.106 discursos, traducir 300
      // redondea a 3% y traducir 20 redondea a 0%: la barra decía "0%"
      // después de una noche de trabajo y parecía que no había pasado
      // nada. El conteo no miente nunca.
      const cuenta = hechos
        ? `<b>${numero(hechos)}</b> de ${numero(base)}`
        : `<b>ninguno</b> de ${numero(base)} todavía`;
      filas.push(`<div class="plan-fila">
        <span class="plan-nombre">Traducido al español ${cuenta}</span>
        <span class="plan-barra"><i style="width:${
          hechos && traducido < 1 ? 1 : traducido}%"></i></span>
      </div>`);
    }
    if (!filas.length) { plan.hidden = true; plan.innerHTML = ""; return; }
    plan.hidden = false;
    plan.innerHTML = `<h2 class="grupo-titulo">Lo que falta</h2>` + filas.join("");
  }

  function dibujarCabeza() {
    const l = E.lista;
    const e = E.estadoArchivo;
    const c = $("#cuenta");
    if (!l) {
      c.textContent = "";
    } else if (l.total === 0) {
      c.textContent = "Ningún discurso coincide";
    } else {
      const filtrado = E.filtros.q || E.filtros.tema || E.filtros.anio ||
        E.filtros.tipo || E.filtros.nuevos;
      c.innerHTML = `<b>${numero(l.total)}</b> ${filtrado ? "coinciden" : "discursos"}` +
        (l.paginas > 1 ? ` — página ${l.pagina} de ${l.paginas}` : "");
    }
    const bn = $("#ver-nuevos");
    if (e.nuevos) {
      bn.hidden = false;
      bn.textContent = `Sin leer: ${numero(e.nuevos)}`;
      bn.setAttribute("aria-pressed", String(E.filtros.nuevos));
    } else {
      bn.hidden = true;
    }
    $("#actualizar").hidden = E.modo !== "local";
    $("#ajustes").hidden = E.modo !== "local";
  }

  function chipsTema(d) {
    return (d.temas || []).map((t) => {
      const info = E.temasPorId[t.id] || {};
      return `<span class="tema" style="--color-tema:${esc(info.color || "#D52B1E")}">
        ${esc(info.nombre || t.id)}</span>`;
    }).join("");
  }

  function resaltar(texto) {
    return esc(texto).replace(/&lt;&lt;&lt;/g, "<mark>").replace(/&gt;&gt;&gt;/g, "</mark>");
  }

  function dibujarLista() {
    if (E.cargando && !E.lista) {
      principal.innerHTML = `<div class="cargando"><span class="rayita"><i></i></span>
        Buscando en el archivo…</div>`;
      return;
    }
    if (E.error) {
      principal.innerHTML = panelError(E.error);
      return;
    }
    const e = E.estadoArchivo;
    if (!e.total) {
      principal.innerHTML = panelVacio();
      return;
    }
    const l = E.lista || { items: [], total: 0, paginas: 1, pagina: 1 };
    if (!l.items.length) {
      principal.innerHTML = `<div class="panel">
        <h2>Sin coincidencias</h2>
        <p>No hay discursos que cumplan con lo que estás buscando.</p>
        <div class="panel-acciones">
          <button class="boton boton-fuerte" type="button" data-accion="limpiar-filtros">
            Quitar los filtros</button>
        </div></div>`;
      return;
    }
    principal.innerHTML = `<div class="lista">${l.items.map(fichaHTML).join("")}
      ${paginacionHTML(l)}</div>`;
  }

  /** ¿Queda algo sin traducir? Mientras la traducción iba por la mitad, la
   *  insignia "Español" decía cuáles ya se podían leer. Con el archivo
   *  entero traducido la lleva cada discurso y no distingue nada: es ruido
   *  repetido 9.106 veces. Aparece sola de nuevo si entran sin traducir. */
  function haySinTraducir() {
    const e = E.estadoArchivo || {};
    return (e.de_putin || e.total || 0) - (e.traducidos || 0) > 0;
  }

  function fichaHTML(d) {
    const titulo = d.titulo_es || d.titulo_en;
    const copete = d.fragmento ? resaltar(d.fragmento) : esc(d.copete || "");
    const [anio] = String(d.fecha).split("-");
    return `<button class="ficha" type="button" data-id="${d.id}"
            data-nuevo="${d.nuevo ? 1 : 0}">
      <span class="ficha-fecha">
        <span class="ficha-anio">${esc(anio)}</span>
        <span class="ficha-dia">${esc(fechaCorta(d.fecha))}</span>
      </span>
      <span>
        <span class="ficha-titulo">${esc(titulo)}</span>
        ${copete ? `<span class="ficha-copete">${copete}</span>` : ""}
        <span class="ficha-pie">
          <span class="marcas">${chipsTema(d)}</span>
          ${d.nuevo ? '<span class="insignia insignia-nueva">' +
            '<svg class="punto" aria-hidden="true"><use href="#i-punto"/></svg>' +
            'Nuevo</span>' : ""}
          ${d.traducido && haySinTraducir()
            ? '<span class="insignia insignia-es">Español</span>' : ""}
          <span class="dato">${numero(d.palabras)} palabras</span>
          ${d.lugar ? `<span class="dato">${esc(d.lugar)}</span>` : ""}
        </span>
      </span>
    </button>`;
  }

  function paginacionHTML(l) {
    if (l.paginas <= 1) return "";
    return `<nav class="paginacion" aria-label="Páginas">
      <button class="boton boton-chico" type="button" data-pagina="${l.pagina - 1}"
        ${l.pagina <= 1 ? "disabled" : ""}>Anteriores</button>
      <span class="paginacion-donde">${l.pagina} / ${l.paginas}</span>
      <button class="boton boton-chico" type="button" data-pagina="${l.pagina + 1}"
        ${l.pagina >= l.paginas ? "disabled" : ""}>Siguientes</button>
    </nav>`;
  }

  function panelVacio() {
    if (E.modo !== "local") {
      return `<div class="panel"><h2>Sin datos</h2>
        <p>Esta copia no trae discursos cargados.</p></div>`;
    }
    return `<div class="panel">
      <h2>El archivo está vacío</h2>
      <p>Falta bajar las transcripciones de kremlin.ru. Son unas 11.000, desde
      el 31 de diciembre de 1999 hasta hoy, y tarda entre veinte y cuarenta
      minutos según tu conexión. Se puede cortar y seguir después.</p>
      <div class="panel-acciones">
        <button class="boton boton-fuerte" type="button" data-accion="bajar-todo">
          <svg aria-hidden="true"><use href="#i-bajar-archivo"/></svg>
          Bajar el archivo</button>
        <button class="boton" type="button" data-accion="bajar-ultimos">
          Bajar solo lo último</button>
      </div>
      <p style="margin-top:24px">También se puede hacer desde la consola:</p>
      <code>VERBOSTROIKA bajar --tipos</code>
    </div>`;
  }

  function panelError(mensaje) {
    return `<div class="panel">
      <h2>Algo salió mal</h2>
      <p>${esc(mensaje)}</p>
      <div class="panel-acciones">
        <button class="boton boton-fuerte" type="button" data-accion="reintentar">
          Reintentar</button>
      </div></div>`;
  }

  // ----------------------------------------------------------- lectura
  function dibujarLectura() {
    const d = E.discurso;
    if (!d) {
      principal.innerHTML = `<div class="cargando"><span class="rayita"><i></i></span>
        Abriendo el discurso…</div>`;
      return;
    }
    const hayEs = !!(d.bloques_es && d.bloques_es.length);
    // «Rehacer» usa el motor de los nuevos, que es el bueno; solo tiene
    // sentido si ese motor está puesto y no es el que ya tradujo esto.
    const motorBueno = E.estadoArchivo.motor_nuevos ||
      E.estadoArchivo.motor;
    const motorPuesto = motorBueno;
    const mejorable = hayEs && E.modo === "local" && motorBueno &&
      motorBueno !== "ninguno" && d.motor_es !== motorBueno;
    const verEs = hayEs && d._idioma !== "en";
    const bloques = verEs ? d.bloques_es : d.bloques;
    const titulo = (verEs && d.titulo_es) ? d.titulo_es : d.titulo_en;

    principal.innerHTML = `
      <div class="lectura">
        <div class="herramientas">
          <button class="boton boton-chico" type="button" data-accion="volver">
            <svg aria-hidden="true"><use href="#i-anterior"/></svg> Volver
          </button>
          ${hayEs && (d.bloques || []).length ? `<button class="boton boton-chico"
              type="button" data-accion="cambiar-idioma">
              <svg aria-hidden="true"><use href="#i-traducir"/></svg>
              ${verEs ? "Ver el original" : "Ver en español"}</button>`
            : (E.modo === "local" ? `<button class="boton boton-chico boton-fuerte"
                type="button" data-accion="traducir">
              <svg aria-hidden="true"><use href="#i-traducir"/></svg>
              Traducir al español</button>` : "")}
          ${mejorable ? `<button class="boton boton-chico" type="button"
              data-accion="rehacer-traduccion">
              <svg aria-hidden="true"><use href="#i-actualizar"/></svg>
              Rehacer mejor, con ${esc(motorPuesto)}</button>`
            : ""}
          <span class="herramientas-separador"></span>
          <button class="boton boton-grande" type="button" data-accion="ver-pdf"
                  aria-label="Ver el PDF">
            <svg aria-hidden="true"><use href="#i-pdf"/></svg>
            <span class="rotulo-boton">Ver el PDF</span></button>
          <button class="boton boton-grande boton-fuerte" type="button"
                  data-accion="compartir" aria-label="Compartir">
            <svg aria-hidden="true"><use href="#i-compartir"/></svg>
            <span class="rotulo-boton">Compartir</span></button>
        </div>

        <article class="pliego">
          <header class="pliego-encabezado">
            <p class="pliego-fecha">${esc(fechaLarga(d.fecha))}${
              d.hora ? ` · ${esc(d.hora)}` : ""}</p>
            <h1>${esc(titulo)}</h1>
            ${!verEs && hayEs === false && d.titulo_es ? "" : ""}
            ${verEs ? "" : `<p style="color:#5C584F;font-size:15px;margin:0">
                Texto original en inglés, tal como lo publica el Kremlin.</p>`}
            <dl class="pliego-ficha">
              <div><dt>Orador</dt><dd>${esc(d.orador || "Vladímir Putin")}</dd></div>
              <div><dt>Lugar</dt><dd>${esc(d.lugar || "No indicado")}</dd></div>
              <div><dt>Tipo</dt><dd>${esc(d.tipo_nombre || TIPOS[d.tipo] || "Transcripción")}</dd></div>
              <div><dt>Extensión</dt><dd>${numero(d.palabras)} palabras</dd></div>
            </dl>
            <p class="ficha-pie" style="margin-top:16px">
              <span class="marcas">${chipsTema(d)}</span></p>
          </header>
          <div class="cuerpo">${bloques.map(bloqueHTML).join("")}</div>
          <footer class="pliego-pie">
            ${esc(d.atribucion || "Fuente: Sitio oficial del Presidente de Rusia (kremlin.ru)")}<br>
            <a href="${esc(d.url)}" target="_blank" rel="noopener noreferrer">${esc(d.url)}</a>
            <!-- Antes acá iban dos renglones más: que la traducción era
                 automática y una advertencia en negrita para rehacerla con
                 DeepL. Con el archivo entero traducido por Argos, esa
                 advertencia aparecía en los 9.106 discursos, uno por uno, y
                 lo que se repite siempre deja de leerse. El dato no se
                 perdió: la tapa del PDF, que es lo que sale de acá, sigue
                 diciendo que el texto es una traducción automática y con
                 qué motor. -->
          </footer>
        </article>

        <nav class="vecinos" aria-label="Discursos vecinos">
          ${vecinoHTML(d.vecinos && d.vecinos.anterior, "Anterior")}
          ${vecinoHTML(d.vecinos && d.vecinos.siguiente, "Siguiente")}
        </nav>
      </div>`;
    window.scrollTo(0, 0);
  }

  function bloqueHTML(b) {
    if (b.clase === "corte") return `<p class="corte">…</p>`;
    const texto = esc(b.texto);
    const rotulo = b.inicio && b.orador && b.clase !== "pregunta"
      ? `<p class="orador${/putin/i.test(b.orador) ? "" : " otro"}">${esc(b.orador)}</p>`
      : "";
    if (b.clase === "pregunta") return `${rotulo}<p class="pregunta">${texto}</p>`;
    if (b.clase === "cita") return `${rotulo}<p class="cita">${texto}</p>`;
    return `${rotulo}<p>${texto}</p>`;
  }

  function vecinoHTML(v, etiqueta) {
    if (!v) return `<span class="vecino vecino-vacio"></span>`;
    return `<button class="vecino" type="button" data-ir="${v.id}">
      <span>${etiqueta}</span><b>${esc(v.titulo_es || v.titulo_en)}</b></button>`;
  }

  // -------------------------------------------------------------- hojas
  function cerrarHoja() { $("#hojas").innerHTML = ""; }

  function abrirHoja(titulo, bajada, contenido) {
    $("#hojas").innerHTML = `
      <div class="fondo" data-fondo="1">
        <section class="hoja" role="dialog" aria-modal="true"
                 aria-label="${esc(titulo)}" style="position:relative">
          <button class="boton boton-chico hoja-cerrar" type="button"
                  data-accion="cerrar-hoja" aria-label="Cerrar">
            <svg aria-hidden="true"><use href="#i-cerrar"/></svg></button>
          <h2 class="hoja-titulo">${esc(titulo)}</h2>
          ${bajada ? `<p class="hoja-bajada">${bajada}</p>` : ""}
          ${contenido}
        </section>
      </div>`;
    const foco = $(".hoja button, .hoja input, .hoja select");
    if (foco) foco.focus();
    // Mientras el cursor está adentro del visor de PDF, las teclas se las
    // queda el visor y Escape no llega. Al sacar el mouse de ahí, la hoja
    // se vuelve a quedar con el foco y Escape cierra como corresponde.
    const hoja = $(".hoja");
    if (hoja) {
      hoja.addEventListener("mouseenter", () => {
        const dentro = document.activeElement;
        if (dentro && dentro.tagName === "IFRAME") {
          const cerrar = $(".hoja-cerrar");
          if (cerrar) cerrar.focus();
        }
      });
    }
  }

  function datosParaPDF(d) {
    const verEs = !!(d.bloques_es && d.bloques_es.length) && d._idioma !== "en";
    return {
      idioma: verEs ? "es" : "en",
      temas: (d.temas || []).map((t) => Object.assign(
        {}, t, E.temasPorId[t.id] || {})),
      atribucion: d.atribucion ||
        "Fuente: Sitio oficial del Presidente de Rusia (kremlin.ru)",
      notaTraduccion: verEs ? notaDeTraduccion(d) : "",
    };
  }

  const MOTORES_AUTOMATICOS = ["claude", "deepl", "argos"];
  function notaDeTraduccion(d) {
    const motor = d.motor_es || "";
    if (MOTORES_AUTOMATICOS.includes(motor)) {
      return `Traducción automática al español (${motor}), sin revisión humana.`;
    }
    if (motor) return `Traducción al español (${motor}).`;
    return "Traducción al español.";
  }

  function nombreArchivo(d) {
    const titulo = (d.titulo_es || d.titulo_en || "discurso")
      .toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "")
      .replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 60);
    return `putin-${d.fecha}-${titulo}.pdf`;
  }

  let pdfActual = null;

  function construirPDF(d) {
    if (pdfActual && pdfActual.id === d.id && pdfActual.idioma === d._idioma) {
      return pdfActual;
    }
    const blob = PDF.construir(d, datosParaPDF(d));
    if (pdfActual) URL.revokeObjectURL(pdfActual.url);
    pdfActual = {
      id: d.id, idioma: d._idioma, blob,
      url: URL.createObjectURL(blob), nombre: nombreArchivo(d),
    };
    return pdfActual;
  }

  function verPDF() {
    const d = E.discurso;
    let p;
    try {
      p = construirPDF(d);
    } catch (err) {
      abrirHoja("No se pudo armar el PDF", esc(err.message), "");
      return;
    }
    // Los botones van ARRIBA del visor. Abajo quedaban fuera de la
    // pantalla: el visor ocupa todo el alto de la hoja y había que
    // adivinar que más abajo había algo.
    abrirHoja("El PDF", "Mirá cómo quedó antes de mandarlo o guardarlo.", `
      <div class="panel-acciones" style="margin:0 0 16px">
        <button class="boton boton-fuerte" type="button" data-accion="compartir">
          <svg aria-hidden="true"><use href="#i-compartir"/></svg> Compartir</button>
        <button class="boton" type="button" data-accion="descargar-pdf">
          <svg aria-hidden="true"><use href="#i-guardar"/></svg> Guardar el PDF</button>
        <a class="boton" href="${p.url}" target="_blank" rel="noopener noreferrer">
          Abrir en otra pestaña</a>
      </div>
      <iframe class="vista-pdf" src="${p.url}" title="Vista previa del PDF"></iframe>
      <small class="vista-pdf-aviso">Si acá se ve en blanco, el visor de PDF del
      navegador está apagado: abrilo en otra pestaña o guardalo, que el archivo
      está bien.</small>`);
  }

  function descargarPDF() {
    const p = construirPDF(E.discurso);
    const a = document.createElement("a");
    a.href = p.url;
    a.download = p.nombre;
    document.body.appendChild(a);
    a.click();
    a.remove();
  }

  async function compartir() {
    const d = E.discurso;
    let p;
    try {
      p = construirPDF(d);
    } catch (err) {
      abrirHoja("No se pudo armar el PDF", esc(err.message), "");
      return;
    }
    const titulo = d.titulo_es || d.titulo_en;
    const texto = `${titulo} — ${fechaLarga(d.fecha)}\n${d.url}`;
    const archivo = new File([p.blob], p.nombre, { type: "application/pdf" });

    if (navigator.canShare && navigator.canShare({ files: [archivo] })) {
      try {
        await navigator.share({ files: [archivo], title: titulo, text: texto });
        cerrarHoja();
        return;
      } catch (err) {
        if (err && err.name === "AbortError") return;
      }
    }
    hojaCompartir(d, p, texto);
  }

  function hojaCompartir(d, p, texto) {
    const url = encodeURIComponent(d.url);
    const t = encodeURIComponent(texto);
    abrirHoja("Compartir", "Tu navegador no deja mandar el archivo directo, " +
      "así que el PDF se guarda y vos lo adjuntás.", `
      <div class="opciones">
        <button class="opcion" type="button" data-accion="descargar-pdf">
          <svg aria-hidden="true"><use href="#i-guardar"/></svg>
          <span><b>Guardar el PDF</b>
          <small>Queda en tu carpeta de descargas: ${esc(p.nombre)}</small></span>
        </button>
        <a class="opcion" href="https://wa.me/?text=${t}" target="_blank"
           rel="noopener noreferrer" data-accion="abrir-con-pdf">
          <svg aria-hidden="true"><use href="#i-charla"/></svg>
          <span><b>WhatsApp</b>
          <small>Guarda el PDF y abre WhatsApp con el título y el enlace. El
          archivo lo adjuntás vos con el clip.</small></span>
        </a>
        <a class="opcion" href="https://t.me/share/url?url=${url}&text=${t}"
           target="_blank" rel="noopener noreferrer" data-accion="abrir-con-pdf">
          <svg aria-hidden="true"><use href="#i-avion"/></svg>
          <span><b>Telegram</b>
          <small>Guarda el PDF y abre Telegram con el enlace. El archivo lo
          adjuntás vos.</small></span>
        </a>
        <a class="opcion" href="mailto:?subject=${encodeURIComponent(
            d.titulo_es || d.titulo_en)}&body=${t}" data-accion="abrir-con-pdf">
          <svg aria-hidden="true"><use href="#i-sobre"/></svg>
          <span><b>Correo</b>
          <small>Guarda el PDF y abre tu programa de correo con el asunto
          puesto. El archivo lo adjuntás vos.</small></span>
        </a>
        <button class="opcion" type="button" data-accion="copiar-texto">
          <svg aria-hidden="true"><use href="#i-copiar"/></svg>
          <span><b>Copiar el texto</b>
          <small>El discurso entero al portapapeles, con la fuente al pie.</small></span>
        </button>
        <a class="opcion" href="${esc(d.url)}" target="_blank" rel="noopener noreferrer">
          <svg aria-hidden="true"><use href="#i-fuente"/></svg>
          <span><b>Abrir en kremlin.ru</b>
          <small>El original publicado por el Kremlin.</small></span>
        </a>
      </div>`);
  }

  async function copiarTexto() {
    const d = E.discurso;
    const verEs = !!(d.bloques_es && d.bloques_es.length) && d._idioma !== "en";
    const bloques = verEs ? d.bloques_es : d.bloques;
    const partes = [(verEs && d.titulo_es) || d.titulo_en, "",
      fechaLarga(d.fecha) + (d.lugar ? `, ${d.lugar}` : ""), ""];
    let orador = null;
    for (const b of bloques) {
      if (b.clase === "corte") { partes.push("[…]"); continue; }
      if (b.inicio && b.orador && b.orador !== orador) {
        partes.push("", b.orador.toUpperCase() + ":");
        orador = b.orador;
      }
      partes.push(b.texto);
    }
    partes.push("", d.atribucion ||
      "Fuente: Sitio oficial del Presidente de Rusia (kremlin.ru)", d.url);
    try {
      await navigator.clipboard.writeText(partes.join("\n"));
      avisarEnHoja("Copiado. Ya lo podés pegar donde quieras.", "bueno");
    } catch (err) {
      avisarEnHoja("El navegador no dejó copiar. Probá con el PDF.", "malo");
    }
  }

  function avisarEnHoja(mensaje, clase) {
    const hoja = $(".hoja");
    if (!hoja) return;
    const previo = $(".hoja .aviso-volante");
    if (previo) previo.remove();
    const div = document.createElement("div");
    div.className = `aviso aviso-volante aviso-${clase === "malo" ? "malo" : "bueno"}`;
    div.setAttribute("role", "status");
    div.textContent = mensaje;
    hoja.insertBefore(div, hoja.children[2] || null);
  }

  // ----------------------------------------------------------- ajustes
  async function hojaAjustes() {
    let cfg = {};
    try { cfg = await api("/api/configuracion"); } catch (err) { /* sigue */ }
    E.config = cfg;
    const motor = cfg.motor_traduccion || "ninguno";
    const motorNuevos = cfg.motor_nuevos || motor;
    const pideClave = (m) => (m === "deepl" && !cfg.tiene_clave_deepl) ||
      (m === "claude" && !cfg.tiene_clave_anthropic);
    const sinClave = pideClave(motor) || pideClave(motorNuevos);
    const cuales = [motor, motorNuevos].filter(pideClave);
    const opciones = (puesto) => Object.entries(cfg.motores || {}).map(
      ([k, v]) => `<option value="${esc(k)}" ${k === puesto ? "selected" : ""}>`
        + `${esc(v)}</option>`).join("");
    abrirHoja("Ajustes", "", `
      ${motor === "ninguno" ? `<div class="aviso">Sin traductor, la app muestra
        los discursos en inglés tal como los publica el Kremlin.</div>` : ""}
      ${sinClave ? `<div class="aviso aviso-malo">Elegiste
        ${esc([...new Set(cuales)].join(" y "))} pero todavía no cargaste la
        clave.</div>` : ""}
      <div class="campo">
        <label for="motor">Traductor del archivo</label>
        <select id="motor">
          ${opciones(motor)}
        </select>
        <small>El que traduce los 9.106 discursos viejos. Son 79 millones de
        caracteres: solo Argos puede, porque traduce en tu computadora, sin
        límite y sin costo.</small>
      </div>
      <div class="campo">
        <label for="motor-nuevos">Traductor de los discursos nuevos</label>
        <select id="motor-nuevos">
          ${opciones(motorNuevos)}
        </select>
        <small>El que traduce lo que entra de ahora en adelante, y el que usa
        el botón «Rehacer mejor» de un discurso suelto. Son pocos por día:
        entran holgados en los 500.000 caracteres gratis por mes de DeepL, que
        traduce bastante mejor. La clave se saca en deepl.com/pro-api.</small>
      </div>
      <div class="campo" id="campo-clave">
        <label for="clave">Clave del traductor</label>
        <input id="clave" type="password" placeholder="Pegá la clave acá"
               autocomplete="off">
        <small>Se guarda solo en tu computadora, en
        datos/configuracion.json.</small>
      </div>
      <div class="campo">
        <label for="tg-token">Aviso al celular por Telegram (opcional)</label>
        <input id="tg-token" type="password" placeholder="Token del bot"
               autocomplete="off">
        <input id="tg-chat" type="text" placeholder="Tu chat id"
               style="margin-top:8px" autocomplete="off">
        <small>${cfg.tiene_telegram ? "Ya está configurado. " : ""}Sirve para que
        te llegue el aviso al teléfono cuando aparece un discurso nuevo.</small>
      </div>
      <div class="campo">
        <label>La entrada</label>
        <div>
          <button class="filtro" type="button" id="ver-entrada"
                  aria-pressed="${window.Entrada && Entrada.activa()}">
            <span class="filtro-nombre">Mostrar la entrada al abrir</span></button>
        </div>
        <small>Dura tres segundos y es muda. Si la apagás, el programa abre
        directo en la lista.</small>
      </div>
      <div class="panel-acciones">
        <button class="boton boton-fuerte" type="button" data-accion="guardar-ajustes">
          Guardar los ajustes</button>
        <button class="boton" type="button" data-accion="probar-alerta">
          Probar el aviso</button>
      </div>`);
  }

  async function guardarAjustes() {
    if (window.Entrada) {
      Entrada.configurar($("#ver-entrada").getAttribute("aria-pressed") === "true");
    }
    const motor = $("#motor").value;
    const motorNuevos = $("#motor-nuevos").value;
    const clave = $("#clave").value.trim();
    const cambios = { motor_traduccion: motor, motor_nuevos: motorNuevos };
    // La clave que se pega vale para el motor que la necesite, sea el del
    // archivo o el de los nuevos.
    const usa = (m) => motor === m || motorNuevos === m;
    if (clave && usa("deepl")) cambios.clave_deepl = clave;
    if (clave && usa("claude")) cambios.clave_anthropic = clave;
    const token = $("#tg-token").value.trim();
    const chat = $("#tg-chat").value.trim();
    if (token) cambios.alerta_telegram_token = token;
    if (chat) cambios.alerta_telegram_chat = chat;
    try {
      const r = await api("/api/configuracion", cambios);
      avisarEnHoja(r.motor_listo
        ? "Guardado. El traductor quedó listo."
        : `Guardado, pero el traductor todavía no funciona: ${r.motor_motivo}`,
        r.motor_listo ? "bueno" : "malo");
      await cargarEstado();
    } catch (err) {
      avisarEnHoja(`No se pudo guardar: ${err.message}`, "malo");
    }
  }

  // ------------------------------------------------------------- tareas
  let vigilante = null;

  function dibujarTarea() {
    const t = E.tarea;
    const caja = $("#tarea");
    if (!t || t.estado !== "corriendo") { caja.innerHTML = ""; return; }
    const progreso = t.total ? ` ${t.hechos}/${t.total}` : "";
    caja.innerHTML = `<div class="tarea" role="status">
      <span class="rayita"><i></i></span>
      <span><b>${esc(nombreTarea(t.nombre))}</b>
      <small>${esc(t.mensaje || "")}${progreso}</small></span></div>`;
  }

  function nombreTarea(nombre) {
    if (!nombre) return "Trabajando";
    if (nombre === "actualizar") return "Buscando discursos nuevos";
    if (nombre === "bajar") return "Bajando el archivo";
    if (nombre === "traducir-lote") return "Traduciendo";
    if (nombre.startsWith("traducir")) return "Traduciendo al español";
    return nombre;
  }

  function vigilarTarea(alTerminar) {
    if (vigilante) clearInterval(vigilante);
    vigilante = setInterval(async () => {
      try {
        const t = await api("/api/tarea");
        E.tarea = t;
        dibujarTarea();
        if (t.estado !== "corriendo") {
          clearInterval(vigilante);
          vigilante = null;
          if (alTerminar) alTerminar(t);
        }
      } catch (err) {
        clearInterval(vigilante);
        vigilante = null;
      }
    }, 1200);
  }

  async function lanzar(ruta, datos, alTerminar) {
    try {
      await api(ruta, datos || {});
      E.tarea = { estado: "corriendo", nombre: ruta.split("/").pop(), mensaje: "" };
      dibujarTarea();
      vigilarTarea(alTerminar);
    } catch (err) {
      alert(err.message);
    }
  }

  // -------------------------------------------------------------- cargar
  async function cargarEstado() {
    E.estadoArchivo = await Fuente.estado();
    const t = await Fuente.temas();
    E.temas = t.temas.filter((x) => x.cantidad > 0 || !E.estadoArchivo.total);
    E.temasPorId = {};
    t.temas.forEach((x) => { E.temasPorId[x.id] = x; });
    E.facetas = await Fuente.facetas();
    dibujarRiel();
    dibujarCabeza();
  }

  async function cargarLista() {
    E.cargando = true;
    E.error = null;
    dibujarLista();
    try {
      E.lista = await Fuente.buscar(E.filtros);
    } catch (err) {
      E.error = err.message;
    }
    E.cargando = false;
    dibujarLista();
    dibujarCabeza();
  }

  async function cargarDiscurso(id) {
    E.discurso = null;
    dibujarLectura();
    try {
      const d = await Fuente.uno(id);
      d._idioma = (d.bloques_es && d.bloques_es.length) ? "es" : "en";
      E.discurso = d;
    } catch (err) {
      E.error = err.message;
      principal.innerHTML = panelError(err.message);
      return;
    }
    dibujarLectura();
    cargarEstado().catch(() => {});
  }

  /** Cómo se ve el buscador según si hay algo escrito.
   *
   *  Dos cosas al mismo tiempo: aparece la cruz para limpiar y se van las
   *  pistas de abajo. Las pistas son para el que todavía no escribió nada;
   *  una vez que escribe, estorban y le comen lugar a los resultados.
   */
  function marcarBuscador() {
    const hay = !!$("#q").value;
    $("#limpiar").hidden = !hay;
    const ayuda = $("#ayuda-busqueda");
    if (ayuda) ayuda.hidden = hay;
  }

  // ------------------------------------------------------------- eventos
  let temporizador = null;
  $("#q").addEventListener("input", (ev) => {
    E.filtros.q = ev.target.value;
    E.filtros.pagina = 1;
    marcarBuscador();
    clearTimeout(temporizador);
    temporizador = setTimeout(() => {
      if (rutaActual().vista !== "lista") irA("/");
      cargarLista();
    }, 200);
  });

  $("#limpiar").addEventListener("click", () => {
    $("#q").value = "";
    E.filtros.q = "";
    marcarBuscador();
    cargarLista();
    $("#q").focus();
  });

  for (const [id, campo] of [["solo-traducidos", "traducidos"]]) {
    $("#" + id).addEventListener("click", (ev) => {
      E.filtros[campo] = !E.filtros[campo];
      E.filtros.pagina = 1;
      ev.currentTarget.setAttribute("aria-pressed", String(E.filtros[campo]));
      if (rutaActual().vista !== "lista") irA("/");
      cargarLista();
    });
  }

  $("#abrir-riel").addEventListener("click", (ev) => {
    const riel = $("#riel");
    const abierto = riel.dataset.abierto === "1";
    riel.dataset.abierto = abierto ? "0" : "1";
    ev.currentTarget.setAttribute("aria-expanded", String(!abierto));
  });

  $("#ver-nuevos").addEventListener("click", () => {
    E.filtros.nuevos = !E.filtros.nuevos;
    E.filtros.pagina = 1;
    if (rutaActual().vista !== "lista") irA("/");
    cargarLista();
  });

  $("#actualizar").addEventListener("click", () => {
    lanzar("/api/actualizar", {}, async (t) => {
      await cargarEstado();
      await cargarLista();
      const r = t.resultado || {};
      if (t.estado === "error") {
        abrirHoja("No se pudo actualizar", esc(t.error || ""), "");
      } else if (!r.nuevos) {
        avisarArriba("Sin novedades: no hay discursos nuevos.");
      } else {
        avisarArriba(`${r.nuevos} discurso(s) nuevo(s).`);
      }
    });
  });

  $("#ajustes").addEventListener("click", hojaAjustes);

  function avisarArriba(mensaje) {
    const caja = $("#tarea");
    caja.innerHTML = `<div class="tarea" role="status"><span>${esc(mensaje)}</span>
      <button class="boton boton-chico" type="button" data-accion="cerrar-aviso"
        style="margin-left:auto">Listo</button></div>`;
    setTimeout(() => {
      if ($("#tarea .tarea")) caja.innerHTML = "";
    }, 6000);
  }

  document.addEventListener("click", async (ev) => {
    const alterna = ev.target.closest("#ver-entrada");
    if (alterna) {
      const antes = alterna.getAttribute("aria-pressed") === "true";
      alterna.setAttribute("aria-pressed", String(!antes));
      return;
    }
    const riel = ev.target.closest("[data-tema],[data-tipo],[data-anio]");
    if (riel) {
      if (riel.dataset.tema !== undefined) {
        E.filtros.tema = E.filtros.tema === riel.dataset.tema ? "" : riel.dataset.tema;
      }
      if (riel.dataset.tipo !== undefined) {
        E.filtros.tipo = E.filtros.tipo === riel.dataset.tipo ? "" : riel.dataset.tipo;
      }
      if (riel.dataset.anio !== undefined) {
        E.filtros.anio = E.filtros.anio === riel.dataset.anio ? "" : riel.dataset.anio;
      }
      E.filtros.pagina = 1;
      dibujarRiel();
      if (rutaActual().vista !== "lista") irA("/");
      else cargarLista();
      return;
    }

    const ficha = ev.target.closest(".ficha");
    if (ficha) { irA(`/d/${ficha.dataset.id}`); return; }

    const vecino = ev.target.closest("[data-ir]");
    if (vecino) { irA(`/d/${vecino.dataset.ir}`); return; }

    const pagina = ev.target.closest("[data-pagina]");
    if (pagina && !pagina.disabled) {
      E.filtros.pagina = Number(pagina.dataset.pagina);
      cargarLista();
      window.scrollTo(0, 0);
      return;
    }

    if (ev.target.closest("[data-fondo]") === ev.target) { cerrarHoja(); return; }

    const boton = ev.target.closest("[data-accion]");
    if (!boton) return;
    const accion = boton.dataset.accion;

    if (accion === "cerrar-hoja") cerrarHoja();
    else if (accion === "abrir-ajustes") {
      // Si vino del convite, que caiga parado en el campo de la clave:
      // el trámite es uno solo y no tiene que buscarlo en la pantalla.
      const desdeConvite = !!boton.closest(".convite");
      hojaAjustes().then(() => {
        if (!desdeConvite) return;
        const campo = $("#clave");
        if (!campo) return;
        // La hoja mueve el foco a su primer control al abrirse, así que
        // esto va después, en el turno siguiente.
        setTimeout(() => {
          campo.scrollIntoView({ block: "center" });
          campo.focus();
        }, 0);
      });
    }
    else if (accion === "convite-mas-tarde") {
      conviteCallado = true;
      dibujarConviteTraductor();
    }
    else if (accion === "cerrar-aviso") $("#tarea").innerHTML = "";
    else if (accion === "volver") { history.length > 1 ? history.back() : irA("/"); }
    else if (accion === "reintentar") { E.error = null; cargarLista(); }
    else if (accion === "limpiar-filtros") {
      E.filtros = Object.assign(E.filtros, { q: "", tema: "", anio: "", tipo: "",
        nuevos: false, pagina: 1 });
      $("#q").value = "";
      marcarBuscador();
      dibujarRiel();
      cargarLista();
    } else if (accion === "bajar-todo") {
      lanzar("/api/bajar", { tipos: true }, async () => {
        await cargarEstado(); await cargarLista();
      });
    } else if (accion === "bajar-ultimos") {
      lanzar("/api/bajar", { hasta: 10 }, async () => {
        await cargarEstado(); await cargarLista();
      });
    } else if (accion === "traducir") {
      lanzar(`/api/traducir/${E.discurso.id}`, {}, async (t) => {
        if (t.estado === "error") {
          abrirHoja("No se pudo traducir", esc(t.error || ""),
            `<div class="panel-acciones">
              <button class="boton" type="button" data-accion="abrir-ajustes">
                Revisar los ajustes</button></div>`);
          return;
        }
        await cargarDiscurso(E.discurso.id);
      });
    } else if (accion === "rehacer-traduccion") {
      lanzar(`/api/traducir/${E.discurso.id}`, { forzar: true }, async (t) => {
        if (t.estado === "error") {
          abrirHoja("No se pudo rehacer", esc(t.error || ""), "");
          return;
        }
        pdfActual = null;
        await cargarDiscurso(E.discurso.id);
      });
    } else if (accion === "abrir-ajustes") { cerrarHoja(); hojaAjustes(); }
    else if (accion === "cambiar-idioma") {
      E.discurso._idioma = E.discurso._idioma === "es" ? "en" : "es";
      pdfActual = null;
      dibujarLectura();
    } else if (accion === "ver-pdf") verPDF();
    else if (accion === "compartir") compartir();
    else if (accion === "descargar-pdf") descargarPDF();
    else if (accion === "copiar-texto") copiarTexto();
    else if (accion === "abrir-con-pdf") descargarPDF();
    else if (accion === "guardar-ajustes") guardarAjustes();
    else if (accion === "probar-alerta") {
      try {
        const r = await api("/api/probar-alerta", {});
        const bien = r.escritorio ? r.escritorio.ok : false;
        avisarEnHoja(bien
          ? "Listo: te mandé un aviso de prueba."
          : `No se pudo mostrar el aviso: ${(r.escritorio || {}).detalle || ""}`,
          bien ? "bueno" : "malo");
      } catch (err) {
        avisarEnHoja(`No se pudo probar: ${err.message}`, "malo");
      }
    }
  });

  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") {
      // Cierra lo de más adelante primero: la hoja, el riel del teléfono
      // y, si no hay nada abierto, sale del discurso.
      if ($(".hoja")) { cerrarHoja(); return; }
      const riel = $("#riel");
      if (riel && riel.dataset.abierto === "1") { riel.dataset.abierto = "0"; return; }
      if (rutaActual().vista === "lectura") {
        if (history.length > 1) history.back(); else irA("/");
      }
      return;
    }
    if (ev.key === "/" && document.activeElement !== $("#q")) {
      ev.preventDefault();
      $("#q").focus();
    }
  });

  window.addEventListener("hashchange", enrutar);

  function enrutar() {
    const r = rutaActual();
    cerrarHoja();
    if (r.vista === "lectura") cargarDiscurso(r.id);
    else { dibujarLista(); if (!E.lista) cargarLista(); else dibujarLista(); }
  }

  // ------------------------------------------------------------- arranque
  (async function arrancar() {
    // La portada va PRIMERO, antes de pedir nada. Antes se mostraba recién
    // después de hablar con el servidor local y de bajar el índice, así que
    // en el celular aparecía la página y la portada llegaba tarde, cuando ya
    // no tenía sentido. Puesta acá tapa la espera, que es para lo que sirve.
    const hayPortada = window.Entrada && Entrada.activa()
      && !location.hash.startsWith("#/d/");
    if (hayPortada) Entrada.mostrar();
    try {
      await api("/api/estado");
      E.modo = "local";
    } catch (err) {
      E.modo = "estatico";
      try {
        await Estatica.cargar();
      } catch (err2) {
        if (hayPortada) Entrada.listo();
        principal.innerHTML = panelError(
          "No encuentro el programa local ni un archivo de datos. " +
          "Abrí VERBOSTROIKA.bat.");
        return;
      }
    }
    await cargarEstado();
    enrutar();
    if (rutaActual().vista === "lista") cargarLista();
    // Los datos ya están: la portada puede irse en cuanto cumpla su tiempo.
    if (hayPortada) Entrada.listo();
    if ("serviceWorker" in navigator && location.protocol.startsWith("http")) {
      navigator.serviceWorker.register("sw.js").catch(() => {});
    }
  })();
})();
