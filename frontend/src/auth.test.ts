import { describe, expect, it } from 'vitest'
import { normalizePhone, opensProfessionalSpace, completedFounderSecurity } from './auth'
import type {Account} from './auth'
describe('Numéros maliens', () => {
  it.each(['70123456', '70 12 34 56', '+223 70 12 34 56', '0022370123456'])('normalise %s', value => expect(normalizePhone(value)).toBe('+22370123456'))
  it.each(['123', '+22170123456', '7012345x', '+223701234567'])('rejette %s', value => expect(() => normalizePhone(value)).toThrow())
})

const founder:Account={id:'founder',first_name:'Test',last_name:'Agent',phone:'+22370123456',activity_name:'Test Cash',kind:'owner',access:'pending',phone_verified:true,email:'',email_verified:false,mfa_enabled:true}
describe('Accès direct à l’espace professionnel',()=>{
  it.each(['owner','independent'] as const)('ouvre directement le compte %s sécurisé même sans abonnement actif',kind=>expect(opensProfessionalSpace({...founder,kind})).toBe(true))
  it('conserve le parcours de configuration si le téléphone ou MFA manque',()=>{
    expect(opensProfessionalSpace({...founder,phone_verified:false})).toBe(false)
    expect(opensProfessionalSpace({...founder,mfa_enabled:false})).toBe(false)
    expect(opensProfessionalSpace(null)).toBe(false)
  })
  it('redirige après activation réussie de la double authentification',()=>expect(completedFounderSecurity({...founder,mfa_enabled:false},founder)).toBe(true))
  it('ne redirige pas lors de la modification du profil déjà sécurisé ni pour un autre compte',()=>{
    expect(completedFounderSecurity(founder,{...founder,email_verified:true})).toBe(false)
    expect(completedFounderSecurity({...founder,id:'other',mfa_enabled:false},founder)).toBe(false)
  })
  it('conserve le changement obligatoire du mot de passe employé',()=>{
    expect(opensProfessionalSpace({...founder,kind:'employee',phone_verified:false,mfa_enabled:false,must_change_password:true})).toBe(false)
    expect(opensProfessionalSpace({...founder,kind:'employee',phone_verified:false,mfa_enabled:false,must_change_password:false})).toBe(true)
  })
})

import {normalizeEmployeeLogin} from './auth'
it('accepte le téléphone malien ou le code professionnel WM',()=>{expect(normalizeEmployeeLogin('70 11 11 11')).toBe('+22370111111');expect(normalizeEmployeeLogin('wm-a123456789')).toBe('WM-A123456789');expect(()=>normalizeEmployeeLogin('EMP-0001')).toThrow()})
