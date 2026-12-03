// Explicit templates: never expand an existing role without the founder's confirmation.
const cashier=['kiosks.read','cash.read','cash.open','cash.close','deposit.create','withdrawal.create','debt.collect','funding.receive']
export const rolePresets=[
 {name:'Caissier',description:'Ouverture, clôture, dépôts et retraits clients.',permissions:cashier},
 {name:'Responsable de kiosque',description:'Caisse, fonds, commissions, rapports et contrôle des écarts des autres agents.',permissions:[...cashier,'cash.move','commission.create','reports.read','reports.export','reconciliation.approve']},
 {name:'Consultation',description:'Consulter les kiosques affectés et les soldes.',permissions:['kiosks.read','cash.read']},
]
export function presetPermissions(preset:typeof rolePresets[number],catalog:Record<string,string>){return preset.permissions.filter(key=>Object.prototype.hasOwnProperty.call(catalog,key))}
