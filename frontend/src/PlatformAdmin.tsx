import {useEffect,useRef,useState} from 'react'
import type {FormEvent} from 'react'
import {ArrowRight,Building2,CheckCircle2,ChevronLeft,ChevronRight,Clock3,Eye,EyeOff,History,LayoutDashboard,LockKeyhole,LogOut,RefreshCw,Search,ShieldCheck,UsersRound,UserX,Wallet,ArrowUpRight,Activity,Smartphone,KeyRound,Bell,Settings,Sun,Moon} from 'lucide-react'
import {normalizePhone} from './auth'
import {platformRequest,PlatformError} from './platform'
import type {Admin,AdminSession,Stats,Customer,Organization,Event,Page} from './platform'
import './platform.css'
import { PlatformDetail } from './PlatformDetail'
import { BillingPanel, accessLabel } from './BillingPanel'
import { PlatformNotifications, PlatformPreferences, eventLabel } from './PlatformExtras'
import type { Theme, Preferences } from './platform'

type Tab='dashboard'|'customers'|'organizations'|'audit'|'notifications'|'settings'|'billing'
type Row=Customer|Organization|Event
const tabs=[{id:'dashboard',label:'Accueil',icon:LayoutDashboard},{id:'customers',label:'Clients',icon:UsersRound},{id:'organizations',label:'Organisations',icon:Building2},{id:'billing',label:'Abonnements',icon:Wallet},{id:'audit',label:'Sécurité',icon:History},{id:'settings',label:'Paramètres',icon:Settings}] as const
const events:Record<string,string>={'login.success':'Connexion administrateur','login.denied':'Connexion refusée','logout':'Déconnexion','customers.read':'Consultation des clients','organizations.read':'Consultation des organisations','mfa.rotated':'Clé de sécurité renouvelée','customer.detail':'Consultation de fiche client','organization.detail':'Consultation de fiche organisation','customer.suspended':'Compte client suspendu','customer.reactivated':'Compte client réactivé'}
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
  const [selected,setSelected]=useState<{kind:'customers'|'organizations';id:string}|null>(null)
  const [query,setQuery]=useState('')
  const [page,setPage]=useState(1)
  const [revision,setRevision]=useState(0)
  const [stats,setStats]=useState<Stats|null>(null)
  const [rows,setRows]=useState<Page<Row>|null>(null)
  const [loading,setLoading]=useState(false)
  const [theme,setTheme]=useState<Theme>('system')
  const [systemDark,setSystemDark]=useState(()=>window.matchMedia('(prefers-color-scheme: dark)').matches)
  const [unread,setUnread]=useState(0)
  const [reviewFilter,setReviewFilter]=useState('')
  const dark=theme==='dark'||(theme==='system'&&systemDark)
  const lock=useRef(false)
  useEffect(()=>{const media=window.matchMedia('(prefers-color-scheme: dark)');const changed=()=>setSystemDark(media.matches);media.addEventListener('change',changed);return()=>media.removeEventListener('change',changed)},[])
  useEffect(()=>{if(!admin){setTheme('system');setUnread(0);return}const controller=new AbortController();platformRequest<Preferences>('preferences/',undefined,controller.signal).then(p=>{if(!controller.signal.aborted)setTheme(p.theme)}).catch(()=>{});return()=>controller.abort()},[admin])
  useEffect(()=>{if(!admin)return;const controller=new AbortController();const poll=()=>platformRequest<{unread:number}>('notifications/count/',undefined,controller.signal).then(r=>{if(!controller.signal.aborted)setUnread(r.unread)}).catch(()=>{});void poll();const timer=window.setInterval(poll,20000);return()=>{controller.abort();window.clearInterval(timer)}},[admin,revision,tab])
  async function restore(){
    setInitial(true);setError('')
    try{const s=await platformRequest<AdminSession>('session/');setSession(s);setAdmin(s.admin)}
    catch(e){setError(e instanceof Error?e.message:'Connexion indisponible.')}
    finally{setInitial(false)}
  }
  useEffect(()=>{void restore()},[])
  function expire(){setSelected(null);setAdmin(null);setStats(null);setRows(null);setSession(null);setError('Session terminée. Reconnectez-vous.');setTab('dashboard');setQuery('');setPage(1)}
  useEffect(()=>{
    if(!admin||selected||tab==='notifications'||tab==='settings'||tab==='billing'){setLoading(false);return}
    const controller=new AbortController()
    setLoading(true);setError('');setRows(null);setStats(null)
    const timer=window.setTimeout(async()=>{
      try{
        if(tab==='dashboard'){
          const result=await platformRequest<Stats>('dashboard/',undefined,controller.signal)
          if(!controller.signal.aborted)setStats(result)
        }else{
          const params=new URLSearchParams({q:query,page:String(page)});if(tab==='customers'&&reviewFilter)params.set('review',reviewFilter)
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
  },[admin,tab,query,page,revision,selected,reviewFilter])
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
    try{await platformRequest('logout/',{});setAdmin(null);setSelected(null);setStats(null);setRows(null);setTab('dashboard');setQuery('');setPage(1);setSession({admin:null,csrf_token:'',configured:true})}
    catch(e){setError(e instanceof Error?e.message:'Déconnexion impossible.')}
    finally{setBusy(false);lock.current=false}
  }
  function select(next:Tab){setSelected(null);setTab(next);setPage(1);setQuery('');setReviewFilter('')}
  if(initial)return <div className="boot-screen" role="status"><img src="/warimara.svg" width="88" height="88" alt=""/><p className="boot-name">Wari<span>Mara</span></p><p className="boot-status"><span className="boot-spinner"/>Chargement…</p></div>
  if(!admin)return <div className="pa-login"><div className="pa-login-hero"><Brand/><div><div className="pa-login-art" aria-hidden="true"><svg viewBox="0 0 180 130" fill="none"><circle cx="90" cy="65" r="59" stroke="#ffffff" strokeOpacity=".14"/><circle cx="90" cy="65" r="43" stroke="#ffffff" strokeOpacity=".2"/><rect x="37" y="33" width="106" height="67" rx="16" fill="#ffffff" fillOpacity=".09" stroke="#ffffff" strokeOpacity=".4"/><path d="M52 53h30M52 64h18M52 76h25" stroke="#c9f0e2" strokeWidth="3" strokeLinecap="round"/><path d="M110 45 129 52v17c0 12-8 21-19 26-11-5-19-14-19-26V52Z" fill="#ffc328"/><path d="m101 69 7 7 12-14" stroke="#064e3b" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"/><circle cx="144" cy="23" r="5" fill="#36e5a2"/></svg></div><h1>Votre plateforme.<br/><em>En toute sécurité.</em></h1><p>Un espace réservé à l’administration WariMara.</p></div></div><section className="pa-login-card"><div className="auth-state-icon"><ShieldCheck size={28}/></div><p className="auth-kicker">Accès réservé</p><h1>Administration</h1><p className="auth-intro">Connectez-vous avec votre compte privilégié et votre code de sécurité.</p>{error&&<div className="auth-feedback error" role="alert">{error}</div>}
  {session?.configured===false?<><p className="auth-intro">Le secret administrateur doit être configuré depuis le serveur.</p><button className="auth-secondary" onClick={restore}>Actualiser</button></>:<form className="auth-form" onSubmit={signIn}><div className="auth-field"><label htmlFor="pa-phone">Numéro de téléphone</label><div className="auth-phone"><span aria-hidden="true"><span className="mali-flag"/>+223</span><input id="pa-phone" name="phone" type="tel" autoComplete="username" placeholder="70 00 00 00" required maxLength={24} disabled={busy}/></div></div><div className="auth-field"><label htmlFor="pa-password">Mot de passe</label><div className="auth-password"><input id="pa-password" name="password" type={show?'text':'password'} autoComplete="current-password" required maxLength={128} disabled={busy}/><button type="button" aria-label={show?'Masquer':'Afficher'} onClick={()=>setShow(v=>!v)} disabled={busy}>{show?<EyeOff size={19}/>:<Eye size={19}/>}</button></div></div><label>Code d’authentification<div className="pa-otp"><KeyRound size={19}/><input name="otp" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} required disabled={busy} placeholder="000000"/></div><small>Code à 6 chiffres de votre application TOTP.</small></label><button className="auth-primary" disabled={busy}>{busy?'Connexion…':'Se connecter'} <ArrowRight size={18}/></button></form>}
  <p className="auth-caption"><LockKeyhole size={16}/> Double authentification obligatoire.</p></section></div>
  return <div className={"pa-shell"+(dark?" pa-dark":"")}><header className="pa-header"><Brand/><button className="pa-icon pa-theme-toggle" aria-label={dark?"Mode clair":"Mode sombre"} onClick={async()=>{try{const p=await platformRequest<Preferences>("preferences/theme/",{theme:dark?"light":"dark"});setTheme(p.theme)}catch(e){setError(e instanceof Error?e.message:"Thème indisponible.")}}}>{dark?<Sun size={20}/>:<Moon size={20}/>}</button><button className="pa-icon pa-bell" aria-label={"Notifications, "+unread+" non lues"} onClick={()=>select("notifications")}><Bell size={20}/>{unread>0&&<span>{unread>99?"99+":unread}</span>}</button><button className="pa-icon" aria-label="Actualiser" onClick={()=>setRevision(v=>v+1)} disabled={loading||busy||Boolean(selected)}><RefreshCw size={20}/></button><button className="pa-icon" aria-label="Se déconnecter" onClick={signOut} disabled={busy}><LogOut size={20}/></button></header><nav className="pa-nav" aria-label="Navigation administration">{tabs.map(({id,label,icon:Icon})=><button key={id} aria-current={tab===id?'page':undefined} onClick={()=>select(id)}><Icon size={21}/><span>{label}</span></button>)}</nav><main className="pa-main"><div className="pa-heading"><div><p className="auth-kicker">Administration WariMara</p><h1>{tab==='dashboard'?'Vue d’ensemble':tab==='notifications'?'Notifications':tabs.find(t=>t.id===tab)?.label}</h1><p>Bienvenue, {admin.name}</p></div><span className="pa-secure"><ShieldCheck size={17}/> Session protégée</span></div>{error&&<div className="auth-feedback error" role="alert">{error}</div>}{tab==='billing'?<BillingPanel revision={revision} onExpired={expire}/>:tab==='notifications'?<PlatformNotifications revision={revision} onChanged={()=>setRevision(v=>v+1)} onExpired={expire} onCustomer={id=>{select('customers');setSelected({kind:'customers',id})}}/>:tab==='settings'?<PlatformPreferences theme={theme} onTheme={setTheme} onExpired={expire}/>:selected?<PlatformDetail key={selected.kind+selected.id} kind={selected.kind} id={selected.id} onBack={()=>{setSelected(null);setRevision(v=>v+1)}} onExpired={expire}/>:tab==='dashboard'?<>
  <section className="pa-hero"><div><p>Gestion de la plateforme</p><h2>WariMara Admin</h2><span>Suivez les inscriptions et les organisations.</span><button className="pa-hero-link" onClick={()=>select('customers')}>Consulter les clients <ArrowUpRight size={17}/></button></div><div className="pa-hero-emblem"><ShieldCheck size={49} strokeWidth={1.35}/></div></section>
  {loading?<p role="status">Chargement des indicateurs…</p>:stats&&<div className="pa-metrics">{[{label:'Clients inscrits',value:stats.customers,icon:UsersRound,style:'green'},{label:'Organisations',value:stats.organizations,icon:Building2,style:'blue'},{label:'Téléphones vérifiés',value:stats.verified,icon:CheckCircle2,style:'green'},{label:'Non vérifiés',value:stats.unverified,icon:Clock3,style:'gold'},{label:'Comptes désactivés',value:stats.disabled,icon:UserX,style:'red'}].map(({label,value,icon:Icon,style})=><section key={label} className={"pa-card pa-metric "+style}><span className={'pa-metric-icon '+style}><Icon size={22} strokeWidth={1.7}/></span><small>{label}</small><strong>{value.toLocaleString('fr-FR')}</strong></section>)}</div>}
  {stats&&!loading&&<div className="pa-dashboard-bottom"><section className="pa-card pa-chart"><div className="pa-list-head"><h2>Vérification téléphonique</h2><Smartphone size={20}/></div><div className="pa-chart-body"><div className="pa-ring" role="img" aria-label={stats.customers?Math.round(stats.verified/stats.customers*100)+" pour cent de téléphones vérifiés":"Aucun client"} style={{background:stats.customers?"conic-gradient(#07966c 0 "+(stats.verified/stats.customers*100)+"%, #e7bc6a 0 100%)":"#e7eeea"}}><div><strong>{stats.customers?Math.round(stats.verified/stats.customers*100)+"%":"—"}</strong><small>Vérifiés</small></div></div><div className="pa-legend"><div><span className="pa-dot green"/>Vérifiés <strong>{stats.verified}</strong></div><div><span className="pa-dot gold"/>Non vérifiés <strong>{stats.unverified}</strong></div></div></div></section><section className="pa-card pa-shortcuts"><h2>Accès rapides</h2>{[{t:"customers" as const,label:"Clients",Icon:UsersRound},{t:"organizations" as const,label:"Organisations",Icon:Building2},{t:"audit" as const,label:"Journal de sécurité",Icon:Activity}].map(({t,label,Icon})=><button key={t} onClick={()=>select(t)}><span><Icon size={20} strokeWidth={1.7}/></span>{label}<ChevronRight size={18}/></button>)}</section></div>}<section className="pa-card pa-note"><Wallet size={25}/><div><h2>Abonnements et encaissements</h2><p>Paiement en espèces uniquement ; activation manuelle.</p><button className="pa-detail-link" onClick={()=>select("billing")}>Gérer les abonnements <ChevronRight size={16}/></button></div></section></>:<section className="pa-card"><div className="pa-list-head"><h2>{tab==='customers'?'Annuaire des clients':tab==='organizations'?'Annuaire des organisations':'Journal de sécurité'}</h2><small>{rows?rows.total+' résultat(s)':''}</small></div><div className="pa-search"><Search size={19}/><input type="search" aria-label="Rechercher" placeholder={tab==='audit'?'Rechercher une action':'Rechercher par nom ou activité'} value={query} maxLength={120} onChange={e=>{setQuery(e.target.value);setPage(1)}}/></div>{tab==='customers'&&<label className="pa-filter">Contrôle administratif<select value={reviewFilter} onChange={e=>{setReviewFilter(e.target.value);setPage(1)}}><option value="">Tous les dossiers</option><option value="pending">En attente</option><option value="approved">Approuvés</option><option value="rejected">À corriger</option></select></label>}
  {loading?<p role="status">Chargement…</p>:rows&&<>{rows.items.length?rows.items.map(row=><article className="pa-row" key={row.id}>{tab==='customers'?(()=>{const c=row as Customer;return <><div className="pa-identity"><span className="pa-avatar"><UsersRound size={21} strokeWidth={1.6}/></span><div><strong>{c.name||'Client'}</strong><small>{c.activity} · {kind(c.kind)}</small><small>{c.phone}</small></div></div><div className="pa-labels"><span className={c.verified?'yes':'pending'}>{c.verified?'Téléphone vérifié':'Non vérifié'}</span><span className={c.review==="approved"?"yes":"pending"}>{c.review==="approved"?"Dossier approuvé":c.review==="rejected"?"Dossier à corriger":"Dossier en attente"}</span><span>{c.mfa?'2FA activée':'2FA non activée'}</span><span className={c.enabled?'yes':'pending'}>{c.enabled?'Compte autorisé à se connecter':'Compte désactivé'}</span><button className="pa-detail-link" onClick={()=>setSelected({kind:"customers",id:c.id})}>Voir le détail <ChevronRight size={16}/></button></div></>})():tab==='organizations'?(()=>{const o=row as Organization;return <><div className="pa-identity"><span className="pa-avatar blue"><Building2 size={21} strokeWidth={1.6}/></span><div><strong>{o.name}</strong><small>{kind(o.kind)} · {o.founder}</small><small>{o.members} membre(s)</small></div></div><div className="pa-labels"><span className={o.access==="active"?"yes":"pending"}>{accessLabel(o.access)}</span><button className="pa-detail-link" onClick={()=>setSelected({kind:"organizations",id:o.id})}>Voir le détail <ChevronRight size={16}/></button></div></>})():<><div className="pa-identity"><span className={"pa-avatar "+((row as Event).action==="login.denied"?"danger":"")}><ShieldCheck size={21} strokeWidth={1.6}/></span><div><strong>{events[(row as Event).action]||eventLabel((row as Event).action)}</strong><small>{(row as Event).actor||'Non authentifié'}</small>{(row as Event).reason&&<small>Motif : {(row as Event).reason}</small>}</div></div><small>{date((row as Event).date)}</small></>}</article>):<p>Aucun résultat.</p>}<div className="pa-pages"><button className="org-outline" aria-label="Page précédente" disabled={rows.page<=1} onClick={()=>setPage(rows.page-1)}><ChevronLeft size={18}/></button><span>Page {rows.page} / {rows.pages}</span><button className="org-outline" aria-label="Page suivante" disabled={rows.page>=rows.pages} onClick={()=>setPage(rows.page+1)}><ChevronRight size={18}/></button></div></>}</section>}</main></div>
}
