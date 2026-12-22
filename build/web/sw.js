// Page : toujours la version en ligne d'abord, la dernière copie si pas de réseau.
// Images du site : gardées dans le navigateur (cache d'abord).
const C = "esc-v1", MAX = 900;
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil((async () => {
  for (const k of await caches.keys()) if (k !== C && k.startsWith("esc-")) await caches.delete(k);
  await self.clients.claim();
})()));
self.addEventListener("fetch", e => {
  const r = e.request, u = new URL(r.url);
  if (r.method !== "GET" || u.origin !== location.origin || !u.href.startsWith(self.registration.scope)) return;
  if (r.mode === "navigate") {
    if (u.pathname.replace(/index\.html$/, "") !== new URL(self.registration.scope).pathname) return; // les pages légères passent sans cache
    e.respondWith((async () => {
      const c = await caches.open(C);
      try { const a = await fetch(r); if (a.ok) e.waitUntil(c.put("./", a.clone())); return a; }
      catch (x) { return (await c.match("./")) || Response.error(); }
    })());
  } else if (/\/data\//.test(u.pathname)) {
    // données des jeux : l'adresse porte l'empreinte du contenu (?v=). Même empreinte que la copie : pas de téléchargement.
    // La copie n'est marquée avec son empreinte réelle qu'après calcul, un vieux fichier servi par erreur n'est donc jamais pris pour le nouveau.
    e.respondWith((async () => {
      const c = await caches.open(C), k = u.origin + u.pathname, v = u.searchParams.get("v"), m = await c.match(k);
      if (m && v && m.headers.get("x-esc-v") === v) return m;
      try {
        const a = await fetch(r);
        if (a.ok) e.waitUntil((async b => {
          const t = await b.arrayBuffer(), h = [...new Uint8Array(await crypto.subtle.digest("SHA-1", t))].map(x => x.toString(16).padStart(2, "0")).join("").slice(0, 10);
          await c.put(k, new Response(t, { headers: { "content-type": "application/json", "x-esc-v": h } }));
        })(a.clone()));
        return a;
      } catch (x) { return m || Response.error(); }
    })());
  } else if (/\/(img|media)\//.test(u.pathname)) {
    e.respondWith((async () => {
      const c = await caches.open(C), m = await c.match(r);
      if (m) return m;
      const a = await fetch(r);
      if (a.ok) e.waitUntil((async () => { await c.put(r, a.clone()); const k = await c.keys(); if (k.length > MAX) await c.delete(k[1]); })());
      return a;
    })());
  }
});
