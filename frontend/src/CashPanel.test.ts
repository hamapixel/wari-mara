import {describe,it,expect} from 'vitest'
import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {CashCount,CashSummary,CashPanel} from './CashPanel'
import {CashReportDocument} from './CashReport'
import {parseAmount,countedTotal,emptyCounts,cashMoney} from './cash'
import type {CashRecord} from './cash'
import type {Organization} from './organizations'
const row:CashRecord={id:'uuid',reference:'CA-K-0001-20261202',date:'2026-12-02',kiosk_name:'Principal',kiosk_reference:'K-0001',opening_amount:100000,opening_note:'',opened_by:'Agent Test',opened_at:'2026-12-02T08:00:00Z',incoming:25000,outgoing:5000,expected:120000,counted:110000,difference:-10000,counts:{note_10000:11},closing_note:'Manque constaté',closed_by:'Agent Test',closed_at:'2026-12-02T18:00:00Z',approved_by:null,approved_at:null,approval_note:'',status:'pending',version:3,stale:false,can_move:false,can_close:false,can_approve:true,can_report:true}
describe('Caisse physique P08',()=>{
 it('calcule séparément billets et pièces de même valeur',()=>{expect(countedTotal({...emptyCounts(),note_500:3,coin_500:2,note_10000:10})).toBe(102500)})
 it('refuse les montants invalides et les quantités hors limite',()=>{for(const x of ['','-1','2.5','1e3','1000000000000'])expect(()=>parseAmount(x)).toThrow();expect(()=>countedTotal({note_10000:-1})).toThrow();expect(()=>countedTotal({note_10000:999999999})).toThrow();expect(parseAmount('0')).toBe(0)})
 it('préserve les grands totaux du journal sans arrondi',()=>{expect(cashMoney('9007199254740993').replace(/\s/g,'')).toBe('9007199254740993FCFA')})
 it('présente le comptage avec saisie directe et boutons accessibles',()=>{const html=renderToStaticMarkup(createElement(CashCount,{counts:{note_10000:2},onChange:()=>{},disabled:false}));expect(html).toContain('Quantité billet 10000');expect(html).toContain('Ajouter note_10000');expect(html).toContain('Retirer note_10000');expect(html).toContain(cashMoney(20000));expect(html).toContain('Pièces')})
 it('distingue le solde attendu, le comptage réel et l’écart',()=>{const html=renderToStaticMarkup(createElement(CashSummary,{row}));expect(html).toContain('Espèces attendues selon le journal');expect(html).toContain(cashMoney(120000));expect(html).toContain(cashMoney(110000));expect(html).toContain(cashMoney(-10000));expect(html).toContain('Écart en attente')})
 it('montre la journée précédente sans inventer une caisse courante',()=>{const html=renderToStaticMarkup(createElement(CashSummary,{row:{...row,stale:true,status:'open',counted:null,difference:null,closed_at:null}}));expect(html).toContain('journée précédente');expect(html).not.toContain('Espèces comptées')})
 it('construit un rapport de clôture interne sans boutons dans le document',()=>{const html=renderToStaticMarkup(createElement(CashReportDocument,{report:{organization:'BT Cash',session:row,entry_count:2}}));expect(html).toContain('BT Cash');expect(html).toContain(row.reference);expect(html).toContain('Détail du comptage');expect(html).toContain('Manque constaté');expect(html).toContain('Espèces physiques uniquement');expect(html).not.toContain('<button');expect(html).not.toContain('uuid')})
 it('ne montre pas de chiffres fictifs avant chargement',()=>{const org:Organization={id:'o',name:'BT Cash',kind:'owner',founder:true,permissions:['cash.read'],access:'active'};const html=renderToStaticMarkup(createElement(CashPanel,{org,kiosk:{id:'k',reference:'K-0001',name:'Principal',location:'Bamako',active:true},revision:0}));expect(html).toContain('Chargement de la caisse');expect(html).not.toContain('Ouvrir la caisse');expect(html).not.toContain('FCFA')})
})
