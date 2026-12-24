const CACHE='reelzyn-pwa-v9-deepdebug';
const SHELL=['/','/index.html','/manifest.webmanifest','/icons/icon-192.png','/icons/icon-512.png','/icons/apple-touch-icon.png'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(CACHE).then(c=>c.addAll(SHELL)).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))});
self.addEventListener('fetch',e=>{
 const u=new URL(e.request.url);
 // Never intercept ads, APIs, downloads or cross-origin requests.
 if(e.request.method!=='GET'||u.origin!==location.origin||u.pathname.startsWith('/api/'))return;
 if(e.request.mode==='navigate'){
   e.respondWith(fetch(e.request).then(r=>{
     // Only the home page may refresh the offline shell; caching any
     // visited page as /index.html would serve e.g. the QR page as home.
     if(r.ok&&(u.pathname==='/'||u.pathname==='/index.html')){
       const c=r.clone();caches.open(CACHE).then(x=>x.put('/index.html',c));
     }
     return r;
   }).catch(()=>caches.match('/index.html')));
   return;
 }
 if(SHELL.includes(u.pathname)){
   e.respondWith(caches.match(e.request).then(hit=>hit||fetch(e.request).then(r=>{if(r.ok){const c=r.clone();caches.open(CACHE).then(x=>x.put(e.request,c))}return r})));
 }
});
