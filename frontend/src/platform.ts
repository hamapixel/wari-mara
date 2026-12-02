export type Admin={name:string}
export type AdminSession={admin:Admin|null;csrf_token:string;configured?:boolean}
export type Stats={customers:number;organizations:number;verified:number;unverified:number;disabled:number}
export type Customer={id:string;name:string;phone:string;activity:string;kind:string;verified:boolean;review:ReviewStatus;mfa:boolean;enabled:boolean;date:string}
export type Organization={id:string;name:string;kind:string;founder:string;members:number;access:string;plan?:string|null;ends_at?:string|null;date:string}
export type Event={id:string;action:string;actor:string|null;date:string;target:string|null;reason:string}
export type Page<T>={items:T[];total:number;page:number;pages:number}
export class PlatformError extends Error {
  constructor(message:string,public status:number){super(message)}
}
export async function platformRequest<T>(path:string,data?:Record<string,unknown>,signal?:AbortSignal):Promise<T>{
  const headers:Record<string,string>={}
  if(data!==undefined){
    const session=await platformRequest<AdminSession>('session/')
    headers['Content-Type']='application/json'
    headers['X-CSRFToken']=session.csrf_token
  }
  const response=await fetch('/api/v1/platform/'+path,{method:data===undefined?'GET':'POST',credentials:'same-origin',cache:'no-store',headers,signal,body:data===undefined?undefined:JSON.stringify(data)})
  const result=await response.json().catch(()=>null)
  if(!response.ok||!result)throw new PlatformError(typeof result?.message==='string'?result.message:'Service indisponible.',response.status)
  return result as T
}

export type CustomerDetail={customer:Customer;email:string;email_verified:boolean;organizations:number;review_reason:string;events:{action:string;reason:string;date:string}[]}
export type OrganizationDetail=Organization&{phone:string;verified:boolean;founder_enabled:boolean;roles:number}

export type Theme='system'|'light'|'dark'
export type ReviewStatus='pending'|'approved'|'rejected'
export type Preferences={theme:Theme;support_email:string;support_phone:string;platform:string;currency:string;timezone:string;session_minutes:number}
export type Notice={id:string;action:string;target:string|null;reason:string;date:string;read:boolean}
