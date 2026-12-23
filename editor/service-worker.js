// The build fills in the version and the complete list of static files.
const assets = __ASSETS__;
const prefix = 'aw2-editor:' + self.registration.scope + ':';
const version = prefix + '__REVISION__';

self.addEventListener('install', event => {
  // Install atomically, including the Python runtime and the player, before
  // reporting offline readiness. An open editor keeps its existing version.
  event.waitUntil(caches.open(version).then(cache =>
    cache.addAll(assets.map(path => new Request(path, {cache: 'reload'})))
  ));
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    for (const name of await caches.keys()) {
      if (name.startsWith(prefix) && name !== version) await caches.delete(name);
    }
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', event => {
  const {request} = event;
  if (request.method !== 'GET' || !request.url.startsWith(self.registration.scope)) return;

  const url = new URL(request.url);
  url.search = '';
  const key = url.href === self.registration.scope ? 'index.html' : url.href;
  event.respondWith((async () => {
    const cache = await caches.open(version);
    return await cache.match(key) || fetch(request);
  })());
});
