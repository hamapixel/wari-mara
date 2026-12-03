import {describe,it,expect} from 'vitest'
import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {KioskCard,kioskDetailTabs,resolveKioskTab,KioskDetailNavigation,KioskDetailSection,directKiosk} from './KioskPanel'
import type {Organization} from './organizations'
const kiosk={id:'internal-id',reference:'K-0001',name:'Kiosque principal',location:'Bamako',active:true,employees:2}
describe('Cartes kiosques',()=>{
 it('affiche la référence professionnelle sans UUID',()=>{const html=renderToStaticMarkup(createElement(KioskCard,{kiosk,onOpen:()=>{}}));expect(html).toContain('K-0001');expect(html).toContain('Kiosque principal');expect(html).toContain('Actif');expect(html).not.toContain('internal-id')})
 it('affiche un point fermé sans révéler le nombre d’employés si absent',()=>{const html=renderToStaticMarkup(createElement(KioskCard,{kiosk:{...kiosk,active:false,employees:undefined},onOpen:()=>{}}));expect(html).toContain('Fermé');expect(html).not.toContain('employé(s)')})
})

const owner:Organization={id:'org',name:'Test',kind:'owner',founder:true,permissions:['kiosks.read','cash.read'],access:'active'}
describe('Navigation interne du kiosque',()=>{
 it('donne la priorité à la caisse puis aux comptes pour un fondateur sécurisé',()=>{expect(kioskDetailTabs(owner,kiosk,true)).toEqual(['cash','operations','accounts','team','settings'])})
 it('masque équipe et réglages pour un employé même si canManage est incohérent',()=>{expect(kioskDetailTabs({...owner,founder:false},kiosk,true)).toEqual(['cash','operations','accounts'])})
 it('masque les sections financières sans droits ou abonnement actif',()=>{expect(kioskDetailTabs({...owner,permissions:['kiosks.read']},kiosk,true)).toEqual(['team','settings']);expect(kioskDetailTabs({...owner,founder:false,access:'expired'},kiosk,false)).toEqual([]);expect(kioskDetailTabs({...owner,access:'expired'},kiosk,true)).toEqual(['team','settings'])})
 it('ne propose pas de section financière à un fondateur non sécurisé ou hors accès kiosque',()=>{expect(kioskDetailTabs(owner,kiosk,false)).toEqual([]);expect(kioskDetailTabs({...owner,permissions:['cash.read']},kiosk,true)).toEqual([])})
 it('conserve les historiques de caisse du kiosque fermé au fondateur',()=>{expect(kioskDetailTabs(owner,{...kiosk,active:false},true)).toEqual(['cash','operations','team','settings']);expect(kioskDetailTabs({...owner,founder:false},{...kiosk,active:false},false)).toEqual([])})
 it('revient à une section autorisée après retrait des droits',()=>{expect(resolveKioskTab(['cash','accounts'],'settings')).toBe('cash');expect(resolveKioskTab(['team','settings'],'settings')).toBe('settings');expect(resolveKioskTab([],'cash')).toBeNull()})
 it('rend cinq boutons compacts et accessibles, sans navigation redondante si un seul onglet',()=>{const html=renderToStaticMarkup(createElement(KioskDetailNavigation,{allowed:kioskDetailTabs(owner,kiosk,true),active:'cash',onChange:()=>{}}));expect(html.match(/<button/g)).toHaveLength(5);expect(html).toContain('aria-label="Sections du kiosque"');expect(html).toContain('aria-pressed="true" aria-controls="kiosk-section-cash"');expect(html).toContain('Réglages');expect(renderToStaticMarkup(createElement(KioskDetailNavigation,{allowed:['cash'],active:'cash',onChange:()=>{}}))).toBe('')})
 it('conserve les panneaux déjà visités en masquant leur contenu hors onglet',()=>{const html=renderToStaticMarkup(createElement(KioskDetailSection,{id:'accounts',active:'cash',children:'Formulaire en cours'}));expect(html).toContain('id="kiosk-section-accounts"');expect(html).toContain('hidden=""');expect(html).toContain('Formulaire en cours');expect(renderToStaticMarkup(createElement(KioskDetailSection,{id:'cash',active:'cash',children:'Caisse'}))).not.toContain('hidden=""')})
})

it('ouvre directement le seul kiosque affecté sans choisir pour un propriétaire ou plusieurs kiosques',()=>{const employee={...owner,founder:false};const rows={items:[kiosk],active:1,closed:0,total:1,page:1,pages:1,limit:null,can_create:false};expect(directKiosk(employee,rows,'','all')).toEqual(kiosk);expect(directKiosk(owner,rows,'','all')).toBeNull();expect(directKiosk(employee,{...rows,total:2,active:2},'','all')).toBeNull();expect(directKiosk(employee,rows,'test','all')).toBeNull();expect(directKiosk({...employee,access:'expired'},rows,'','all')).toBeNull()})
