import {describe,it,expect,vi,afterEach} from 'vitest'
import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {EmployeeCard,PermissionPicker,EmployeeProfile} from './EmployeeProfile'
import {readTheme,persistTheme} from './organizationTheme'
const member={id:'internal-uuid',reference:'EMP-0001',name:'Agent Test',phone:'+22370000000',role_id:'role',founder:false,active:true}
afterEach(()=>vi.unstubAllGlobals())
describe('Espace employés',()=>{
 it('affiche un matricule et un accès à la fiche sans UUID',()=>{const html=renderToStaticMarkup(createElement(EmployeeCard,{member,role:'Caissier',disabled:false,onOpen:()=>{}}));expect(html).toContain('EMP-0001');expect(html).toContain('Caissier');expect(html).toContain('Voir la fiche');expect(html).not.toContain('internal-uuid')})
 it('ne propose pas la gestion à un lecteur non autorisé',()=>{const html=renderToStaticMarkup(createElement(EmployeeCard,{member:{...member,account_active:false,phone:null},disabled:false}));expect(html).toContain('Compte bloqué');expect(html).not.toContain('Voir la fiche');expect(html).not.toContain('+223')})
 it('regroupe les permissions sans en perdre',()=>{const html=renderToStaticMarkup(createElement(PermissionPicker,{catalog:{'kiosks.read':'Kiosques','deposit.create':'Dépôt','reports.read':'Rapports'},chosen:['deposit.create'],onChange:()=>{},disabled:false}));expect(html).toContain('Équipe et kiosques');expect(html).toContain('Caisse et opérations');expect(html).toContain('Rapports et contrôle');expect(html.match(/type="checkbox"/g)).toHaveLength(3)})
 it('mémorise la préférence de thème sans dépendre de la session admin',()=>{const map=new Map<string,string>();vi.stubGlobal('localStorage',{getItem:(k:string)=>map.get(k)??null,setItem:(k:string,v:string)=>map.set(k,v)});expect(readTheme()).toBe(false);persistTheme(true);expect(readTheme()).toBe(true);persistTheme(false);expect(readTheme()).toBe(false)})
 it('affiche un retour pendant le chargement de la fiche sans exposer de données',()=>{const html=renderToStaticMarkup(createElement(EmployeeProfile,{orgId:'org',memberId:member.id,roles:[],catalog:{},onBack:()=>{},onEditRole:()=>{}}));expect(html).toContain('Retour à l’équipe');expect(html).toContain('Chargement de la fiche');expect(html).not.toContain(member.id)})
})
