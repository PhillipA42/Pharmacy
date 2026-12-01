const buildId = new URL(self.location.href).searchParams.get('build') || 'dev';
const CACHE_NAME = `pharmora-shell-${buildId}`;
const PRECACHE_FILE = 'precache_manifest.json';

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const manifestUrl = new URL(PRECACHE_FILE, self.registration.scope);
    const response = await fetch(manifestUrl, { cache: 'no-store' });
    if (!response.ok) {
      throw new Error('The Flutter web content-hash manifest is missing.');
    }

    const manifest = await response.json();
    const assets = (manifest.entries || []).map(
      (entry) => new URL(entry.url, self.registration.scope).href,
    );
    assets.push(
      new URL('index.html', self.registration.scope).href,
      new URL('manifest.json', self.registration.scope).href,
      new URL('favicon.png', self.registration.scope).href,
      new URL('icons/Icon-192.png', self.registration.scope).href,
      new URL('icons/Icon-512.png', self.registration.scope).href,
    );

    const cache = await caches.open(CACHE_NAME);
    await cache.addAll([...new Set(assets)]);
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const cacheNames = await caches.keys();
    await Promise.all(
      cacheNames
        .filter((name) => name.startsWith('pharmora-shell-') && name !== CACHE_NAME)
        .map((name) => caches.delete(name)),
    );
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  const url = new URL(request.url);

  if (request.method !== 'GET' || url.origin !== self.location.origin) return;
  if (url.pathname.includes('/api/')) return;

  if (request.mode === 'navigate') {
    event.respondWith((async () => {
      try {
        return await fetch(request);
      } catch (_) {
        const cache = await caches.open(CACHE_NAME);
        return (await cache.match(new URL('index.html', self.registration.scope))) || Response.error();
      }
    })());
    return;
  }

  event.respondWith((async () => {
    const cache = await caches.open(CACHE_NAME);
    const cached = await cache.match(request);
    if (cached) return cached;
    return fetch(request);
  })());
});
