import {describe,it,expect} from 'vitest'
import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {ManagedEmployeeForm,EmployeeCredentials,EmployeePassword,EmployeeRecoveryHelp} from './ManagedEmployee'
describe('Comptes employés directs',()=>{
 it('demande le nom, rôle et kiosque sans code d’invitation',()=>{const html=renderToStaticMarkup(createElement(ManagedEmployeeForm,{orgId:'org',roles:[{id:'r',name:'Caissier',permissions:[]}],busy:false,onCreate:()=>{},onCancel:()=>{}}));expect(html).toContain('Créer un employé');expect(html).toContain('Caissier');expect(html).toContain('Sélectionner un kiosque');expect(html).not.toContain('Code d’invitation')})
 it('masque le mot de passe provisoire par défaut',()=>{const html=renderToStaticMarkup(createElement(EmployeeCredentials,{credentials:{login:'WM-0123456789',temporary_password:'TemporaryExample'},onClose:()=>{}}));expect(html).toContain('WM-0123456789');expect(html).toContain('type="password"');expect(html).toContain('48 h')})
 it('impose le changement à la première connexion',()=>{const html=renderToStaticMarkup(createElement(EmployeePassword,{onUpdate:()=>{},onLogout:()=>{}}));expect(html).toContain('Première connexion');expect(html).toContain('Nouveau mot de passe');expect(html.match(/minLength="8"/g)).toHaveLength(2);expect(html).toContain('8 caractères minimum')})
})

it('guide un employé vers son responsable sans exposer un formulaire de réinitialisation autonome',()=>{const html=renderToStaticMarkup(createElement(EmployeeRecoveryHelp,{onBack:()=>{}}));expect(html).toContain('Mot de passe oublié ?');expect(html).toContain('Équipe');expect(html).toContain('48 h');expect(html).toContain('Retour à la connexion employé');expect(html).not.toContain('<input');expect(html).not.toContain('disabled=""')})
