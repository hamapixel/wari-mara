import {it,expect} from 'vitest'
import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {ClientDirectory,ReceivablesDocument} from './ClientDirectory'
import {cashEntryLabel,cashMoney} from './cash'
import type {Organization} from './organizations'
it('imprime le total des créances de tous les kiosques sans actions dans le document',()=>{const html=renderToStaticMarkup(createElement(ReceivablesDocument,{report:{organization:'BT Cash',date:'2026-12-03T10:00:00Z',count:1,outstanding:40000,items:[{phone:'+22370123458',name:'Client Test',operations:2,last_seen:'2026-12-03T10:00:00Z',outstanding:40000}]}}));expect(html).toContain('Total des créances');expect(html).toContain('Client Test');expect(html).toContain(cashMoney(40000));expect(html).not.toContain('<button')})
it('présente un annuaire sans données fictives et distingue les corrections de caisse',()=>{const org:Organization={id:'o',name:'Test',kind:'owner',founder:true,permissions:['reports.read'],access:'active'};const html=renderToStaticMarkup(createElement(ClientDirectory,{org,revision:0}));expect(html).toContain('Clients et créances');expect(html).not.toContain('FCFA');expect(cashEntryLabel('out','debt_correction')).toBe('Correction encaissement')})
