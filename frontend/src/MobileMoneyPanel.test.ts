import {describe,it,expect} from 'vitest'
import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {OperatorCard,parseInitialBalance} from './MobileMoneyPanel'
import {formatMoney} from './money'
describe('Comptes Mobile Money',()=>{
 it('accepte zéro et les montants entiers FCFA',()=>{expect(parseInitialBalance('0')).toBe(0);expect(parseInitialBalance('125000')).toBe(125000);expect(parseInitialBalance('999999999999')).toBe(999999999999)})
 it('refuse montant vide, négatif, décimal, exponentiel ou trop grand',()=>{for(const raw of ['','-1','1.5','1e3','1000000000000'])expect(()=>parseInitialBalance(raw)).toThrow()})
 it('montre le solde initial sans prétendre connaître le solde réel',()=>{const html=renderToStaticMarkup(createElement(OperatorCard,{operator:'orange',account:{id:'uuid',operator:'orange',name:'Orange Money',phone:'+22370000000',initial_balance:125000,created_at:'2026-12-02'},canCreate:true,onCreate:()=>{}}));expect(html).toContain('Orange Money');expect(html).toContain('Solde initial enregistré');expect(html).toContain(formatMoney(125000));expect(html).not.toContain('Configurer');expect(html).not.toContain('uuid')})
 it('ne propose aucune création à un employé',()=>{const html=renderToStaticMarkup(createElement(OperatorCard,{operator:'wave',canCreate:false,onCreate:()=>{}}));expect(html).toContain('Wave');expect(html).toContain('Non configuré');expect(html).not.toContain('Configurer')})
 it('propose la configuration au fondateur pour un opérateur absent',()=>{const html=renderToStaticMarkup(createElement(OperatorCard,{operator:'moov',canCreate:true,onCreate:()=>{}}));expect(html).toContain('Moov Money');expect(html).toContain('Configurer')})
})
