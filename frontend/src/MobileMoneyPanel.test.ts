import {describe,it,expect} from 'vitest'
import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {OperatorCard,parseInitialBalance,formatTotal,OperatorLogo} from './MobileMoneyPanel'
import {formatMoney} from './money'
describe('Comptes Mobile Money',()=>{
 it('accepte zéro et les montants entiers FCFA',()=>{expect(parseInitialBalance('0')).toBe(0);expect(parseInitialBalance('125000')).toBe(125000);expect(parseInitialBalance('999999999999')).toBe(999999999999)})
 it('refuse montant vide, négatif, décimal, exponentiel ou trop grand',()=>{for(const raw of ['','-1','1.5','1e3','1000000000000'])expect(()=>parseInitialBalance(raw)).toThrow()})
 it('montre le solde initial sans prétendre connaître le solde réel',()=>{const html=renderToStaticMarkup(createElement(OperatorCard,{operator:'orange',account:{id:'uuid',operator:'orange',name:'Orange Money',phone:'+22370000000',initial_balance:125000,created_at:'2026-12-02'},canCreate:true,onCreate:()=>{}}));expect(html).toContain('Orange Money');expect(html).toContain('Solde initial enregistré');expect(html).toContain(formatMoney(125000));expect(html).not.toContain('Configurer');expect(html).not.toContain('uuid')})
 it('ne propose aucune création à un employé',()=>{const html=renderToStaticMarkup(createElement(OperatorCard,{operator:'wave',canCreate:false,onCreate:()=>{}}));expect(html).toContain('Wave');expect(html).toContain('Non configuré');expect(html).not.toContain('Configurer')})
 it('propose la configuration au fondateur pour un opérateur absent',()=>{const html=renderToStaticMarkup(createElement(OperatorCard,{operator:'moov',canCreate:true,onCreate:()=>{}}));expect(html).toContain('Moov Money');expect(html).toContain('Configurer')})
})

describe('Gestion multi-comptes',()=>{
 it('présente une référence et un statut désactivé sans perdre le solde',()=>{const html=renderToStaticMarkup(createElement(OperatorCard,{operator:'orange',account:{id:'uuid',operator:'orange',name:'Orange Money',phone:'+22370000000',initial_balance:120000,original_balance:100000,reference:'MM-K-0001-0001',active:false,created_at:'2026-12-02'},canCreate:false,onCreate:()=>{},onManage:()=>{},onHistory:()=>{}}));expect(html).toContain('MM-K-0001-0001');expect(html).toContain('Désactivé');expect(html).toContain('Origine');expect(html).toContain('Historique')})
 it('conserve les totaux entiers au-delà de la précision Number',()=>{expect(formatTotal('9007199254740993').replace(/\s/g,'')).toBe('9007199254740993FCFA')})
 it('utilise uniquement des fichiers de logos locaux',()=>{const html=renderToStaticMarkup(createElement(OperatorLogo,{operator:'wave'}));expect(html).toContain('/operators/wave.png');expect(html).not.toContain('https://')})
})

it.each([['orange','orange-money.png'],['moov','moov-money.png'],['wave','wave.png']] as const)('charge le fichier local de %s', (operator,file)=>{const html=renderToStaticMarkup(createElement(OperatorLogo,{operator}));expect(html).toContain('/operators/'+file);expect(html).not.toContain('https://')})

it('distingue le solde courant déclaré du montant de départ verrouillé',()=>{const html=renderToStaticMarkup(createElement(OperatorCard,{operator:'orange',account:{id:'uuid',operator:'orange',name:'Orange Money',phone:'+22370000000',initial_balance:100000,current_balance:75000,initial_locked:true,created_at:'2026-12-02'},canCreate:false,onCreate:()=>{}}));expect(html).toContain('Solde électronique courant déclaré');expect(html).toContain(formatMoney(75000));expect(html).toContain(formatMoney(100000));expect(html).toContain('Verrouillé')})
