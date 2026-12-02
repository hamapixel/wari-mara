import {afterEach,describe,expect,it,vi} from 'vitest'
import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {fetchReceipt,ReceiptDocument,ReceiptPreview} from './ReceiptPreview'
import type {Receipt} from './ReceiptPreview'
const receipt:Receipt={id:'receipt-1',reference:'WM-2026-000001',organization_id:'org-1',organization:'BT Cash',plan:'Debut',months:12,amount:50000,method:'cash',received_at:'2026-12-02T12:57:53Z',received_by:'Administration',activated:true,starts_at:'2026-12-02T12:57:59Z',ends_at:'2027-12-02T12:57:59Z'}
const response=(data:unknown,status=200)=>new Response(JSON.stringify(data),{status,headers:{'Content-Type':'application/json'}})
afterEach(()=>vi.unstubAllGlobals())
describe('Aperçu interne des reçus',()=>{
 it('charge le reçu sélectionné depuis son API dédiée',async()=>{const fetcher=vi.fn().mockResolvedValue(response({receipt}));vi.stubGlobal('fetch',fetcher);expect(await fetchReceipt(receipt.id)).toEqual(receipt);expect(fetcher.mock.calls[0][0]).toBe('/api/v1/platform/billing/receipts/receipt-1/');expect(fetcher.mock.calls[0][1]).toMatchObject({method:'GET',cache:'no-store',credentials:'same-origin'})})
 it('refuse une réponse concernant un autre reçu',async()=>{vi.stubGlobal('fetch',vi.fn().mockResolvedValue(response({receipt:{...receipt,id:'autre'}})));await expect(fetchReceipt(receipt.id)).rejects.toThrow('Reçu introuvable')})
 it('propage le refus de session et le reçu absent',async()=>{vi.stubGlobal('fetch',vi.fn().mockResolvedValueOnce(response({message:'Refusé'},403)).mockResolvedValueOnce(response({message:'Reçu introuvable.'},404)));await expect(fetchReceipt(receipt.id)).rejects.toMatchObject({status:403});await expect(fetchReceipt(receipt.id)).rejects.toMatchObject({status:404})})
 it('affiche les données et la référence sans actions dans le document imprimable',()=>{const html=renderToStaticMarkup(createElement(ReceiptDocument,{receipt}));expect(html).toContain('BT Cash');expect(html).toContain('WM-2026-000001');expect(html).not.toContain('receipt-1');expect(html).toContain('FCFA');expect(html).toContain('Activation enregistrée');expect(html).not.toContain('<button')})
 it('distingue un reçu payé mais non activé',()=>{const html=renderToStaticMarkup(createElement(ReceiptDocument,{receipt:{...receipt,activated:false,starts_at:null,ends_at:null}}));expect(html).toContain('En attente d’activation');expect(html).not.toContain('Début de période')})
 it('rend le retour et l’impression dans l’aperçu, hors du document',()=>{const noop=()=>{};const html=renderToStaticMarkup(createElement(ReceiptPreview,{receipt,loading:false,error:'',success:'',busy:false,confirming:false,onBack:noop,onRetry:noop,onConfirm:noop,onCancel:noop,onActivate:noop}));expect(html).toContain('Retour aux encaissements');expect(html).toContain('Imprimer le reçu');expect(html).toContain('billing-no-print');expect(html).toContain('billing-print')})
})


it('affiche le remboursement sans présenter le reçu comme un abonnement actif',()=>{
 const html=renderToStaticMarkup(createElement(ReceiptDocument,{receipt:{...receipt,activated:false,refund:{amount:50000,reason:'Restitution',date:'2026-12-02T13:00:00Z'}}}))
 expect(html).toContain('Remboursé')
 expect(html).toContain('Restitution')
 expect(html).not.toContain('Activation enregistrée')
})
