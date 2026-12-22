/* Service worker de AppGastos: abre sin conexión y guarda copia de lo último que se vio.
 *
 * - Archivos de la app: se precargan al instalar y se sirven de la copia (los nombres llevan hash).
 * - Navegación: primero la red, y sin red la pantalla principal guardada (la app es de una sola página).
 * - Datos (GET /api): primero la red, y sin red la última respuesta. Lo que se escribe nunca pasa por
 *   acá: la app guarda en una cola los movimientos cargados sin conexión.
 * El build reemplaza el texto de BUILD por un identificador nuevo en cada versión, para renovar las copias.
 */
const BUILD = "__BUILD_ID__";
const STATIC_CACHE = `appgastos-static-${BUILD}`;
const API_CACHE = `appgastos-api-${BUILD}`;
const SHELL = ["/", "/manifest.webmanifest", "/favicon.svg", "/icons/icon-192.png", "/icons/icon-512.png"];

self.addEventListener("install", (event) => {
  event.waitUntil(
    (async () => {
      const cache = await caches.open(STATIC_CACHE);
      await cache.addAll(SHELL);
      // Los scripts y estilos con hash salen del index.html que se acaba de guardar.
      const html = await (await cache.match("/")).text();
      const assets = [...new Set(html.match(/\/assets\/[^"'\s)]+/g) ?? [])];
      await cache.addAll(assets);
      await self.skipWaiting();
    })(),
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    (async () => {
      for (const key of await caches.keys()) {
        if (key !== STATIC_CACHE && key !== API_CACHE) await caches.delete(key);
      }
      await self.clients.claim();
    })(),
  );
});

self.addEventListener("message", (event) => {
  // Al cerrar sesión se borran los datos guardados para no dejarlos en el dispositivo.
  if (event.data?.type === "clear-api") event.waitUntil(caches.delete(API_CACHE));
});

async function networkFirst(request, cacheName, fallbackKey) {
  const cache = await caches.open(cacheName);
  try {
    const response = await fetch(request);
    if (response.ok) await cache.put(fallbackKey ?? request, response.clone());
    return response;
  } catch (error) {
    const cached = await cache.match(fallbackKey ?? request);
    if (cached) return cached;
    throw error;
  }
}

async function cacheFirst(request) {
  const cache = await caches.open(STATIC_CACHE);
  const cached = await cache.match(request);
  if (cached) return cached;
  const response = await fetch(request);
  if (response.ok) await cache.put(request, response.clone());
  return response;
}

self.addEventListener("fetch", (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin) return;
  // La documentación de la API la sirve el backend, no es parte de la app.
  if (url.pathname.startsWith("/docs") || url.pathname === "/openapi.json") return;

  if (url.pathname.startsWith("/api/")) {
    // Las descargas (CSV, PDF) y la documentación siempre van a la red.
    if (url.pathname.includes("/export") || url.pathname.endsWith(".pdf")) return;
    event.respondWith(networkFirst(request, API_CACHE));
  } else if (request.mode === "navigate") {
    event.respondWith(networkFirst(request, STATIC_CACHE, "/"));
  } else if (url.pathname.startsWith("/assets/") || url.pathname.startsWith("/icons/") || SHELL.includes(url.pathname)) {
    event.respondWith(cacheFirst(request));
  }
});
