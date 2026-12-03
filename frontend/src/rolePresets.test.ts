import {describe,it,expect} from 'vitest'
import {rolePresets,presetPermissions} from './rolePresets'
describe('Modèles de rôles',()=>{
 it('donne au caissier les droits opérationnels sans administration',()=>{const p=rolePresets[0];expect(p.permissions).toContain('cash.open');expect(p.permissions).toContain('cash.close');expect(p.permissions).toContain('deposit.create');expect(p.permissions).toContain('withdrawal.create');expect(p.permissions).not.toContain('reconciliation.approve');expect(p.permissions).not.toContain('transaction.reverse');expect(p.permissions).not.toContain('cash.move')})
 it('limite les modèles au catalogue serveur et garde les réglages personnalisables',()=>{expect(presetPermissions(rolePresets[1],{'cash.read':'Soldes','reconciliation.approve':'Contrôle'})).toEqual(['cash.read','reconciliation.approve']);expect(rolePresets[1].permissions).not.toContain('roles.manage')})
})

it('prévoit les droits de réception et d’encaissement pour les nouveaux caissiers',()=>{expect(rolePresets[0].permissions).toContain('debt.collect');expect(rolePresets[0].permissions).toContain('funding.receive')})
