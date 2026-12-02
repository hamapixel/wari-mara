import {describe,it,expect} from 'vitest'
import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {KioskCard} from './KioskPanel'
const kiosk={id:'internal-id',reference:'K-0001',name:'Kiosque principal',location:'Bamako',active:true,employees:2}
describe('Cartes kiosques',()=>{
 it('affiche la référence professionnelle sans UUID',()=>{const html=renderToStaticMarkup(createElement(KioskCard,{kiosk,onOpen:()=>{}}));expect(html).toContain('K-0001');expect(html).toContain('Kiosque principal');expect(html).toContain('Actif');expect(html).not.toContain('internal-id')})
 it('affiche un point fermé sans révéler le nombre d’employés si absent',()=>{const html=renderToStaticMarkup(createElement(KioskCard,{kiosk:{...kiosk,active:false,employees:undefined},onOpen:()=>{}}));expect(html).toContain('Fermé');expect(html).not.toContain('employé(s)')})
})
