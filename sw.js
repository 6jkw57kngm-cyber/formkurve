// Formkurve Service Worker: hält die App offline verfügbar.
// Bei Änderungen an den Dateien die Versionsnummer erhöhen.
const CACHE = 'formkurve-v21';
const SHELL = ['./', './index.html', './manifest.webmanifest', './manifest.webmanifest?v=5', './icon-192.png?v=5', './icon-512.png?v=5', './icon-maskable.png?v=5', './apple-touch-icon.png?v=5'];
const LIBS = ['https://cdn.jsdelivr.net/npm/fflate@0.8.2/umd/index.js', 'https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.js', 'https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.css'];
const fromCache = req => caches.open(CACHE).then(c => c.match(req));
const save = (key, r) => { if (r.ok) { const copy = r.clone(); caches.open(CACHE).then(c => c.put(key, copy)); } return r; };

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL.map(u => new Request(u, {cache:'reload'}))).then(() => Promise.all(LIBS.map(u => c.add(u).catch(() => {}))))));
  self.skipWaiting();
});

// Nur eigene alte Versionen löschen: unter derselben Adresse laufen weitere Apps mit eigenem Cache.
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k.startsWith('formkurve-v') && k !== CACHE).map(k => caches.delete(k)))));
  self.clients.claim();
});

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== location.origin && !LIBS.includes(req.url)) return; // Kartenkacheln gehen direkt ans Netz
  // Seite: zuerst Netz (für Updates), bei Netz- oder Serverfehler Cache. Übriges: zuerst Cache.
  if (req.mode === 'navigate') {
    const page = url.pathname.endsWith('/') || url.pathname.endsWith('/index.html');
    e.respondWith(fetch(req).then(async r => (r.ok ? (page ? save('./index.html', r) : r) : (page && await fromCache('./index.html')) || r))
      .catch(() => fromCache('./index.html')));
    return;
  }
  e.respondWith(fromCache(req).then(hit => hit || fetch(req).then(r => save(req, r))));
});

// Erinnerung am Wochenende. Die Mitteilung kommt ohne Inhalt an, der Text entsteht hier.
self.addEventListener('push', e => {
  e.waitUntil((async () => {
    const d = new Date(), wd = d.getDay(), back = {5:0, 6:1, 0:2}[wd];
    let t = ['Formkurve', 'Mitteilungen funktionieren. Die Erinnerung kommt am Freitag, Samstag und Sonntag.'];
    if (back !== undefined) {
      const f = new Date(d.getFullYear(), d.getMonth(), d.getDate() - back), fri = [f.getFullYear(), f.getMonth() + 1, f.getDate()].map(n => String(n).padStart(2, '0')).join('-');
      const last = await caches.open('formkurve-stand').then(c => c.match('./letztes-training')).then(r => r ? r.text() : '').catch(() => '');
      t = last >= fri ? ['Gut gemacht', 'Dein Wochenendtraining ist erfasst.']   // iOS verlangt zu jeder Zustellung eine sichtbare Mitteilung
        : {5:['Das Wochenende steht an', 'Plane dein Training für Freitag, Samstag oder Sonntag.'], 6:['Zeit für dein Training', 'Noch nicht trainiert? Empfehlung und Route findest du in der App.'], 0:['Wochenendtraining', 'Falls du seit Freitag noch nicht trainiert hast: Heute passt es noch.']}[wd];
    }
    await self.registration.showNotification(t[0], {body:t[1], icon:'icon-192.png?v=5', badge:'icon-192.png?v=5', tag:'training'});
  })());
});
self.addEventListener('notificationclick', e => {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({type:'window', includeUncontrolled:true}).then(c => { const w = c.find(x => x.url.startsWith(self.registration.scope)); return w ? w.focus() : self.clients.openWindow('./'); }));
});
