// Cache ONLY a public, static offline notice. Never cache API, accounts,
// reports, session tokens, or queue financial writes.
const CACHE='warimara-offline-v1'
self.addEventListener('install',event=>event.waitUntil(caches.open(CACHE).then(cache=>cache.add('/offline.html'))))
self.addEventListener('activate',event=>event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('warimara-offline-')&&k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim())))
self.addEventListener('fetch',event=>{
 const req=event.request,url=new URL(req.url)
 if(req.method!=='GET'||url.origin!==self.location.origin||url.pathname.startsWith('/api/')||req.mode!=='navigate')return
 event.respondWith(fetch(req).catch(async()=>await caches.match('/offline.html',{cacheName:CACHE})||Response.error()))
})
