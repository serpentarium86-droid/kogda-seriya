/* Сначала всегда сеть, а сохранённая копия только без интернета. Админку не трогаем. */
const C='ks-1',KEEP=/\/(index\.html|data\.json|hide\.json|actions\.js|favicon\.svg|manifest\.webmanifest)?$/;
self.addEventListener('install',()=>self.skipWaiting());
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x!==C).map(x=>caches.delete(x)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{
  const u=new URL(e.request.url),root=new URL('./',self.location).pathname;
  if(e.request.method!=='GET'||u.origin!==location.origin||!KEEP.test(u.pathname)||u.pathname.slice(root.length).includes('/'))return;
  e.respondWith(fetch(e.request).then(r=>{if(r.ok){const c=r.clone();e.waitUntil(caches.open(C).then(x=>x.put(u.pathname,c)))}return r})
    .catch(()=>caches.match(u.pathname).then(r=>r||Response.error())));
});
