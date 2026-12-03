import {describe,it,expect} from 'vitest'
import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {FundingPanel,fundingPreview} from './FundingPanel'
import {cashEntryLabel} from './cash'
import type {Organization} from './organizations'
describe('P10 fonds et transferts',()=>{
 it('conserve la somme des deux caisses lors du transfert',()=>{const p=fundingPreview('cash_transfer',20000,100000,30000,0,0);expect(p.valid).toBe(true);expect(p.legs.map(l=>l.after)).toEqual([80000,50000])})
 it('convertit les fonds sans inventer de commission',()=>{expect(fundingPreview('electronic_supply',10000,50000,50000,0,20000).legs.map(l=>l.after)).toEqual([40000,30000]);expect(fundingPreview('cash_exchange',10000,50000,50000,20000,0).legs.map(l=>l.after)).toEqual([60000,10000])})
 it('bloque les fonds négatifs et les dépassements de plafond',()=>{expect(fundingPreview('cash_transfer',101,100,0,0,0).valid).toBe(false);expect(fundingPreview('electronic_transfer',1,0,0,10,999999999999).valid).toBe(false)})
 it('distingue les écritures de financement dans le journal de caisse',()=>{expect(cashEntryLabel('in','cash_transfer')).toBe('Transfert d’espèces');expect(cashEntryLabel('out','electronic_supply')).toBe('Achat de solde électronique')})
 it('rend un accès compact sans solde fictif',()=>{const org:Organization={id:'o',name:'Test',kind:'owner',founder:true,permissions:['cash.read','replenishment.create'],access:'active'};const html=renderToStaticMarkup(createElement(FundingPanel,{org,kiosk:{id:'k',reference:'K-0001',name:'Principal',location:'Bamako',active:true},revision:0,visible:true,onChanged:()=>{}}));expect(html).toContain('Réapprovisionnement et transferts');expect(html).not.toContain('FCFA')})
})
