import {describe,it,expect} from 'vitest'
import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {OrganizationNavigation,SubscriptionNotice,OrganizationOverview} from './OrganizationOverview'
import type {Organization,Detail} from './organizations'
const org:Organization={id:'org',name:'BT Cash',kind:'independent',founder:true,permissions:['kiosks.read','team.read'],access:'active',plan:'Debut',ends_at:'2027-12-02T12:00:00Z'}
const nav={org,onNavigate:()=>{},disabled:false}
describe('Espace organisation premium',()=>{
 it('présente les cinq onglets du fondateur dans une navigation unique',()=>{const html=renderToStaticMarkup(createElement(OrganizationNavigation,{...nav,tab:'overview'}));expect(html).toContain('org-navigation');expect(html.match(/<button/g)).toHaveLength(5);expect(html).toContain('Abonnement');expect(html).toContain('aria-current="page"')})
 it('ne propose pas de navigation sans permission à un employé',()=>{const html=renderToStaticMarkup(createElement(OrganizationNavigation,{...nav,org:{...org,founder:false,permissions:['kiosks.read']},tab:'overview'}));expect(html.match(/<button/g)).toHaveLength(2);expect(html).not.toContain('Abonnement');expect(html).not.toContain('Équipe')})
 it('distingue un abonnement actif d’un accès bloqué',()=>{const active=renderToStaticMarkup(createElement(SubscriptionNotice,nav));expect(active).toContain('org-subscription-notice good');expect(active).toContain('Abonnement actif');expect(active).not.toContain('restent bloquées');const expired=renderToStaticMarkup(createElement(SubscriptionNotice,{...nav,org:{...org,access:'expired'}}));expect(expired).toContain('org-subscription-notice danger');expect(expired).toContain('restent bloquées')})
 it('utilise le total paginé réel et ne fabrique pas de statistique kiosque',()=>{const detail:Detail={organization:org,roles:[],members:[],member_page:{total:27,page:1,pages:3,page_size:10},invitations:[],events:[]};const html=renderToStaticMarkup(createElement(OrganizationOverview,{...nav,detail,catalog:{'kiosks.read':'Kiosques','team.read':'Équipe'},verified:true,canReadTeam:true,revision:0,eventNames:{}}));expect(html).toContain('27');expect(html).toContain('Kiosques actifs');expect(html).toContain('—');expect(html).toContain('Voir les 2 permissions')})
})

it('réserve la vue globale des comptes au fondateur disposant du droit de lecture',()=>{
 const allowed={...org,permissions:[...org.permissions,'cash.read']}
 expect(renderToStaticMarkup(createElement(OrganizationNavigation,{...nav,org:allowed,tab:'wallets'}))).toContain('Comptes')
 expect(renderToStaticMarkup(createElement(OrganizationNavigation,{...nav,org:{...allowed,founder:false},tab:'overview'}))).not.toContain('Comptes')
})

it('conserve le libellé complet accessible et une version courte pour la navigation mobile',()=>{
 const html=renderToStaticMarkup(createElement(OrganizationNavigation,{...nav,org:{...org,permissions:[...org.permissions,'cash.read']},tab:'billing'}))
 expect(html.match(/<button/g)).toHaveLength(6)
 expect(html).toContain('aria-label="Abonnement" aria-current="page"')
 expect(html).toContain('class="org-nav-label-desktop" aria-hidden="true">Abonnement</span>')
 expect(html).toContain('class="org-nav-label-mobile" aria-hidden="true">Offre</span>')
 const employee=renderToStaticMarkup(createElement(OrganizationNavigation,{...nav,org:{...org,founder:false,permissions:['kiosks.read']},tab:'overview'}))
 expect(employee).not.toContain('org-nav-label-mobile')
})
