// 只係令網站可以「安裝」做 app；唔會緩存任何嘢，每次都攞最新數據
self.addEventListener('install',e=>self.skipWaiting());
self.addEventListener('activate',e=>self.clients.claim());
self.addEventListener('fetch',()=>{});
