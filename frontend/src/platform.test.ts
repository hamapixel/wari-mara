import {afterEach,describe,expect,it,vi} from 'vitest'
import {platformRequest,PlatformError} from './platform'
const response=(data:unknown,status=200)=>new Response(JSON.stringify(data),{status,headers:{'Content-Type':'application/json'}})
afterEach(()=>vi.unstubAllGlobals())
describe('API administration indépendante',()=>{
  it('demande le jeton CSRF du portail admin et non celui du client',async()=>{
    const fetcher=vi.fn().mockResolvedValueOnce(response({admin:{name:'Admin'},csrf_token:'platform-token'})).mockResolvedValueOnce(response({ok:true,enabled:false}))
    vi.stubGlobal('fetch',fetcher)
    await platformRequest('customers/id/status/',{enabled:false,reason:'Contrôle'})
    expect(fetcher.mock.calls[0][0]).toBe('/api/v1/platform/session/')
    expect(fetcher.mock.calls[1][0]).toBe('/api/v1/platform/customers/id/status/')
    expect(fetcher.mock.calls[1][1].headers['X-CSRFToken']).toBe('platform-token')
    expect(JSON.parse(fetcher.mock.calls[1][1].body)).toEqual({enabled:false,reason:'Contrôle'})
    expect(fetcher.mock.calls[1][1].credentials).toBe('same-origin')
  })
  it('conserve le statut de refus pour fermer une session expirée',async()=>{
    vi.stubGlobal('fetch',vi.fn().mockResolvedValue(response({message:'Session administrateur requise.'},403)))
    await expect(platformRequest('dashboard/')).rejects.toMatchObject({status:403,message:'Session administrateur requise.'})
    await expect(platformRequest('dashboard/')).rejects.toBeInstanceOf(PlatformError)
  })
})
