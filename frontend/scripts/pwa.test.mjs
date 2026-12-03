import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {runInNewContext} from 'node:vm'
const read=name=>readFileSync(new URL('../public/'+name,import.meta.url))
test('manifest, PNG dimensions and offline notice',()=>{
 const m=JSON.parse(read('manifest.webmanifest'))
 assert.equal(m.display,'standalone');assert.equal(m.start_url,'/')
 for(const icon of m.icons){const b=read(icon.src.slice(1)),n=Number(icon.sizes.split('x')[0]);assert.equal(b.subarray(1,4).toString(),'PNG');assert.equal(b.readUInt32BE(16),n);assert.equal(b.readUInt32BE(20),n)}
 assert.match(read('offline.html').toString(),/Aucune opération financière/)
})
test('worker intercepts only same-origin GET navigation and caches only public notice',async()=>{
 const handlers={},stored=[],matched=[]
 const self={location:{origin:'https://warimara.example'},addEventListener:(n,fn)=>{handlers[n]=fn},clients:{claim:()=>Promise.resolve()}}
 const caches={open:async()=>({add:async p=>stored.push(p)}),keys:async()=>[],match:async p=>{matched.push(p);return 'offline'}}
 runInNewContext(read('sw.js').toString(),{self,caches,URL,Response,Promise,fetch:async()=>{throw Error('offline')}})
 let install;handlers.install({waitUntil:p=>install=p});await install
 assert.deepEqual(stored,['/offline.html'])
 function request(path,method='GET',mode='navigate'){let result;handlers.fetch({request:{url:new URL(path,self.location.origin).href,method,mode},respondWith:p=>result=p});return result}
 assert.equal(request('/api/v1/auth/session/'),undefined)
 assert.equal(request('/api/v1/organizations/','POST'),undefined)
 assert.equal(request('/assets/app.js','GET','cors'),undefined)
 assert.equal(request('https://another.example/'),undefined)
 assert.equal(await request('/'),'offline');assert.deepEqual(matched,['/offline.html'])
})
