import {describe,it,expect} from 'vitest'
import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {PlanCard,PlanEditorPage} from './PlanEditor'
import {BillingPolicyPanel} from './BillingFinal'
import type {Plan} from './BillingPanel'
const noop=()=>{}
const paid:Plan={id:'paid',name:'Essentiel',monthly_price:3000,annual_price:30000,active:true,trial_only:false,max_employees:2,max_kiosks:1,max_roles:null}
const free:Plan={...paid,id:'free',name:'Gratuit',trial_only:true,monthly_price:0,annual_price:0}
describe('Finition des formules',()=>{
 it('rend un écran de création dédié avec retour et annulation',()=>{
  const html=renderToStaticMarkup(createElement(PlanEditorPage,{plan:null,busy:false,error:'',onSave:noop,onBack:noop}))
  expect(html).toContain('Retour aux formules')
  expect(html).toContain('Créer une formule')
  expect(html).toContain('Annuler')
  expect(html).not.toContain('plan-cards')
  expect(html).not.toContain('Encaissements nets')
 })
 it('garde les valeurs de la formule en modification et montre une erreur',()=>{
  const html=renderToStaticMarkup(createElement(PlanEditorPage,{plan:paid,busy:false,error:'Nom déjà utilisé.',onSave:noop,onBack:noop}))
  expect(html).toContain('Modifier la formule')
  expect(html).toContain('value="Essentiel"')
  expect(html).toContain('value="3000"')
  expect(html).toContain('value="30000"')
  expect(html).toContain('Nom déjà utilisé.')
 })
 it('présente les cartes gratuites et payantes avec la même structure de prix et de quotas',()=>{
  for(const plan of [paid,free]){
   const html=renderToStaticMarkup(createElement(PlanCard,{plan,busy:false,onEdit:noop}))
   expect(html).toContain('plan-card-title')
   expect(html).toContain('plan-card-pricing')
   expect(html).toContain('plan-resources')
   expect(html).toContain('Modifier la formule')
   expect(html).toContain('Illimité')
   expect(html).toContain(plan.trial_only?'Durée selon la politique':'/ an')
  }
 })
 it('affiche un sélecteur identifié et désactivé quand aucun essai ne peut être configuré',()=>{
  const html=renderToStaticMarkup(createElement(BillingPolicyPanel,{plans:[paid,free],onGrant:noop}))
  expect(html).toContain('trial-plan-field')
  expect(html).toContain('id="trial-policy-plan"')
  expect(html).toMatch(/<select[^>]*disabled/)
  expect(html).toContain('Sélectionner une formule')
  expect(html).toContain('Enregistrer la configuration')
 })
})
