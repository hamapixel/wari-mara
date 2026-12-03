import {useEffect,useRef,useState} from 'react'
import {ArrowLeftRight,Wallet,ChevronDown,ChevronLeft,ChevronRight,ShieldCheck} from 'lucide-react'
import {orgRequest} from './organizations'
import type {Organization} from './organizations'
import type {Kiosk} from './KioskPanel'
import {OperatorLogo} from './MobileMoneyPanel'
import type {MobileAccount,Directory} from './MobileMoneyPanel'
import {cashMoney,cashDate,parseAmount} from './cash'
import type {CashCurrent} from './cash'
export const fundingLabels={cash_supply:'Apport d’espèces',electronic_supply:'Acheter du solde électronique',cash_exchange:'Convertir en espèces',cash_transfer:'Transférer des espèces',electronic_transfer:'Transférer du solde électronique'} as const
type Kind=keyof typeof fundingLabels
const transfer=(kind:Kind)=>kind==='cash_transfer'||kind==='electronic_transfer'
type Page<T>={items:T[];page:number;pages:number;total:number}
type Movement={id:string;reference:string;kind:Kind|'electronic_grant';amount:number;source_kiosk:string;destination_kiosk:string;source_account:string|null;destination_account:string|null;reason:string;external_reference:string;actor:string;date:string;balances:Record<string,{before:number;after:number}>}
type Snapshot={path:string;body:Record<string,unknown>;preview:{label:string;before:number;after:number}[]}
const balanceLabels:Record<string,string>={source_cash:'Espèces source',destination_cash:'Espèces destination',source_electronic:'Électronique source',destination_electronic:'Électronique destination'}
export function fundingPreview(kind:Kind,n:number,cash:number,destinationCash:number,sourceElectronic:number,destinationElectronic:number){
 const legs:{label:string;before:number;after:number}[]=[]
 const add=(key:string,before:number,delta:number)=>legs.push({label:balanceLabels[key],before,after:before+delta})
 if(kind==='electronic_supply'||kind==='cash_transfer')add('source_cash',cash,-n)
 if(kind==='cash_supply'||kind==='cash_exchange'||kind==='cash_transfer')add('destination_cash',destinationCash,n)
 if(kind==='cash_exchange'||kind==='electronic_transfer')add('source_electronic',sourceElectronic,-n)
 if(kind==='electronic_supply'||kind==='electronic_transfer')add('destination_electronic',destinationElectronic,n)
 return {legs,valid:Number.isSafeInteger(n)&&n>0&&legs.every(l=>Number.isSafeInteger(l.after)&&l.after>=0&&l.after<=999999999999)}
}
function Pager({page,pages,onChange,disabled}:{page:number;pages:number;onChange:(n:number)=>void;disabled?:boolean}){return pages>1?<div className="kiosk-pages"><button type="button" className="org-outline" disabled={disabled||page<=1} onClick={()=>onChange(page-1)} aria-label="Page précédente"><ChevronLeft size={16}/></button><span>{page} / {pages}</span><button type="button" className="org-outline" disabled={disabled||page>=pages} onClick={()=>onChange(page+1)} aria-label="Page suivante"><ChevronRight size={16}/></button></div>:null}
function WalletPicker({base,label,value,onSelect,disabled}:{base:string;label:string;value:MobileAccount|null;onSelect:(a:MobileAccount|null)=>void;disabled:boolean}){
 const [data,setData]=useState<Directory|null>(null),[page,setPage]=useState(1),[error,setError]=useState('')
 useEffect(()=>{const c=new AbortController();setData(null);setError('');orgRequest<Directory>(base+'mobile-money/?state=active&page='+page,undefined,c.signal).then(r=>{if(!c.signal.aborted)setData(r)}).catch(e=>{if(!c.signal.aborted)setError(e.message)});return()=>c.abort()},[base,page])
 return <div className="funding-picker"><strong>{label}</strong>{error&&<p role="alert">{error}</p>}{data?<><div className="operation-account-grid">{data.accounts.map(a=><button type="button" className="operation-account" key={a.id} aria-pressed={value?.id===a.id} disabled={disabled||a.current_balance===undefined} onClick={()=>onSelect(a)}><OperatorLogo operator={a.operator}/><span><strong>{a.name}</strong><small>{a.reference} · {a.phone}</small><strong>{a.current_balance===undefined?'Indisponible':cashMoney(a.current_balance)}</strong></span></button>)}</div>{!data.accounts.length&&<p>Aucun compte actif.</p>}<Pager page={data.page} pages={data.pages} disabled={disabled} onChange={p=>{setPage(p);onSelect(null)}}/></>:!error&&<p>Chargement des comptes…</p>}</div>
}
export function FundingPanel({org,kiosk,revision,visible,onChanged}:{org:Organization;kiosk:Kiosk;revision:number;visible:boolean;onChanged:()=>void}){
 const base=org.id+'/kiosks/'+kiosk.id+'/',root=org.id+'/kiosks/'
 const [expanded,setExpanded]=useState(false),[kind,setKind]=useState<Kind|null>(null),[current,setCurrent]=useState<CashCurrent|null>(null),[other,setOther]=useState<CashCurrent|null>(null),[dest,setDest]=useState<Kiosk|null>(null),[kiosks,setKiosks]=useState<Page<Kiosk>|null>(null),[kp,setKp]=useState(1),[src,setSrc]=useState<MobileAccount|null>(null),[dst,setDst]=useState<MobileAccount|null>(null),[amount,setAmount]=useState(''),[reason,setReason]=useState(''),[reference,setReference]=useState(''),[requestId,setRequestId]=useState(''),[confirm,setConfirm]=useState<Snapshot|null>(null),[history,setHistory]=useState<Page<Movement>|null>(null),[page,setPage]=useState(1),[refresh,setRefresh]=useState(0),[busy,setBusy]=useState(false),[error,setError]=useState(''),[success,setSuccess]=useState('')
 const lock=useRef(false)
 const canSupply=org.permissions.includes('replenishment.create')&&kiosk.active
 const canTransfer=org.founder&&org.permissions.includes('transfer.create')&&kiosk.active
 const targetBase=dest?root+dest.id+'/':base
 useEffect(()=>{if(!expanded||!visible)return;const c=new AbortController();setCurrent(null);orgRequest<CashCurrent>(base+'cash/',undefined,c.signal).then(r=>{if(!c.signal.aborted)setCurrent(r)}).catch(e=>{if(!c.signal.aborted)setError(e.message)});return()=>c.abort()},[base,expanded,visible,revision,refresh])
 useEffect(()=>{if(!expanded||!visible||kind)return;const c=new AbortController();setHistory(null);orgRequest<Page<Movement>>(base+'funding/?page='+page,undefined,c.signal).then(r=>{if(!c.signal.aborted)setHistory(r)}).catch(e=>{if(!c.signal.aborted)setError(e.message)});return()=>c.abort()},[base,expanded,visible,kind,page,refresh,revision])
 useEffect(()=>{if(!kind||!transfer(kind)||!visible)return;const c=new AbortController();setKiosks(null);orgRequest<Page<Kiosk>>(root+'?state=active&page='+kp,undefined,c.signal).then(r=>{if(!c.signal.aborted)setKiosks(r)}).catch(e=>{if(!c.signal.aborted)setError(e.message)});return()=>c.abort()},[root,kp,kind,visible,refresh])
 useEffect(()=>{setOther(null);if(!dest||!visible||!kind||!transfer(kind))return;const c=new AbortController();orgRequest<CashCurrent>(targetBase+'cash/',undefined,c.signal).then(r=>{if(!c.signal.aborted)setOther(r)}).catch(e=>{if(!c.signal.aborted)setError(e.message)});return()=>c.abort()},[dest,targetBase,kind,visible,refresh,revision])
 function begin(k:Kind){if(lock.current)return;setKind(k);setDest(null);setSrc(null);setDst(null);setKp(1);setAmount('');setReason('');setReference('');setConfirm(null);setRequestId(crypto.randomUUID());setError('');setSuccess('')}
 function reset(){setKind(null);setConfirm(null);setError('')}
 function prepare(){
  if(!kind||!current?.session||current.session.status!=='open')throw Error('Ouvrez la caisse source.')
  if(transfer(kind)&&(!canTransfer||!dest||other?.session?.status!=='open'))throw Error('Choisissez un autre kiosque avec une caisse ouverte.')
  if(!transfer(kind)&&!canSupply)throw Error('Autorisation insuffisante.')
  const a=current.session,b=transfer(kind)?other!.session!:a
  const n=parseAmount(amount)
  if(reason.trim().length<5)throw Error('Indiquez la provenance ou le motif (5 caractères minimum).')
  if((kind==='cash_exchange'||kind==='electronic_transfer')&&(!src||src.current_balance===undefined||src.version===undefined))throw Error('Choisissez le compte source.')
  if((kind==='electronic_supply'||kind==='electronic_transfer')&&(!dst||dst.current_balance===undefined||dst.version===undefined))throw Error('Choisissez le compte destinataire.')
  if(kind==='electronic_transfer'&&src?.operator!==dst?.operator)throw Error('Les comptes doivent appartenir au même opérateur.')
  const p=fundingPreview(kind,n,a.expected,b.expected,src?.current_balance??0,dst?.current_balance??0)
  if(!p.valid)throw Error('Montant invalide, fonds insuffisants ou plafond atteint.')
  const body:Record<string,unknown>={kind,amount:n,reason:reason.trim(),external_reference:reference.trim(),request_id:requestId,session_id:a.id,session_version:a.version}
  if(transfer(kind)){body.destination_kiosk=dest!.id;body.destination_session_id=b.id;body.destination_session_version=b.version}
  if(src){body.source_account=src.id;body.source_account_version=src.version}
  if(dst){body.destination_account=dst.id;body.destination_account_version=dst.version}
  setConfirm({path:base+'funding/'+(transfer(kind)?'transfer/':'replenish/'),body,preview:p.legs});setError('')
 }
 async function save(){if(!confirm||lock.current||!visible)return;lock.current=true;setBusy(true);setError('');try{const r=await orgRequest<{movement:Movement}>(confirm.path,confirm.body);setSuccess('Mouvement enregistré · '+r.movement.reference);setKind(null);setConfirm(null);setPage(1);setRefresh(v=>v+1);onChanged()}catch(e){setError((e instanceof Error?e.message:'Enregistrement impossible.')+' Vérifiez le journal avant une nouvelle saisie.');setConfirm(null);setSrc(null);setDst(null);setRefresh(v=>v+1)}finally{lock.current=false;setBusy(false)}}
 return <section className="org-card funding-panel"><button type="button" className="org-outline funding-heading" aria-expanded={expanded} disabled={busy} onClick={()=>setExpanded(v=>!v)}><Wallet size={20}/><span>Réapprovisionnement et transferts</span><ChevronDown size={18}/></button>{expanded&&<><p>Fonds du kiosque · enregistrez uniquement les mouvements réellement effectués et reçus.</p>{error&&<div className="auth-feedback error" role="alert">{error}</div>}{success&&<div className="auth-feedback success" role="status">{success}</div>}
 {kind?<form className="auth-form org-edit" onSubmit={e=>{e.preventDefault();if(!confirm&&!busy)try{prepare()}catch(err){setError(err instanceof Error?err.message:'Vérifiez les informations.')}}}><button type="button" className="org-outline" disabled={busy} onClick={reset}>Retour au journal</button><h2>{fundingLabels[kind]}</h2>{transfer(kind)&&<><label>Kiosque destinataire<select required value={dest?.id||''} disabled={busy||!!confirm} onChange={e=>{setDest(kiosks?.items.find(k=>k.id===e.target.value)||null);setDst(null)}}><option value="">Choisir le kiosque</option>{kiosks?.items.filter(k=>k.id!==kiosk.id).map(k=><option key={k.id} value={k.id}>{k.reference} · {k.name}</option>)}</select></label>{kiosks&&<Pager page={kiosks.page} pages={kiosks.pages} disabled={busy||!!confirm} onChange={p=>{setKp(p);setDest(null);setDst(null)}}/>}{dest&&<p>{other?.session?.status==='open'?'Espèces attendues destination : '+cashMoney(other.session.expected):'Caisse destinataire non ouverte ou chargement.'}</p>}</>}
 {(kind==='cash_exchange'||kind==='electronic_transfer')&&<WalletPicker key={base+refresh+revision} base={base} label="Compte source" value={src} onSelect={setSrc} disabled={busy||!!confirm}/>}
 {(kind==='electronic_supply'||(kind==='electronic_transfer'&&dest))&&<WalletPicker key={targetBase+refresh+revision} base={targetBase} label="Compte destinataire" value={dst} onSelect={setDst} disabled={busy||!!confirm}/>}
 <label>Montant (FCFA)<input required inputMode="numeric" maxLength={12} value={amount} disabled={busy||!!confirm} onChange={e=>setAmount(e.target.value)} placeholder="0"/></label><label>Provenance / motif<textarea required minLength={5} maxLength={300} disabled={busy||!!confirm} value={reason} onChange={e=>setReason(e.target.value)}/></label><label>Référence externe (facultative)<input maxLength={100} disabled={busy||!!confirm} value={reference} onChange={e=>setReference(e.target.value)}/></label>
 {kind==='cash_supply'&&<p>Ne saisissez pas également cet apport dans Ajouter des fonds.</p>}{(kind==='electronic_supply'||kind==='cash_exchange')&&<p>Conversion à montant égal, sans frais. Les frais éventuels ne sont pas inclus dans ce mouvement.</p>}
 {confirm?<div className="org-confirm-inline"><strong>Vérifiez les soldes après enregistrement</strong>{confirm.preview.map(l=><p key={l.label}>{l.label} : {cashMoney(l.before)} → <strong>{cashMoney(l.after)}</strong></p>)}<p>Confirmez seulement si les fonds ont effectivement été remis et reçus.</p><button type="button" className="org-outline" disabled={busy} onClick={()=>setConfirm(null)}>Modifier</button><button type="button" className="auth-primary" disabled={busy} onClick={()=>void save()}>{busy?'Enregistrement…':'Confirmer définitivement'}</button></div>:<button className="auth-primary" disabled={busy||current?.session?.status!=='open'}>Vérifier le mouvement</button>}</form>:<>
 {current?.session?.status==='open'?<div className="cash-hero"><div><small>Espèces attendues selon le journal</small><strong>{cashMoney(current.session.expected)}</strong></div><ShieldCheck size={25}/></div>:<p className="cash-warning">Caisse ouverte nécessaire pour les nouveaux mouvements.</p>}
 <div className="funding-actions">{(Object.keys(fundingLabels) as Kind[]).filter(k=>transfer(k)?canTransfer:canSupply).map(k=><button type="button" className="org-outline" key={k} disabled={current?.session?.status!=='open'} onClick={()=>begin(k)}><ArrowLeftRight size={17}/>{fundingLabels[k]}</button>)}</div><h3>Journal des fonds</h3>{history?<><div className="operation-history">{history.items.map(m=><article className="operation-card" key={m.id}><strong>{m.kind==='electronic_grant'?'Alimentation électronique du patron':fundingLabels[m.kind]}</strong><small>{m.reference}</small><strong className="operation-amount">{cashMoney(m.amount)}</strong><small>{m.source_kiosk}{m.destination_kiosk!==m.source_kiosk?' → '+m.destination_kiosk:''} · {m.actor} · {cashDate(m.date)}</small>{m.source_account&&<small>Compte source : {m.source_account}</small>}{m.destination_account&&<small>Compte destination : {m.destination_account}</small>}<p>{m.reason}</p>{m.external_reference&&<small>Réf. : {m.external_reference}</small>}{Object.entries(m.balances).map(([key,l])=><small key={key}>{balanceLabels[key]} : {cashMoney(l.before)} → {cashMoney(l.after)}</small>)}</article>)}</div>{!history.total&&<p>Aucun mouvement enregistré.</p>}<Pager page={history.page} pages={history.pages} onChange={setPage}/></>:!error&&<p>Chargement du journal…</p>}</>}
 </>}</section>
}
