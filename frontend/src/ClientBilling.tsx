import {useEffect,useState} from 'react'
import {ArrowLeft,Printer,Wallet,CalendarClock,ChevronLeft,ChevronRight} from 'lucide-react'
import {ReceiptDocument} from './ReceiptPreview'
import type {Receipt} from './ReceiptPreview'
import type {Plan} from './BillingPanel'
import type {Page} from './platform'
import './platform.css'
type Usage=Record<'employees'|'roles'|'kiosks',number>
type Data={subscription:{access:string;plan:string|null;ends_at:string|null};usage:Usage;limits:Record<keyof Usage,number|null>;plans:Plan[];trial_days:number;trial_used:boolean;reminders:{kind:string;ends_at:string}[]}
const money=(n:number)=>n.toLocaleString('fr-FR')+' FCFA'
const date=(v:string|null)=>v?new Date(v).toLocaleDateString('fr-FR',{timeZone:'Africa/Bamako'}):'—'
const labels:Record<string,string>={active:'Actif',trial:'Essai gratuit',expired:'Expiré',blocked:'Bloqué',pending:'En attente'}
async function get<T>(path:string,signal?:AbortSignal):Promise<T>{const r=await fetch('/api/v1/billing/'+path,{credentials:'same-origin',cache:'no-store',signal});const data=await r.json().catch(()=>null);if(!r.ok||!data)throw Error(data?.message||'Chargement impossible.');return data}
export function ClientBilling({orgId}:{orgId:string}){
 const [data,setData]=useState<Data|null>(null),[rows,setRows]=useState<Page<Receipt>|null>(null),[page,setPage]=useState(1),[receipt,setReceipt]=useState<Receipt|null>(null),[selected,setSelected]=useState(''),[error,setError]=useState('')
 useEffect(()=>{const c=new AbortController();setError('');if(selected){setReceipt(null);get<{receipt:Receipt}>(orgId+'/receipts/'+selected+'/',c.signal).then(r=>{if(!c.signal.aborted)setReceipt(r.receipt)}).catch(e=>{if(!c.signal.aborted)setError(e.message)})}else{setRows(null);Promise.all([get<Data>(orgId+'/',c.signal),get<Page<Receipt>>(orgId+'/receipts/?page='+page,c.signal)]).then(([d,r])=>{if(!c.signal.aborted){setData(d);setRows(r)}}).catch(e=>{if(!c.signal.aborted)setError(e.message)})}return()=>c.abort()},[orgId,page,selected])
 if(selected)return <div className="client-billing-preview"><div className="receipt-toolbar billing-no-print"><button className="org-outline" onClick={()=>{setSelected('');setReceipt(null)}}><ArrowLeft size={18}/> Retour</button><button className="auth-primary" disabled={!receipt} onClick={()=>window.print()}><Printer size={18}/> Imprimer</button></div>{error?<p role="alert">{error}</p>:receipt?<ReceiptDocument receipt={receipt}/>:<p role="status">Chargement du reçu…</p>}</div>
 return <div className="client-billing"><section className="org-card"><h2><Wallet size={20}/> Mon abonnement</h2>{error&&<p role="alert">{error}</p>}{data?<><div className="org-hero"><div><p>{labels[data.subscription.access]||data.subscription.access}</p><h2>{data.subscription.plan||'Aucune formule'}</h2><span>Échéance : {date(data.subscription.ends_at)}</span></div><CalendarClock size={32}/></div><p>Paiement en espèces auprès de WariMara. Activation manuelle uniquement.</p>{data.trial_days>0&&!data.trial_used&&<p>Essai gratuit de {data.trial_days} jours disponible sur demande, sous réserve d’approbation.</p>}<h2>Utilisation et limites</h2><div className="receipt-fields">{([['employees','Employés'],['roles','Rôles'],['kiosks','Kiosques (P06)']] as const).map(([k,label])=><div key={k}><dt>{label}</dt><dd>{data.usage[k]} / {data.limits[k]??'Illimité'}</dd></div>)}</div>{data.reminders.filter(r=>r.ends_at===data.subscription.ends_at).map(r=><div className="org-notice" key={r.kind+r.ends_at}><CalendarClock size={18}/><p>{r.kind==='expired'?'Abonnement expiré':r.kind==='day1'?'Échéance sous 24 h':'Échéance sous 7 jours'} · {date(r.ends_at)}</p></div>)}</>:!error&&<p>Chargement…</p>}</section>{data&&<section className="org-card"><h2>Formules disponibles</h2>{data.plans.map(p=><div className="org-role" key={p.id}><div><strong>{p.name}</strong><small>{money(p.monthly_price)} / mois · {money(p.annual_price)} / an</small><small>Employés : {p.max_employees??'Illimité'} · Rôles : {p.max_roles??'Illimité'} · Kiosques : {p.max_kiosks??'Illimité'}</small></div></div>)}</section>}<section className="org-card"><h2>Mes encaissements</h2>{rows?.items.map(r=><div className="org-role" key={r.id}><div><strong>{money(r.amount)}</strong><small className="billing-reference-label">{r.reference}</small><small>{r.plan} · {date(r.received_at)} · {r.refund?'Remboursé':r.activated?'Activé':'À activer'}</small></div><button className="org-outline" onClick={()=>{setSelected(r.id);window.scrollTo(0,0)}}>Voir le reçu</button></div>)}{rows&&!rows.total&&<p>Aucun encaissement.</p>}{rows&&<div className="org-pagination"><button disabled={rows.page<=1} onClick={()=>setPage(rows.page-1)} aria-label="Page précédente"><ChevronLeft size={18}/></button><span>{rows.page} / {rows.pages}</span><button disabled={rows.page>=rows.pages} onClick={()=>setPage(rows.page+1)} aria-label="Page suivante"><ChevronRight size={18}/></button></div>}</section></div>
}


def test_trial_only_formula_has_no_cash_payment_and_immutable_type(client):
    c,u,org,p=setup_billing(client)
    data={"name":"Gratuit","monthly_price":0,"annual_price":0,"trial_only":True,"max_employees":1}
    assert send(client,"plans/create/",{**data,"trial_only":False}).status_code==400
    assert send(client,"plans/create/",{**data,"monthly_price":1}).status_code==400
    response=send(client,"plans/create/",data)
    assert response.status_code==200
    free=Plan.objects.get(pk=response.json()["plan"]["id"])
    assert free.trial_only and free.max_employees==1
    assert send(client,f"plans/{free.pk}/",{**data,"trial_only":False,"monthly_price":1,"annual_price":12}).status_code==409
    assert send(client,"receipts/collect/",body(org,free,amount=1)).status_code==404
    assert send(client,"receipts/collect/",body(org,free,amount=0)).status_code==400
    assert send(client,"policy/save/",{"trial_days":14,"trial_plan":str(free.pk)}).status_code==200
    assert send(client,"trial/grant/",{"organization_id":str(org.pk)}).status_code==201
    assert access_data(org)["access"]=="trial"
    assert not CashReceipt.objects.exists()
    assert all(x["id"]!=str(free.pk) for x in c.get(f"/api/v1/billing/{org.pk}/").json()["plans"])
