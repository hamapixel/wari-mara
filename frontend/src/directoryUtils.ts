import type { Role } from './organizations'
function fold(value:string){return value.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLocaleLowerCase('fr').trim()}
export function filterRoles(roles:Role[],query:string,catalog:Record<string,string>){
  const term=fold(query)
  return roles.filter(role=>!term||[role.name,...role.permissions.map(p=>catalog[p]||p)].some(v=>fold(v).includes(term)))
}
export function pageItems<T>(items:T[],requested:number,size=10){
  const pages=Math.max(1,Math.ceil(items.length/size))
  const page=Math.max(1,Math.min(pages,Math.trunc(requested)||1))
  return {items:items.slice((page-1)*size,page*size),page,pages,total:items.length}
}
