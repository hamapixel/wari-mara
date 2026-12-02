import {useEffect,useRef,useState} from 'react'
import type {FormEvent} from 'react'
import {ArrowLeft,Building2,UsersRound,ShieldCheck,CheckCircle2,UserX,RefreshCw} from 'lucide-react'
import {platformRequest,PlatformError} from './platform'
import type {CustomerDetail,OrganizationDetail} from './platform'
import { CustomerReviewPanel,eventLabel } from './PlatformExtras'
import { accessLabel } from './BillingPanel'

const date=(v:string)=>new Date(v).toLocaleString('fr-FR',{timeZone:'Africa/Bamako'})
const label=(v:string)=>v==='owner'?'Propriétaire':'Agent indépendant'
export function PlatformDetail({kind,id,onBack,onExpired}:{kind:'customers'|'organizations';id:string;onBack:()=>void;onExpired:()=>void}){
  const [data,setData]=useState<CustomerDetail|OrganizationDetail|null>(null)
  const [error,setError]=useState('')
  const [success,setSuccess]=useState('')
  const [loading,setLoading]=useState(true)
  const [busy,setBusy]=useState(false)
  const [revision,setRevision]=useState(0)
  const [confirm,setConfirm]=useState(false)
  const [reason,setReason]=useState('')
  const lock=useRef(false)
  const expired=useRef(onExpired)
  expired.current=onExpired
  const mounted=useRef(true)
  useEffect(()=>{mounted.current=true;return()=>{mounted.current=false}},[])
  const path=kind+'/'+id+'/'
  useEffect(()=>{
    const controller=new AbortController()
    setLoading(true);setError('');setData(null)
    platformRequest<CustomerDetail|OrganizationDetail>(path,undefined,controller.signal).then(r=>{if(!controller.signal.aborted)setData(r)}).catch(e=>{
      if(controller.signal.aborted)return
      if(e instanceof PlatformError&&(e.status===403||e.status===401)){expired.current();return}
      setError(e instanceof Error?e.message:'Chargement impossible.')
    }).finally(()=>{if(!controller.signal.aborted)setLoading(false)})
    return()=>controller.abort()
  },[path,revision])
  async function update(e:FormEvent){
    e.preventDefault()
    if(!data||!('customer' in data)||lock.current||!reason.trim())return
    lock.current=true;setBusy(true);setError('');setSuccess('')
    try{
      const result=await platformRequest<{ok:boolean;enabled:boolean}>(path+'status/',{enabled:!data.customer.enabled,reason:reason.trim()})
      if(!mounted.current)return
      setSuccess(result.enabled?'Compte réactivé. Le client doit se reconnecter.':'Compte suspendu. Les anciennes sessions sont révoquées.')
      setConfirm(false);setReason('');setRevision(v=>v+1)
    }catch(e){
      if(!mounted.current)return
      if(e instanceof PlatformError&&(e.status===403||e.status===401))expired.current()
      else setError(e instanceof Error?e.message:'Opération impossible.')
    }finally{lock.current=false;if(mounted.current)setBusy(false)}
  }
  const c=data&&'customer' in data?data:null
  const o=data&&'founder_enabled' in data?data:null
  const entries=c?[['Téléphone',c.customer.phone],['E-mail',c.email||'Non renseigné'],['Type de compte',label(c.customer.kind)],['Inscription',date(c.customer.date)],['Téléphone vérifié',c.customer.verified?'Oui':'Non'],['E-mail vérifié',c.email_verified?'Oui':'Non'],['Double authentification',c.customer.mfa?'Activée':'Non activée'],['Organisations rejointes',String(c.organizations)]]:o?[['Fondateur',o.founder||'Non renseigné'],['Téléphone du fondateur',o.phone],['Téléphone vérifié',o.verified?'Oui':'Non'],['Accès du fondateur',o.founder_enabled?'Autorisé':'Suspendu'],['Type',label(o.kind)],['Création',date(o.date)],['Membres actifs dans l’équipe',String(o.members)],['Rôles',String(o.roles)]]:[]
  return <div className="pa-detail">
    <div className="pa-list-head"><button className="org-outline" onClick={onBack} disabled={busy}><ArrowLeft size={18}/> Retour à la liste</button><button className="org-outline" aria-label="Actualiser la fiche" onClick={()=>setRevision(v=>v+1)} disabled={busy||loading}><RefreshCw size={18}/></button></div>
    {error&&<div className="auth-feedback error" role="alert">{error}</div>}
    {success&&<div className="auth-feedback success" role="status">{success}</div>}
    {loading?<div className="pa-card" role="status">Chargement de la fiche…</div>:data&&<>
      <section className="pa-hero"><div><p>{c?'Fiche client':'Fiche organisation'}</p><h2>{c?c.customer.name||'Client':o?.name}</h2><span>{c?c.customer.activity:accessLabel(o?.access||'pending')}</span></div><div className="pa-hero-emblem">{c?<UsersRound size={40}/>:<Building2 size={40}/>}</div></section>
      <section className="pa-card"><div className="pa-list-head"><h2>Informations générales</h2><ShieldCheck size={21}/></div><dl className="pa-detail-grid">{entries.map(([key,value])=><div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}</dl></section>
      {c&&<section className="pa-card"><div className="pa-list-head"><div><h2>Accès au compte</h2><p>{c.customer.enabled?'Le client peut se connecter.':'Le client ne peut pas se connecter.'}</p></div><span className={'pa-state '+(c.customer.enabled?'enabled':'disabled')}>{c.customer.enabled?'Autorisé':'Suspendu'}</span></div>
      {!confirm?<button className={c.customer.enabled?'pa-danger-button':'auth-primary'} disabled={busy} onClick={()=>setConfirm(true)}>{c.customer.enabled?<><UserX size={18}/> Suspendre le compte</>:<><CheckCircle2 size={18}/> Réactiver le compte</>}</button>:<form className="auth-form pa-confirm" onSubmit={update}><strong>{c.customer.enabled?'Confirmer la suspension':'Confirmer la réactivation'}</strong><p>{c.customer.enabled?'Le client sera déconnecté et ses anciennes sessions ne pourront pas être réutilisées.':'Le client pourra se connecter de nouveau. Les anciennes sessions restent invalides.'}</p><label>Motif obligatoire<textarea value={reason} onChange={e=>setReason(e.target.value)} maxLength={240} required disabled={busy} rows={3} placeholder="Indiquez le motif administratif…"/></label><div className="pa-confirm-actions"><button type="button" className="org-outline" disabled={busy} onClick={()=>{setConfirm(false);setReason('')}}>Annuler</button><button className={c.customer.enabled?'pa-danger-button':'auth-primary'} disabled={busy||!reason.trim()}>{busy?'Enregistrement…':'Confirmer'}</button></div></form>}</section>}
      {c&&<CustomerReviewPanel key={c.customer.id} detail={c} onChanged={()=>setRevision(v=>v+1)} onExpired={onExpired}/>}
      {c&&<section className="pa-card"><h2>Historique administratif</h2>{c.events.length?c.events.map((event,i)=><div className="pa-row" key={event.date+i}><div><strong>{eventLabel(event.action)}</strong><small>{event.reason}</small></div><small>{date(event.date)}</small></div>):<p>Aucune modification administrative.</p>}</section>}
      {o&&<section className="pa-card pa-note"><ShieldCheck size={24}/><div><h2>Abonnement indépendant du compte</h2><p>{o.plan?o.plan+" · Échéance : "+(o.ends_at?date(o.ends_at):"—"):"Aucune formule activée."}</p><p>L’autorisation de connexion du fondateur ne vaut pas activation de l’abonnement. Les encaissements sont gérés dans le module Abonnements.</p></div></section>}
    </>}
  </div>
}
