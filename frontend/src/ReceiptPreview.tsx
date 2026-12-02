import {useEffect,useRef} from 'react'
import {ArrowLeft,Printer,FileText,ShieldCheck,Banknote,RefreshCw} from 'lucide-react'
import {platformRequest} from './platform'

export type Receipt={id:string;reference:string;organization_id:string;organization:string;plan:string;months:number;amount:number;method:'cash';received_at:string;received_by:string;activated:boolean;starts_at:string|null;ends_at:string|null;refund?:{amount:number;reason:string;date:string}|null}
const money=(n:number)=>n.toLocaleString('fr-FR')+' FCFA'
const date=(s:string|null)=>s?new Date(s).toLocaleString('fr-FR',{timeZone:'Africa/Bamako'}):'—'

export async function fetchReceipt(id:string,signal?:AbortSignal){
 const result=await platformRequest<{receipt:Receipt}>('billing/receipts/'+encodeURIComponent(id)+'/',undefined,signal)
 if(!result.receipt||result.receipt.id!==id)throw new Error('Reçu introuvable ou réponse incorrecte.')
 return result.receipt
}

export function ReceiptDocument({receipt:r}:{receipt:Receipt}){
 const entries=[['Organisation',r.organization],['Formule',r.plan],['Durée',r.months===12?'1 an':r.months+' mois'],['Mode de paiement','Espèces'],['Encaissé le',date(r.received_at)],['Enregistré par',r.received_by||'Administration']]
 return <article className="billing-print" aria-label="Document du reçu">
   <header className="receipt-document-head"><div className="receipt-brand"><img src="/warimara.svg" width="48" height="48" alt=""/><div><strong>Wari<span>Mara</span></strong><small>Votre argent, bien géré.</small></div></div><div className="receipt-doc-type"><FileText size={23}/><span>Reçu d’encaissement</span></div></header>
   <div className="receipt-reference"><span>N° de reçu</span><strong>{r.reference}</strong></div>
   <div className="receipt-amount"><div><span>Montant reçu en espèces</span><strong>{money(r.amount)}</strong></div><Banknote size={35} strokeWidth={1.5}/></div>
   <dl className="receipt-fields">{entries.map(([name,value])=><div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl>
   <section className="receipt-period"><div className="receipt-period-head"><h3><ShieldCheck size={18}/> Abonnement</h3><span className={r.activated?'receipt-activated':'receipt-pending'}>{r.refund?'Remboursé':r.activated?'Activation enregistrée':'En attente d’activation'}</span></div>{r.refund?<p>Espèces restituées : {money(r.refund.amount)} · {date(r.refund.date)}. Motif : {r.refund.reason}. Ce reçu ne donne plus de droits.</p>:r.activated?<dl className="receipt-fields"><div><dt>Début de période</dt><dd>{date(r.starts_at)}</dd></div><div><dt>Fin de période</dt><dd>{date(r.ends_at)}</dd></div></dl>:<p>L’encaissement est enregistré. L’activation reste manuelle.</p>}</section>
   <footer className="receipt-footer"><strong>Merci de votre confiance.</strong><small>Reçu des frais d’abonnement WariMara, distinct des opérations Mobile Money. Conservez cette référence.</small></footer>
 </article>
}

type Props={receipt:Receipt|null;loading:boolean;error:string;success:string;busy:boolean;confirming:boolean;onBack:()=>void;onRetry:()=>void;onConfirm:()=>void;onCancel:()=>void;onActivate:()=>void}
export function ReceiptPreview({receipt,loading,error,success,busy,confirming,onBack,onRetry,onConfirm,onCancel,onActivate}:Props){
 const heading=useRef<HTMLHeadingElement>(null)
 useEffect(()=>{heading.current?.focus({preventScroll:true})},[])
 return <>
 <div className="receipt-toolbar billing-no-print"><button type="button" className="org-outline" disabled={busy} onClick={onBack}><ArrowLeft size={18}/> Retour aux encaissements</button><button type="button" className="auth-primary" disabled={!receipt||busy} onClick={()=>window.print()}><Printer size={18}/> Imprimer le reçu</button></div>
 <div className="receipt-intro billing-no-print"><h2 ref={heading} tabIndex={-1}>Aperçu du reçu</h2><p>Vérifiez le document avant de l’imprimer ou de l’enregistrer en PDF depuis le navigateur.</p></div>
 {error&&<div className="auth-feedback error billing-no-print" role="alert">{error}{!receipt&&<button className="org-outline" onClick={onRetry}><RefreshCw size={16}/> Réessayer</button>}</div>}
 {success&&<div className="auth-feedback success billing-no-print" role="status">{success}</div>}
 {loading&&<div className="pa-card billing-no-print" role="status">Chargement du reçu…</div>}
 {receipt&&<ReceiptDocument receipt={receipt}/>}
 {receipt&&!receipt.activated&&!receipt.refund&&<section className="pa-card billing-no-print receipt-actions"><h2>Activation de l’abonnement</h2><p>Le paiement ne donne pas automatiquement accès aux modules professionnels.</p>{!confirming?<button className="auth-primary pa-compact-button" disabled={busy} onClick={onConfirm}>Activer manuellement</button>:<div className="pa-confirm"><p>Confirmer l’activation de cette période payée ? Un renouvellement prolonge la dernière échéance.</p><div className="pa-confirm-actions"><button className="org-outline" disabled={busy} onClick={onCancel}>Annuler</button><button className="auth-primary" disabled={busy} onClick={onActivate}>{busy?'Activation…':'Confirmer l’activation'}</button></div></div>}</section>}
 </>
}
