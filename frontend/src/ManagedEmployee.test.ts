import {describe,it,expect} from 'vitest'
import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {ManagedEmployeeForm,EmployeeCredentials,EmployeePassword} from './ManagedEmployee'
describe('Comptes employés directs',()=>{
 it('demande le nom, rôle et kiosque sans code d’invitation',()=>{const html=renderToStaticMarkup(createElement(ManagedEmployeeForm,{orgId:'org',roles:[{id:'r',name:'Caissier',permissions:[]}],busy:false,onCreate:()=>{},onCancel:()=>{}}));expect(html).toContain('Créer un employé');expect(html).toContain('Caissier');expect(html).toContain('Sélectionner un kiosque');expect(html).not.toContain('Code d’invitation')})
 it('masque le mot de passe provisoire par défaut',()=>{const html=renderToStaticMarkup(createElement(EmployeeCredentials,{credentials:{login:'WM-0123456789',temporary_password:'TemporaryExample'},onClose:()=>{}}));expect(html).toContain('WM-0123456789');expect(html).toContain('type="password"');expect(html).toContain('48 h')})
 it('impose le changement à la première connexion',()=>{const html=renderToStaticMarkup(createElement(EmployeePassword,{onUpdate:()=>{},onLogout:()=>{}}));expect(html).toContain('Première connexion');expect(html).toContain('Nouveau mot de passe');expect(html).toContain('minLength="12"')})
})
