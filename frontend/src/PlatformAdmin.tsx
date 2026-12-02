import {useEffect,useRef,useState} from 'react'
import type {FormEvent} from 'react'
import {ArrowRight,Building2,CheckCircle2,ChevronLeft,ChevronRight,Clock3,Eye,EyeOff,History,LayoutDashboard,LockKeyhole,LogOut,RefreshCw,Search,ShieldCheck,UsersRound,UserX,Wallet} from 'lucide-react'
import {normalizePhone} from './auth'
import {platformRequest,PlatformError} from './platform'
import type {Admin,AdminSession,Stats,Customer,Organization,Event,Page} from './platform'
import './platform.css'

type Tab='dashboard'|'customers'|'organizations'|'audit'
type Row=Customer|Organization|Event
const tabs=[{id:'dashboard',label:'Accueil',icon:LayoutDashboard},{id:'customers',label:'Clients',icon:UsersRound},{id:'organizations',label:'Organisations',icon:Building2},{id:'audit',label:'Sécurité',icon:History}] as const
const events:Record<string,string>={'login.success':'Connexion administrateur','login.denied':'Connexion refusée','logout':'Déconnexion','customers.read':'Consultation des clients','organizations.read':'Consultation des organisations'}
const date=(v:string)=>new Date(v).toLocaleString('fr-FR',{timeZone:'Africa/Bamako'})
const kind=(v:string)=>v==='owner'?'Propriétaire':'Agent indépendant'
function Brand(){return <div className="pa-brand"><img src="/warimara.svg" width="44" height="44" alt=""/><div><strong>Wari<span>Mara</span></strong><small>Administration de la plateforme</small></div></div>}
export default function PlatformAdmin(){
  const [admin,setAdmin]=useState<Admin|null>(null)
  const [session,setSession]=useState<AdminSession|null>(null)
  const [initial,setInitial]=useState(true)
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  const [show,setShow]=useState(false)
  const [tab,setTab]=useState<Tab>('dashboard')
  const [query,setQuery]=useState('')
  const [page,setPage]=useState(1)
  const [revision,setRevision]=useState(0)
  const [stats,setStats]=useState<Stats|null>(null)
  const [rows,setRows]=useState<Page<Row>|null>(null)
  const [loading,setLoading]=useState(false)
  const lock=useRef(false)
  async function restore(){
    setInitial(true);setError('')
    try{const s=await platformRequest<AdminSession>('session/');setSession(s);setAdmin(s.admin)}
    catch(e){setError(e instanceof Error?e.message:'Connexion indisponible.')}
    finally{setInitial(false)}
  }
  useEffect(()=>{void restore()},[])
  function expire(){setAdmin(null);setStats(null);setRows(null);setSession(null);setError('Session terminée. Reconnectez-vous.');setTab('dashboard');setQuery('');setPage(1)}
  useEffect(()=>{
    if(!admin)return
    const controller=new AbortController()
    setLoading(true);setError('');setRows(null);setStats(null)
    const timer=window.setTimeout(async()=>{
      try{
        if(tab==='dashboard'){
          const result=await platformRequest<Stats>('dashboard/',undefined,controller.signal)
          if(!controller.signal.aborted)setStats(result)
        }else{
          const params=new URLSearchParams({q:query,page:String(page)})
          const result=await platformRequest<Page<Row>>(tab+'/?'+params.toString(),undefined,controller.signal)
          if(!controller.signal.aborted)setRows(result)
        }
      }catch(e){
        if(!controller.signal.aborted){
          if(e instanceof PlatformError&&(e.status===401||e.status===403)){expire();void platformRequest<AdminSession>('session/').then(setSession).catch(()=>{});}
          else setError(e instanceof Error?e.message:'Chargement impossible.')
        }
      }finally{if(!controller.signal.aborted)setLoading(false)}
    },tab==='dashboard'?0:200)
    return()=>{controller.abort();window.clearTimeout(timer)}
  },[admin,tab,query,page,revision])
  useEffect(()=>{
    if(!admin)return
    let stopped=false
    const timer=window.setInterval(()=>{platformRequest<AdminSession>('session/').then(s=>{if(!stopped&&!s.admin){expire();setSession(s)}}).catch(()=>{if(!stopped){setStats(null);setRows(null);setError('Connexion indisponible. Actualisez pour vérifier la session.')}})},15000)
    return()=>{stopped=true;window.clearInterval(timer)}
  },[admin])
  async function signIn(e:FormEvent<HTMLFormElement>){
    e.preventDefault();if(lock.current)return
    lock.current=true;setBusy(true);setError('')
    const data=new FormData(e.currentTarget)
    try{const s=await platformRequest<AdminSession>('login/',{phone:normalizePhone(String(data.get('phone')||'')),password:String(data.get('password')||''),otp:String(data.get('otp')||'')});if(!s.admin)throw Error('Accès refusé.');setAdmin(s.admin);setShow(false);setTab('dashboard')}
    catch(e){setError(e instanceof Error?e.message:'Accès refusé.')}
    finally{setBusy(false);lock.current=false}
  }
  async function signOut(){
    if(lock.current)return
    lock.current=true;setBusy(true);setError('')
    try{await platformRequest('logout/',{});setAdmin(null);setStats(null);setRows(null);setTab('dashboard');setQuery('');setPage(1);setSession({admin:null,csrf_token:'',configured:true})}
    catch(e){setError(e instanceof Error?e.message:'Déconnexion impossible.')}
    finally{setBusy(false);lock.current=false}
  }
  function select(next:Tab){setTab(next);setPage(1);setQuery('')}
  if(initial)return <div className="boot-screen" role="status"><img src="/warimara.svg" width="88" height="88" alt=""/><p className="boot-name">Wari<span>Mara</span></p><p className="boot-status"><span className="boot-spinner"/>Chargement…</p></div>
  if(!admin)return <div className="pa-login"><div className="pa-login-hero"><Brand/><div><ShieldCheck size={54} strokeWidth={1.2}/><h1>Votre plateforme.<br/><em>En toute sécurité.</em></h1><p>Un espace réservé à l’administration WariMara.</p></div></div><section className="pa-login-card"><div className="auth-state-icon"><ShieldCheck size={28}/></div><p className="auth-kicker">Accès réservé</p><h1>Administration</h1><p className="auth-intro">Connectez-vous avec votre compte privilégié et votre code de sécurité.</p>{error&&<div className="auth-feedback error" role="alert">{error}</div>}
  {session?.occupied?<><p className="auth-intro">Une session client est ouverte. Déconnectez-vous depuis votre espace client.</p><a className="auth-primary" href="/">Espace client <ArrowRight size={18}/></a></>:session?.configured===false?<><p className="auth-intro">Le secret administrateur doit être configuré depuis le serveur.</p><button className="auth-secondary" onClick={restore}>Actualiser</button></>:<form className="auth-form" onSubmit={signIn}><label>Numéro de téléphone<input name="phone" type="tel" autoComplete="username" placeholder="+223 70 00 00 00" required maxLength={24} disabled={busy}/></label><div className="auth-field"><label htmlFor="pa-password">Mot de passe</label><div className="auth-password"><input id="pa-password" name="password" type={show?'text':'password'} autoComplete="current-password" required maxLength={128} disabled={busy}/><button type="button" aria-label={show?'Masquer':'Afficher'} onClick={()=>setShow(v=>!v)} disabled={busy}>{show?<EyeOff size={19}/>:<Eye size={19}/>}</button></div></div><label>Code d’authentification<input name="otp" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} required disabled={busy} placeholder="000000"/></label><button className="auth-primary" disabled={busy}>{busy?'Connexion…':'Se connecter'} <ArrowRight size={18}/></button></form>}
  <p className="auth-caption"><LockKeyhole size={16}/> Double authentification obligatoire.</p></section></div>
  return <div className="pa-shell"><header className="pa-header"><Brand/><button className="pa-icon" aria-label="Actualiser" onClick={()=>setRevision(v=>v+1)} disabled={loading||busy}><RefreshCw size={20}/></button><button className="pa-icon" aria-label="Se déconnecter" onClick={signOut} disabled={busy}><LogOut size={20}/></button></header><nav className="pa-nav" aria-label="Navigation administration">{tabs.map(({id,label,icon:Icon})=><button key={id} aria-current={tab===id?'page':undefined} onClick={()=>select(id)}><Icon size={21}/><span>{label}</span></button>)}</nav><main className="pa-main"><div className="pa-heading"><div><p className="auth-kicker">Administration WariMara</p><h1>{tab==='dashboard'?'Vue d’ensemble':tabs.find(t=>t.id===tab)?.label}</h1><p>Bienvenue, {admin.name}</p></div><span className="pa-secure"><ShieldCheck size={17}/> Session protégée</span></div>{error&&<div className="auth-feedback error" role="alert">{error}</div>}{tab==='dashboard'?<>
  <section className="pa-hero"><div><p>Gestion de la plateforme</p><h2>WariMara Admin</h2><span>Suivez les inscriptions et les organisations.</span></div><ShieldCheck size={46} strokeWidth={1.3}/></section>
  {loading?<p role="status">Chargement des indicateurs…</p>:stats&&<div className="pa-metrics">{[{label:'Clients inscrits',value:stats.customers,icon:UsersRound,style:'green'},{label:'Organisations',value:stats.organizations,icon:Building2,style:'blue'},{label:'Téléphones vérifiés',value:stats.verified,icon:CheckCircle2,style:'green'},{label:'Non vérifiés',value:stats.unverified,icon:Clock3,style:'gold'},{label:'Comptes désactivés',value:stats.disabled,icon:UserX,style:'red'}].map(({label,value,icon:Icon,style})=><section key={label} className="pa-card pa-metric"><span className={'pa-metric-icon '+style}><Icon size={22}/></span><small>{label}</small><strong>{value.toLocaleString('fr-FR')}</strong></section>)}</div>}
  <section className="pa-card pa-note"><Wallet size={25}/><div><h2>Abonnements et encaissements</h2><p>Le module sera disponible en P05. Paiement en espèces uniquement ; aucune activation automatique.</p></div></section></>:<section className="pa-card"><div className="pa-list-head"><h2>{tab==='customers'?'Annuaire des clients':tab==='organizations'?'Annuaire des organisations':'Journal de sécurité'}</h2><small>{rows?rows.total+' résultat(s)':''}</small></div><div className="pa-search"><Search size={19}/><input type="search" aria-label="Rechercher" placeholder={tab==='audit'?'Rechercher une action':'Rechercher par nom ou activité'} value={query} maxLength={120} onChange={e=>{setQuery(e.target.value);setPage(1)}}/></div>
  {loading?<p role="status">Chargement…</p>:rows&&<>{rows.items.length?rows.items.map(row=><article className="pa-row" key={row.id}>{tab==='customers'?(()=>{const c=row as Customer;return <><div><strong>{c.name||'Client'}</strong><small>{c.activity} · {kind(c.kind)}</small><small>{c.phone}</small></div><div className="pa-labels"><span className={c.verified?'yes':'pending'}>{c.verified?'Téléphone vérifié':'Non vérifié'}</span><span>{c.mfa?'2FA activée':'2FA non activée'}</span><span>{c.enabled?'Compte autorisé à se connecter':'Compte désactivé'}</span></div></>})():tab==='organizations'?(()=>{const o=row as Organization;return <><div><strong>{o.name}</strong><small>{kind(o.kind)} · {o.founder}</small><small>{o.members} membre(s)</small></div><span className="pa-pending">Abonnement en attente</span></>})():<><div><strong>{events[(row as Event).action]||(row as Event).action}</strong><small>{(row as Event).actor||'Non authentifié'}</small></div><small>{date((row as Event).date)}</small></>}</article>):<p>Aucun résultat.</p>}<div className="pa-pages"><button className="org-outline" aria-label="Page précédente" disabled={rows.page<=1} onClick={()=>setPage(rows.page-1)}><ChevronLeft size={18}/></button><span>Page {rows.page} / {rows.pages}</span><button className="org-outline" aria-label="Page suivante" disabled={rows.page>=rows.pages} onClick={()=>setPage(rows.page+1)}><ChevronRight size={18}/></button></div></>}</section>}</main></div>
}
