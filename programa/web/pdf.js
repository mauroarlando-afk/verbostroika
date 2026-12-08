/* VERBOSTROIKA — generador de PDF propio, sin bibliotecas.
 *
 * Escribe un PDF 1.4 con las catorce tipografías estándar, así que el archivo
 * pesa poco y se abre en cualquier lado. Mide el texto con el canvas del
 * navegador usando Arial y Times New Roman, que tienen exactamente los mismos
 * anchos que la Helvetica y la Times del PDF: por eso la justificación cae
 * donde tiene que caer.
 */

const PDF = (() => {
  const A4 = { ancho: 595.28, alto: 841.89 };
  const M = { izq: 56, der: 56, arriba: 60, abajo: 72 };

  const FUENTES = {
    helv:  { pdf: "Helvetica",      css: '400 SZpx Arial, Helvetica, sans-serif' },
    helvB: { pdf: "Helvetica-Bold", css: '700 SZpx Arial, Helvetica, sans-serif' },
    times: { pdf: "Times-Roman",    css: '400 SZpx "Times New Roman", Times, serif' },
    timesB:{ pdf: "Times-Bold",     css: '700 SZpx "Times New Roman", Times, serif' },
    timesI:{ pdf: "Times-Italic",   css: 'italic 400 SZpx "Times New Roman", Times, serif' },
  };
  const CLAVE_FUENTE = { helv: "F1", helvB: "F2", times: "F3", timesB: "F4", timesI: "F5" };

  // --- medición -----------------------------------------------------------
  let lienzo = null;
  function medir(texto, fuente, tam, tz) {
    if (!lienzo) lienzo = document.createElement("canvas").getContext("2d");
    lienzo.font = FUENTES[fuente].css.replace("SZ", String(tam));
    return lienzo.measureText(texto).width * ((tz || 100) / 100);
  }

  // --- codificación WinAnsi ----------------------------------------------
  const ESPECIALES = {
    "€": 128, "‚": 130, "ƒ": 131, "„": 132, "…": 133,
    "†": 134, "‡": 135, "ˆ": 136, "‰": 137, "Š": 138,
    "‹": 139, "Œ": 140, "Ž": 142, "‘": 145, "’": 146,
    "“": 147, "”": 148, "•": 149, "–": 150, "—": 151,
    "˜": 152, "™": 153, "š": 154, "›": 155, "œ": 156,
    "ž": 158, "Ÿ": 159,
  };
  const REEMPLAZOS = {
    "⟨": "<", "⟩": ">", "‹": "<", "›": ">",
    "−": "-", "‑": "-", "­": "", "​": "", "﻿": "",
    "′": "'", "″": '"', "≠": "!=", "≈": "~",
  };

  function aWinAnsi(texto) {
    let salida = "";
    for (const ch of String(texto == null ? "" : texto)) {
      if (REEMPLAZOS[ch] !== undefined) { salida += REEMPLAZOS[ch]; continue; }
      const c = ch.codePointAt(0);
      if (c === 10 || c === 13) { salida += " "; continue; }
      if (c >= 32 && c <= 126) { salida += ch; continue; }
      if (ESPECIALES[ch] !== undefined) {
        salida += String.fromCharCode(ESPECIALES[ch]); continue;
      }
      if (c >= 160 && c <= 255) { salida += String.fromCharCode(c); continue; }
      salida += "?";
    }
    return salida;
  }

  function literal(texto) {
    let s = "";
    for (const ch of aWinAnsi(texto)) {
      const c = ch.charCodeAt(0);
      if (ch === "(" || ch === ")" || ch === "\\") s += "\\" + ch;
      else if (c < 32 || c > 126) s += "\\" + c.toString(8).padStart(3, "0");
      else s += ch;
    }
    return s;
  }

  // --- color --------------------------------------------------------------
  function rgb(hex) {
    const h = String(hex || "#D52B1E").replace("#", "");
    const n = parseInt(h.length === 3 ? h.split("").map((x) => x + x).join("") : h, 16);
    return [((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255];
  }
  const relleno = (hex) => rgb(hex).map((v) => v.toFixed(3)).join(" ") + " rg";
  const trazo = (hex) => rgb(hex).map((v) => v.toFixed(3)).join(" ") + " RG";

  const ROJO = "#D52B1E";   // el rojo de la bandera rusa
  const AZUL = "#0039A6";   // el azul de la bandera rusa
  const NEGRO = "#111111";
  const GRIS = "#5E6577";

  // --- documento ----------------------------------------------------------
  class Documento {
    constructor() {
      this.paginas = [];
      this.op = [];
      this.y = 0;
      this.pie = null;
      this.encabezado = null;
    }
    nuevaPagina(conAdornos = true) {
      if (this.op.length) this.paginas.push(this.op.join("\n"));
      this.op = [];
      this.y = A4.alto - M.arriba;
      if (conAdornos) {
        if (this.encabezado) this.encabezado(this);
        if (this.pie) this.pie(this, this.paginas.length + 1);
      }
      return this;
    }
    cerrar() {
      if (this.op.length) this.paginas.push(this.op.join("\n"));
      this.op = [];
    }
    espacio(alto) {
      if (this.y - alto < M.abajo) { this.nuevaPagina(); return true; }
      return false;
    }
    // texto en una línea, sin cortar
    linea(texto, { fuente = "times", tam = 10.5, color = NEGRO, x = M.izq,
                   tz = 100, tw = 0, alineacion = "izq" } = {}) {
      const ancho = medir(texto, fuente, tam, tz) + tw * (texto.split(" ").length - 1);
      let px = x;
      if (alineacion === "centro") px = (A4.ancho - ancho) / 2;
      if (alineacion === "der") px = A4.ancho - M.der - ancho;
      this.op.push(
        "BT", relleno(color), `/${CLAVE_FUENTE[fuente]} ${tam} Tf`,
        tz !== 100 ? `${tz} Tz` : "", tw ? `${tw.toFixed(3)} Tw` : "",
        `1 0 0 1 ${px.toFixed(2)} ${this.y.toFixed(2)} Tm`,
        `(${literal(texto)}) Tj`,
        tw ? "0 Tw" : "", tz !== 100 ? "100 Tz" : "", "ET"
      );
      return ancho;
    }
    rect(x, y, an, al, color) {
      this.op.push(relleno(color), `${x.toFixed(2)} ${y.toFixed(2)} ` +
        `${an.toFixed(2)} ${al.toFixed(2)} re f`);
    }
    poligono(puntos, color) {
      const [p0, ...resto] = puntos;
      this.op.push(relleno(color), `${p0[0].toFixed(2)} ${p0[1].toFixed(2)} m`);
      resto.forEach((p) => this.op.push(`${p[0].toFixed(2)} ${p[1].toFixed(2)} l`));
      this.op.push("h f");
    }
    regla(y, grosor, color, x0 = M.izq, x1 = A4.ancho - M.der) {
      this.op.push(trazo(color), `${grosor} w`,
        `${x0.toFixed(2)} ${y.toFixed(2)} m ${x1.toFixed(2)} ${y.toFixed(2)} l S`);
    }
  }

  // --- partido de líneas ---------------------------------------------------
  function envolver(texto, fuente, tam, ancho, tz) {
    const palabras = String(texto || "").split(/\s+/).filter(Boolean);
    const lineas = [];
    let actual = [];
    for (const palabra of palabras) {
      const prueba = actual.concat(palabra).join(" ");
      if (actual.length && medir(prueba, fuente, tam, tz) > ancho) {
        lineas.push(actual);
        actual = [palabra];
      } else {
        actual.push(palabra);
      }
    }
    if (actual.length) lineas.push(actual);
    return lineas;
  }

  function parrafo(doc, texto, opciones = {}) {
    const {
      fuente = "times", tam = 10.5, interlinea = 14.6, color = NEGRO,
      sangria = 0, justificado = true, espacioDespues = 7, tz = 100,
    } = opciones;
    const x = M.izq + sangria;
    const ancho = A4.ancho - M.izq - M.der - sangria;
    const lineas = envolver(texto, fuente, tam, ancho, tz);
    lineas.forEach((palabras, i) => {
      doc.espacio(interlinea);
      const ultima = i === lineas.length - 1;
      const textoLinea = palabras.join(" ");
      let tw = 0;
      if (justificado && !ultima && palabras.length > 1) {
        const sobra = ancho - medir(textoLinea, fuente, tam, tz);
        tw = sobra / (palabras.length - 1);
        if (tw > 3.4 || tw < 0) tw = 0; // antes un río de espacios, mejor ragged
      }
      doc.linea(textoLinea, { fuente, tam, color, x, tz, tw });
      doc.y -= interlinea;
    });
    doc.y -= espacioDespues;
  }

  // --- la marca (las comillas angulares) ----------------------------------
  // Antes acá se dibujaba una hoz y un martillo. Se sacaron. Lo que queda
  // son las comillas angulares, que en ruso se escriben igual que en
  // castellano: dicen lo único que hace el programa, que es citar.
  // La matrioska con otra adentro: la misma marca del ícono y del sello.
  // El contorno está en una caja de 100x100 y se dibuja con las mismas
  // curvas que el SVG, para que las dos versiones no se separen nunca.
  const CONTORNO = [
    [50, 14],
    [[57, 14], [62, 20], [62, 28]],
    [[62, 32], [60, 36], [58, 38]],
    [[71, 44], [78, 57], [78, 69]],
    [[78, 80], [65, 87], [50, 87]],
    [[35, 87], [22, 80], [22, 69]],
    [[22, 57], [29, 44], [42, 38]],
    [[40, 36], [38, 32], [38, 28]],
    [[38, 20], [43, 14], [50, 14]],
  ];

  function contorno(ops, P, escala, centro) {
    // escala 1 es la de afuera; la de adentro se achica alrededor de `centro`
    const T = (x, y) => P(50 + (x - 50) * escala, centro + (y - centro) * escala);
    const [ini, ...curvas] = CONTORNO;
    const p0 = T(ini[0], ini[1]);
    ops.push(`${p0[0].toFixed(2)} ${p0[1].toFixed(2)} m`);
    for (const [a, b, c] of curvas) {
      const pa = T(a[0], a[1]), pb = T(b[0], b[1]), pc = T(c[0], c[1]);
      ops.push(`${pa[0].toFixed(2)} ${pa[1].toFixed(2)} ` +
               `${pb[0].toFixed(2)} ${pb[1].toFixed(2)} ` +
               `${pc[0].toFixed(2)} ${pc[1].toFixed(2)} c`);
    }
    ops.push("h");
  }

  function marca(doc, x0, y0, tam, color = AZUL, colorAdentro = "#F2F2F2") {
    const s = tam / 100;
    const P = (x, y) => [x0 + x * s, y0 + (100 - y) * s];
    const ESCALA = 0.62, CENTRO = 58;

    const afuera = [relleno(color)];
    contorno(afuera, P, 1, 50);
    afuera.push("f");
    doc.op.push(afuera.join("\n"));

    const adentro = [relleno(colorAdentro)];
    contorno(adentro, P, ESCALA, CENTRO);
    adentro.push("f");
    doc.op.push(adentro.join("\n"));

    // el cinto rojo de la matrioska de adentro
    const T = (x, y) => P(50 + (x - 50) * ESCALA, CENTRO + (y - CENTRO) * ESCALA);
    const a = T(31, 68), b = T(69, 59);
    doc.op.push([relleno(ROJO),
                 `${a[0].toFixed(2)} ${a[1].toFixed(2)} ` +
                 `${(b[0] - a[0]).toFixed(2)} ${(b[1] - a[1]).toFixed(2)} re f`
                ].join("\n"));
  }

  // sello circular: el mismo emblema de la app, estampado en la tapa
  function sello(doc, cx, cy, radio) {
    const ops = [relleno(AZUL)];
    const k = 0.5523 * radio;
    ops.push(`${(cx - radio).toFixed(2)} ${cy.toFixed(2)} m`);
    ops.push(`${(cx - radio).toFixed(2)} ${(cy + k).toFixed(2)} ` +
             `${(cx - k).toFixed(2)} ${(cy + radio).toFixed(2)} ` +
             `${cx.toFixed(2)} ${(cy + radio).toFixed(2)} c`);
    ops.push(`${(cx + k).toFixed(2)} ${(cy + radio).toFixed(2)} ` +
             `${(cx + radio).toFixed(2)} ${(cy + k).toFixed(2)} ` +
             `${(cx + radio).toFixed(2)} ${cy.toFixed(2)} c`);
    ops.push(`${(cx + radio).toFixed(2)} ${(cy - k).toFixed(2)} ` +
             `${(cx + k).toFixed(2)} ${(cy - radio).toFixed(2)} ` +
             `${cx.toFixed(2)} ${(cy - radio).toFixed(2)} c`);
    ops.push(`${(cx - k).toFixed(2)} ${(cy - radio).toFixed(2)} ` +
             `${(cx - radio).toFixed(2)} ${(cy - k).toFixed(2)} ` +
             `${(cx - radio).toFixed(2)} ${cy.toFixed(2)} c h f`);
    doc.op.push(ops.join("\n"));
    const tam = radio * 1.30;
    marca(doc, cx - tam / 2, cy - tam * 0.5, tam, "#FFFFFF", AZUL);
  }

  // --- armado del archivo --------------------------------------------------
  function serializar(doc, titulo) {
    const objetos = [];
    const agregar = (cuerpo) => { objetos.push(cuerpo); return objetos.length; };

    const idFuentes = {};
    for (const [clave, f] of Object.entries(FUENTES)) {
      idFuentes[CLAVE_FUENTE[clave]] = agregar(
        `<< /Type /Font /Subtype /Type1 /BaseFont /${f.pdf} ` +
        `/Encoding /WinAnsiEncoding >>`
      );
    }
    const recursos =
      "<< /Font << " +
      Object.entries(idFuentes).map(([k, id]) => `/${k} ${id} 0 R`).join(" ") +
      " >> >>";

    const idPaginas = objetos.length + 1 + doc.paginas.length * 2 + 1;
    const idsPagina = [];
    for (const contenido of doc.paginas) {
      const idContenido = agregar(
        `<< /Length ${new TextEncoder().encode(contenido).length} >>\nstream\n` +
        contenido + "\nendstream"
      );
      idsPagina.push(agregar(
        `<< /Type /Page /Parent ${idPaginas} 0 R ` +
        `/MediaBox [0 0 ${A4.ancho} ${A4.alto}] /Resources ${recursos} ` +
        `/Contents ${idContenido} 0 R >>`
      ));
    }
    const idArbol = agregar(
      `<< /Type /Pages /Count ${idsPagina.length} /Kids [` +
      idsPagina.map((id) => `${id} 0 R`).join(" ") + "] >>"
    );
    const idInfo = agregar(
      `<< /Title (${literal(titulo)}) /Producer (VERBOSTROIKA) ` +
      `/Creator (VERBOSTROIKA) >>`
    );
    const idCatalogo = agregar(`<< /Type /Catalog /Pages ${idArbol} 0 R >>`);

    let salida = "%PDF-1.4\n%\xE2\xE3\xCF\xD3\n";
    const posiciones = [0];
    objetos.forEach((cuerpo, i) => {
      posiciones.push(salida.length);
      salida += `${i + 1} 0 obj\n${cuerpo}\nendobj\n`;
    });
    const inicioXref = salida.length;
    salida += `xref\n0 ${objetos.length + 1}\n0000000000 65535 f \n`;
    for (let i = 1; i <= objetos.length; i++) {
      salida += String(posiciones[i]).padStart(10, "0") + " 00000 n \n";
    }
    salida += `trailer\n<< /Size ${objetos.length + 1} /Root ${idCatalogo} 0 R ` +
      `/Info ${idInfo} 0 R >>\nstartxref\n${inicioXref}\n%%EOF`;

    const bytes = new Uint8Array(salida.length);
    for (let i = 0; i < salida.length; i++) bytes[i] = salida.charCodeAt(i) & 0xff;
    return new Blob([bytes], { type: "application/pdf" });
  }

  // --- el documento de un discurso ----------------------------------------
  function construir(d, opciones = {}) {
    const {
      idioma = "es",
      temas = [],
      atribucion = "Fuente: Sitio oficial del Presidente de Rusia (kremlin.ru)",
      notaTraduccion = "",
    } = opciones;

    const bloques = (idioma === "es" && d.bloques_es && d.bloques_es.length)
      ? d.bloques_es : d.bloques;
    const titulo = (idioma === "es" ? d.titulo_es : null) || d.titulo_en;
    const tituloCorto = titulo.length > 72 ? titulo.slice(0, 70) + "…" : titulo;

    const doc = new Documento();
    doc.pie = (dd, numero) => {
      dd.regla(M.abajo - 16, 0.6, "#C9C4BA");
      const guardarY = dd.y;
      dd.y = M.abajo - 30;
      dd.linea(atribucion, { fuente: "helv", tam: 7.2, color: GRIS });
      dd.y = M.abajo - 40;
      dd.linea(d.url || "", { fuente: "helv", tam: 7.2, color: GRIS });
      dd.y = M.abajo - 30;
      dd.linea(String(numero), { fuente: "helvB", tam: 9, color: NEGRO,
                                 alineacion: "der" });
      dd.y = guardarY;
    };

    // ---------------- tapa
    doc.nuevaPagina(false);
    const H = A4.alto, W = A4.ancho;
    doc.poligono([[0, H - 150], [W, H - 232], [W, H - 196], [0, H - 114]], AZUL);
    doc.rect(0, H - 114, W, 5, NEGRO);
    sello(doc, M.izq + 31, H - 88, 31);
    doc.y = H - 78;
    doc.linea("VERBOSTROIKA", { fuente: "helvB", tam: 15, color: NEGRO,
                                x: M.izq + 76, tz: 72 });
    doc.y = H - 92;
    doc.linea("ARCHIVO DE DISCURSOS DE VLAD\u00CDMIR PUTIN",
      { fuente: "helv", tam: 7.6, color: GRIS, x: M.izq + 76, tz: 88 });

    doc.y = H - 268;
    const fecha = formatearFecha(d.fecha);
    doc.linea(fecha.toUpperCase(), { fuente: "helvB", tam: 11, color: ROJO, tz: 86 });
    doc.y -= 40;

    let tamTitulo = 34;
    let lineasTitulo = envolver(titulo.toUpperCase(), "helvB", tamTitulo,
                                W - M.izq - M.der, 74);
    while (lineasTitulo.length > 6 && tamTitulo > 19) {
      tamTitulo -= 2;
      lineasTitulo = envolver(titulo.toUpperCase(), "helvB", tamTitulo,
                              W - M.izq - M.der, 74);
    }
    for (const palabras of lineasTitulo) {
      doc.linea(palabras.join(" "), { fuente: "helvB", tam: tamTitulo,
                                      color: NEGRO, tz: 74 });
      doc.y -= tamTitulo * 1.07;
    }

    doc.y -= 16;
    doc.regla(doc.y, 3, NEGRO);
    doc.y -= 26;

    const ficha = [
      ["ORADOR", d.orador || "Vladímir Putin"],
      ["LUGAR", d.lugar || "No indicado"],
      ["TIPO", d.tipo_nombre || "Transcripción"],
      ["PALABRAS", String(d.palabras || 0)],
    ];
    let columna = M.izq;
    const anchoColumna = (W - M.izq - M.der) / 2;
    const yFicha = doc.y;
    ficha.forEach((par, i) => {
      const fila = Math.floor(i / 2);
      columna = M.izq + (i % 2) * anchoColumna;
      doc.y = yFicha - fila * 34;
      doc.linea(par[0], { fuente: "helvB", tam: 7.4, color: GRIS, x: columna, tz: 90 });
      doc.y -= 12;
      doc.linea(par[1], { fuente: "times", tam: 12, color: NEGRO, x: columna });
    });
    doc.y = yFicha - 34 * Math.ceil(ficha.length / 2) - 16;

    if (temas.length) {
      doc.linea("TEMAS", { fuente: "helvB", tam: 7.4, color: GRIS, tz: 90 });
      doc.y -= 16;
      let x = M.izq;
      for (const t of temas) {
        const etiqueta = t.nombre || t.id;
        const ancho = medir(etiqueta, "times", 11) + 18;
        if (x + ancho > W - M.der) { x = M.izq; doc.y -= 20; }
        doc.rect(x, doc.y - 1, 9, 9, t.color || ROJO);
        doc.linea(etiqueta, { fuente: "times", tam: 11, color: NEGRO, x: x + 14 });
        x += ancho + 10;
      }
      doc.y -= 28;
    }

    const copete = primerasLineas(bloques, 420);
    if (copete && doc.y > M.abajo + 150) {
      doc.regla(doc.y + 10, 1, "#C9C4BA");
      doc.y -= 18;
      parrafo(doc, copete, { fuente: "timesI", tam: 12.5, interlinea: 17.5,
                             color: "#3A3732", justificado: false,
                             espacioDespues: 0 });
    }

    doc.y = M.abajo + 44;
    doc.regla(doc.y + 14, 1, "#C9C4BA");
    doc.linea(atribucion, { fuente: "helv", tam: 8, color: GRIS });
    doc.y -= 11;
    doc.linea(d.url || "", { fuente: "helv", tam: 8, color: GRIS });
    if (notaTraduccion) {
      doc.y -= 11;
      doc.linea(notaTraduccion, { fuente: "helv", tam: 8, color: GRIS });
    }

    // ---------------- cuerpo
    doc.encabezado = (dd) => {
      dd.regla(A4.alto - M.arriba + 22, 0.6, "#C9C4BA");
      const guardar = dd.y;
      dd.y = A4.alto - M.arriba + 30;
      dd.linea(tituloCorto, { fuente: "helv", tam: 7.4, color: GRIS, tz: 92 });
      dd.y = A4.alto - M.arriba + 30;
      dd.linea(fecha, { fuente: "helv", tam: 7.4, color: GRIS, alineacion: "der" });
      dd.y = guardar;
    };
    doc.nuevaPagina();

    let oradorPrevio = null;
    for (const b of bloques) {
      if (b.clase === "corte") {
        doc.espacio(24);
        doc.y -= 6;
        doc.linea("[…]", { fuente: "times", tam: 11, color: GRIS,
                           alineacion: "centro" });
        doc.y -= 18;
        oradorPrevio = null;
        continue;
      }
      if (b.inicio && b.orador && b.orador !== oradorPrevio) {
        doc.espacio(40);
        doc.y -= 10;
        const esPutin = /putin/i.test(b.orador);
        doc.linea(b.orador.toUpperCase(), {
          fuente: "helvB", tam: 9, tz: 88,
          color: esPutin ? ROJO : "#4A4740",
        });
        doc.y -= 15;
        oradorPrevio = b.orador;
      } else if (b.orador && b.orador !== oradorPrevio && b.clase === "pregunta") {
        oradorPrevio = b.orador;
      }
      const esPregunta = b.clase === "pregunta";
      parrafo(doc, b.texto, {
        fuente: esPregunta ? "timesI" : (b.clase === "cita" ? "timesI" : "times"),
        tam: 10.6,
        interlinea: 14.8,
        color: esPregunta ? "#44413B" : NEGRO,
        sangria: esPregunta || b.clase === "cita" ? 22 : 0,
        justificado: !esPregunta,
      });
    }

    doc.cerrar();
    return serializar(doc, titulo);
  }

  function primerasLineas(bloques, tope) {
    const partes = [];
    let total = 0;
    for (const b of bloques) {
      if (b.clase === "corte" || b.clase === "pregunta") continue;
      const t = (b.texto || "").trim();
      if (t.length < 25 && !partes.length) continue;
      partes.push(t);
      total += t.length;
      if (total >= tope) break;
    }
    let salida = partes.join(" ");
    if (salida.length > tope) {
      const corte = salida.lastIndexOf(" ", tope);
      salida = salida.slice(0, corte > tope * 0.6 ? corte : tope).replace(/[ ,;:]+$/, "") + "…";
    }
    return salida;
  }

  const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
                 "agosto", "septiembre", "octubre", "noviembre", "diciembre"];
  function formatearFecha(iso) {
    if (!iso) return "";
    const [a, m, d] = String(iso).split("-");
    if (!d) return iso;
    return `${Number(d)} de ${MESES[Number(m) - 1]} de ${a}`;
  }

  return { construir, formatearFecha, marca, Documento, serializar, medir };
})();

window.PDF = PDF;
