import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { ChevronLeft, ChevronRight, Search, X } from 'lucide-react'
import { orgRequest } from './organizations'
import type { Role, Member, MemberPage } from './organizations'
import { filterRoles, pageItems } from './directoryUtils'

function SearchBox({value,onChange,placeholder,disabled}:{value:string;onChange:(v:string)=>void;placeholder:string;disabled:boolean}){
  return <div className="org-search"><Search size={19} aria-hidden="true"/><input type="search" aria-label={placeholder} placeholder={placeholder} value={value} maxLength={120} onChange={e=>onChange(e.target.value)} disabled={disabled}/>{value&&<button type="button" aria-label="Effacer la recherche" onClick={()=>onChange('')} disabled={disabled}><X size={17}/></button>}</div>
}
function Pages({page,pages,total,onChange,disabled}:{page:number;pages:number;total:number;onChange:(p:number)=>void;disabled:boolean}){
  return <div className="org-pagination"><span aria-live="polite">{total} résultat{total!==1?'s':''}</span><nav aria-label="Pagination des résultats"><button aria-label="Page précédente" disabled={disabled||page<=1} onClick={()=>onChange(page-1)}><ChevronLeft size={19}/></button><span>Page {page} / {pages}</span><button aria-label="Page suivante" disabled={disabled||page>=pages} onClick={()=>onChange(page+1)}><ChevronRight size={19}/></button></nav></div>
}
export function RoleDirectory({roles,catalog,disabled,render}:{roles:Role[];catalog:Record<string,string>;disabled:boolean;render:(role:Role)=>ReactNode}){
  const [query,setQuery]=useState('')
  const [page,setPage]=useState(1)
  const result=pageItems(filterRoles(roles,query,catalog),page)
  return <><SearchBox value={query} onChange={v=>{setQuery(v);setPage(1)}} placeholder="Rechercher un rôle ou une permission" disabled={disabled}/>
    {result.items.length?result.items.map(render):<p>{query.trim()?'Aucun rôle trouvé.':'Aucun rôle personnalisé pour le moment.'}</p>}
    <Pages page={result.page} pages={result.pages} total={result.total} onChange={setPage} disabled={disabled}/>
  </>
}
export function MemberDirectory({organizationId,revision,disabled,render}:{organizationId:string;revision:number;disabled:boolean;render:(member:Member)=>ReactNode}){
  const [query,setQuery]=useState('')
  const [page,setPage]=useState(1)
  const [result,setResult]=useState<{key:string;data:MemberPage}|null>(null)
  const [failure,setFailure]=useState<{key:string;message:string}|null>(null)
  const [retry,setRetry]=useState(0)
  const key=JSON.stringify([organizationId,revision,query,page,retry])
  useEffect(()=>{
    const controller=new AbortController()
    const params=new URLSearchParams({q:query.trim(),page:String(page)})
    const timer=window.setTimeout(()=>{
      orgRequest<MemberPage>(organizationId+'/members/?'+params.toString(),undefined,controller.signal).then(data=>{
        if(!controller.signal.aborted)setResult({key,data})
      }).catch(e=>{if(!controller.signal.aborted)setFailure({key,message:e instanceof Error?e.message:'Chargement impossible.'})})
    },180)
    return ()=>{window.clearTimeout(timer);controller.abort()}
  },[key,organizationId,query,page])
  const current=result?.key===key?result.data:null
  const error=failure?.key===key?failure.message:''
  return <><SearchBox value={query} onChange={v=>{setQuery(v);setPage(1)}} placeholder="Rechercher un membre ou un rôle" disabled={disabled}/>
    {error?<div role="alert" className="auth-feedback error"><span>{error}</span><button className="org-link" disabled={disabled} onClick={()=>setRetry(v=>v+1)}>Réessayer</button></div>:!current?<p role="status">Chargement des membres…</p>:<>
      {current.members.length?current.members.map(render):<p>Aucun membre trouvé.</p>}
      <Pages page={current.page} pages={current.pages} total={current.total} onChange={setPage} disabled={disabled}/>
    </>}
  </>
}
