/* Service worker mínimo: guarda la cáscara de la app para que abra rápido y
   siga abriendo si se corta internet. Los datos nunca se guardan acá: salen
   del programa local o del archivo de datos. */
const CACHE = "verbostroika-v8";
const CASCARA = [
  "./", "./index.html", "./estilo.css", "./app.js", "./pdf.js", "./intro.js",
  "./manifest.webmanifest",
  "./iconos/marca.svg", "./iconos/sello.svg", "./iconos/icono-192.png",
  "./tipografias/oswald-latin-500-normal.woff2",
  "./tipografias/oswald-latin-700-normal.woff2",
  "./tipografias/russo-one-latin-400-normal.woff2",
  "./tipografias/stalinist-one-latin-400-normal.woff2",
  "./tipografias/stalinist-one-cyrillic-400-normal.woff2",
];

self.addEventListener("install", (ev) => {
  ev.waitUntil(
    caches.open(CACHE).then((c) => c.addAll(CASCARA)).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (ev) => {
  ev.waitUntil(
    caches.keys()
      .then((claves) => Promise.all(
        claves.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

/* Si la copia se publica detrás de un control de acceso (Cloudflare
   Access), cuando la sesión vence el servidor contesta con una redirección
   a la pantalla de ingreso, que vive en otro dominio. Un service worker
   descuidado se come esa redirección y devuelve el HTML guardado: la app
   queda en blanco y el login no aparece nunca. Peor en el teléfono con la
   app instalada, porque no hay barra de direcciones para salir del paso.
   Las dos defensas están abajo y hay que dejarlas donde están. */
const ES_REDIRECCION = (r) =>
  r.type === "opaqueredirect" || (r.status >= 300 && r.status < 400);

self.addEventListener("fetch", (ev) => {
  const url = new URL(ev.request.url);
  if (ev.request.method !== "GET" || url.pathname.startsWith("/api/")) return;

  // 1) El camino que usa Cloudflare para autenticar no se toca nunca.
  if (url.pathname.startsWith("/cdn-cgi/")) return;

  // 2) Al navegar se pide sin seguir redirecciones, para poder reconocerlas:
  //    si viene una, se devuelve tal cual y el navegador va al login.
  const navegando = ev.request.mode === "navigate";

  ev.respondWith(
    fetch(ev.request, navegando ? { redirect: "manual" } : undefined)
      .then((r) => {
        if (navegando && ES_REDIRECCION(r)) return r;
        if (r.ok && url.origin === location.origin) {
          const copia = r.clone();
          caches.open(CACHE).then((c) => c.put(ev.request, copia)).catch(() => {});
        }
        return r;
      })
      .catch(() => caches.match(ev.request).then((r) => r || caches.match("./index.html")))
  );
});
