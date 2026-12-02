import { fetchSession } from './auth'
export type Organization = {id:string;name:string;kind:'independent'|'owner';founder:boolean;permissions:string[];access:'pending'|'active'|'expired'|'blocked'|'trial';plan?:string|null;ends_at?:string|null}
export type Role = {id:string;name:string;permissions:string[]}
export type Member = {id:string;reference?:string|null;account_active?:boolean;employee_login?:string|null;name:string;phone:string|null;role_id:string|null;founder:boolean;active:boolean}
export type Invitation = {id:string;phone:string;role_id:string;expires_at:string;consumed:boolean}
export type Overview = {organizations:Organization[];catalog:Record<string,string>;strong:boolean;verified:boolean;managed_employee?:boolean}
export type Detail = {organization:Organization;roles:Role[];members:Member[];member_page?:{total:number;page:number;pages:number;page_size:number};invitations:Invitation[];events:{action:string;target:string;date:string}[]}
export async function orgRequest<T>(path='', data?:Record<string,unknown>, signal?:AbortSignal):Promise<T> {
  const headers:Record<string,string>={}
  if(data!==undefined){headers['Content-Type']='application/json';headers['X-CSRFToken']=(await fetchSession()).csrf_token}
  const r=await fetch('/api/v1/organizations/'+path,{method:data===undefined?'GET':'POST',headers,credentials:'same-origin',cache:'no-store',signal,body:data===undefined?undefined:JSON.stringify(data)})
  const result=await r.json().catch(()=>null)
  if(r.status===429)throw new Error('Limite temporaire d’actions atteinte. Réessayez dans quelques minutes, sans soumettre plusieurs fois.')
  if(!r.ok||!result)throw new Error(typeof result?.message==='string'?result.message:'Service indisponible. Réessayez.')
  return result as T
}

export type MemberPage = {members:Member[];page:number;pages:number;total:number;page_size:number}
