import { describe,expect,it } from 'vitest'
import { filterRoles,pageItems } from './directoryUtils'
const roles=[{id:'1',name:'Contrôleur',permissions:['reports.read']},{id:'2',name:'Caissier',permissions:['cash.open']}]
describe('Annuaire des rôles',()=>{
  it('recherche sans tenir compte de la casse et des accents',()=>expect(filterRoles(roles,' CONTROLEUR ',{}).map(x=>x.id)).toEqual(['1']))
  it('recherche par libellé de permission',()=>expect(filterRoles(roles,'caisse',{'cash.open':'Ouvrir une caisse'}).map(x=>x.id)).toEqual(['2']))
  it('affiche tous les rôles pour une recherche vide',()=>expect(filterRoles(roles,' ',{})).toEqual(roles))
  it('renvoie une liste vide si aucun résultat',()=>expect(filterRoles(roles,'absent',{})).toEqual([]))
  it('pagine dix éléments sans doublon',()=>{const items=Array.from({length:23},(_,i)=>i);expect(pageItems(items,2).items).toEqual(items.slice(10,20));expect(pageItems(items,3)).toEqual({items:[20,21,22],page:3,pages:3,total:23})})
  it('ramène une page dépassée à la dernière et traite une liste vide',()=>{expect(pageItems([1],99).page).toBe(1);expect(pageItems([],3)).toEqual({items:[],page:1,pages:1,total:0})})
})
