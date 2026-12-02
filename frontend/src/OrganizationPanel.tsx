import { useEffect,useRef,useState } from 'react'
import type { FormEvent } from 'react'
import { RoleDirectory, MemberDirectory } from './OrganizationDirectory'
import { ArrowLeft, CheckCircle2, CircleAlert, Copy, Plus, ShieldCheck, UsersRound, X, RefreshCw, MailPlus, Moon, Sun, ChevronRight } from 'lucide-react'
import { orgRequest } from './organizations'
import type { Overview, Detail, Role, Member } from './organizations'
import { normalizePhone } from './auth'
import './organizations.css'
import { ClientBilling } from './ClientBilling'
import { KioskPanel } from './KioskPanel'
import { OrganizationOverview, OrganizationHero, SubscriptionNotice, OrganizationNavigation } from './OrganizationOverview'
import type { OrgTab } from './OrganizationOverview'
import { EmployeeProfile, EmployeeCard, PermissionPicker } from './EmployeeProfile'
import { readTheme, persistTheme } from './organizationTheme'

type Tab=OrgTab
const eventNames:Record<string,string>={'role.created':'Rôle créé','role.updated':'Rôle modifié','member.updated':'Employé modifié','invitation.created':'Invitation créée','invitation.cancelled':'Invitation annulée','invitation.accepted':'Invitation acceptée','kiosk.created':'Kiosque créé','kiosk.updated':'Kiosque modifié','kiosk.assigned':'Employé affecté','kiosk.unassigned':'Affectation retirée'}

export function OrganizationPanel({onBack,onSecurity}:{onBack:()=>void;onSecurity:()=>void}){
  const [overview,setOverview]=useState<Overview|null>(null)
  const [selected,setSelected]=useState('')
  const [detail,setDetail]=useState<Detail|null>(null)
  const [tab,setTab]=useState<Tab>('overview')
  const [loading,setLoading]=useState(true)
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  const [success,setSuccess]=useState('')
  const [revision,setRevision]=useState(0)
  const [editRole,setEditRole]=useState<Role|null>(null)
  const [roleForm,setRoleForm]=useState(false)
  const [roleName,setRoleName]=useState('')
  const [chosen,setChosen]=useState<string[]>([])
  const [inviteForm,setInviteForm]=useState(false)
  const [joinForm,setJoinForm]=useState(false)
  const [inviteToken,setInviteToken]=useState('')
  const [editMember,setEditMember]=useState<Member|null>(null)
  const [dark,setDark]=useState(readTheme)
  const [cancelInvite,setCancelInvite]=useState('')
  useEffect(()=>persistTheme(dark),[dark])
  const lock=useRef(false)
  const request=useRef(0)
  useEffect(()=>{
    const controller=new AbortController()
    const sequence=++request.current
    setLoading(true);setDetail(null)
    orgRequest<Overview>('',undefined,controller.signal).then(async o=>{
      if(controller.signal.aborted||sequence!==request.current)return
      const id=o.organizations.some(x=>x.id===selected)?selected:o.organizations[0]?.id||''
      setOverview(o)
      if(id!==selected){setSelected(id);return}
      if(id){
        const d=await orgRequest<Detail>(id+'/',undefined,controller.signal)
        if(!controller.signal.aborted&&sequence===request.current)setDetail(d)
      }
      if(!controller.signal.aborted&&sequence===request.current)setLoading(false)
    }).catch(e=>{if(!controller.signal.aborted&&sequence===request.current){setError(e instanceof Error?e.message:'Chargement impossible.');setLoading(false)}})
    return ()=>controller.abort()
  },[selected,revision])

  function clearForms(){setRoleForm(false);setInviteForm(false);setJoinForm(false);setEditMember(null);setInviteToken('');setCancelInvite('')}
  function choose(id:string){clearForms();setError('');setSuccess('');setTab('overview');setSelected(id)}
  function go(next:Tab){if(lock.current)return;clearForms();setError('');setSuccess('');setTab(next);window.scrollTo(0,0)}
  async function mutate<T>(path:string,data:Record<string,unknown>,message:string,done?:(result:T)=>void){
    if(lock.current||loading)return
    lock.current=true;setBusy(true);setError('');setSuccess('')
    try{
      const result=await orgRequest<T>(path,data)
      done?.(result);setSuccess(message);setRevision(v=>v+1)
    }catch(e){setError(e instanceof Error?e.message:'Action impossible.')}
    finally{lock.current=false;setBusy(false)}
  }
  function openRole(role:Role|null){setEditRole(role);setRoleName(role?.name||'');setChosen(role?.permissions||[]);setRoleForm(true)}
  function saveRole(e:FormEvent){e.preventDefault();void mutate(selected+'/roles/'+(editRole?editRole.id+'/':''),{name:roleName,permissions:chosen},'Rôle enregistré.',()=>setRoleForm(false))}
  function invite(e:FormEvent<HTMLFormElement>){
    e.preventDefault()
    const data=new FormData(e.currentTarget)
    try{const phone=normalizePhone(String(data.get('phone')||''));void mutate<{token:string}>(selected+'/invitations/',{phone,role_id:String(data.get('role_id')||'')},'Invitation créée.',r=>{setInviteToken(r.token);setInviteForm(false)})}
    catch(e){setError(e instanceof Error?e.message:'Numéro invalide.')}
  }
  function join(e:FormEvent<HTMLFormElement>){e.preventDefault();const token=String(new FormData(e.currentTarget).get('token')||'').trim();void mutate<{organization:{id:string}}>('accept/',{token},'Organisation rejointe.',r=>{clearForms();setSelected(r.organization.id);setTab('overview')})}
  const org=detail?.organization
  const canManage=Boolean(org?.founder&&overview?.strong)
  const canReadTeam=Boolean(overview?.strong&&org?.permissions.includes('team.read'))
  return <div className={'org-page'+(dark?' org-dark':'')}>
    <header className="org-header"><button aria-label="Retour au compte" onClick={onBack} disabled={busy}><ArrowLeft size={21}/></button><img src="/warimara.svg" alt="" width="38" height="38"/><div><strong>Wari<span>Mara</span></strong><small>Mon organisation</small></div><button className="org-refresh" aria-label={dark?"Activer le mode clair":"Activer le mode sombre"} aria-pressed={dark} onClick={()=>setDark(v=>!v)}>{dark?<Sun size={20}/>:<Moon size={20}/>}</button><button aria-label="Actualiser" disabled={busy||loading} onClick={()=>{setError('');setRevision(v=>v+1)}}><RefreshCw size={19}/></button></header>
    <main className="org-main">
      <section className="org-intro"><div><p className="org-eyebrow">Espace professionnel</p><h1>Mon organisation</h1><p>Gérez votre activité, vos points de service et votre équipe.</p></div><button className="org-outline" onClick={()=>{clearForms();setJoinForm(true)}} disabled={busy||loading}><MailPlus size={18}/> Rejoindre une équipe</button></section>
      {error&&<div className="auth-feedback error" role="alert"><CircleAlert size={20}/><span>{error}</span></div>}
      {success&&<div className="auth-feedback success" role="status"><CheckCircle2 size={20}/><span>{success}</span></div>}
      {joinForm&&<section className="org-card"><div className="org-card-title"><h2>Accepter une invitation</h2><button className="org-icon" disabled={busy} aria-label="Fermer" onClick={()=>setJoinForm(false)}><X size={20}/></button></div><p>Utilisez le code privé fourni par le fondateur. Votre téléphone doit être vérifié.</p><form className="auth-form" onSubmit={join}><label>Code d'invitation<input name="token" required maxLength={100} autoComplete="off" disabled={busy}/></label><button className="auth-primary" disabled={busy||!overview?.verified}>Rejoindre l'organisation</button></form>{!overview?.verified&&<button className="auth-secondary" onClick={onSecurity}>Vérifier mon téléphone</button>}</section>}
      {overview&&overview.organizations.length>0&&<label className="org-select-label">Organisation actuelle<select value={selected} onChange={e=>choose(e.target.value)} disabled={busy||loading}>{overview.organizations.map(o=><option key={o.id} value={o.id}>{o.name} · {o.founder?'Fondateur':'Employé'}</option>)}</select></label>}
      {loading?<div className="org-card" role="status">Chargement de votre organisation…</div>:!org?<div className="org-card">Aucune organisation disponible. Actualisez ou acceptez une invitation.</div>:<>
        {tab==='overview'&&<><OrganizationHero org={org} onNavigate={go} disabled={busy}/><SubscriptionNotice org={org} onNavigate={go} disabled={busy}/></>}
        {org.founder&&!canManage&&<div className="org-notice security"><ShieldCheck size={20}/><div><strong>Sécurisez votre compte</strong><p>Vérification téléphonique et double authentification obligatoires pour administrer les rôles et employés.</p><button className="org-link" onClick={onSecurity}>Configurer la sécurité</button></div></div>}
        <OrganizationNavigation org={org} tab={tab} onNavigate={go} disabled={busy}/>
        {tab==='kiosks'&&org.permissions.includes('kiosks.read')&&<KioskPanel key={org.id} org={org} canManage={canManage} verified={Boolean(overview?.verified)} onSecurity={onSecurity} revision={revision}/>}
        {tab==='billing'&&org.founder&&<ClientBilling key={org.id} orgId={org.id}/>}
        {tab==='overview'&&<OrganizationOverview key={org.id} org={org} detail={detail} catalog={overview?.catalog||{}} verified={Boolean(overview?.verified)} canReadTeam={canReadTeam} revision={revision} eventNames={eventNames} onNavigate={go} disabled={busy}/>}

        {tab==='roles'&&<section className="org-card"><div className="org-card-title"><div><h2>Rôles et permissions</h2><p>Attribuez uniquement les droits nécessaires.</p></div>{canManage&&<button className="org-outline" onClick={()=>openRole(null)} disabled={busy}><Plus size={18}/> Nouveau</button>}</div>
          {!canReadTeam?<p>Accès réservé aux membres autorisés et sécurisés.</p>:<>
            <RoleDirectory key={selected} roles={detail.roles} catalog={overview?.catalog||{}} disabled={busy} render={role=><div className="org-role" key={role.id}><div><strong>{role.name}</strong><small>{role.permissions.length} permission(s)</small><div className="org-chips">{role.permissions.map(k=><span key={k}>{overview?.catalog[k]||k}</span>)}</div></div>{canManage&&<button className="org-link" onClick={()=>openRole(role)} disabled={busy}>Modifier</button>}</div>}/>
          </>}
          {canManage&&roleForm&&<form className="auth-form org-edit" onSubmit={saveRole}><div className="org-card-title"><h2>{editRole?'Modifier le rôle':'Nouveau rôle'}</h2><button type="button" className="org-icon" aria-label="Fermer" onClick={()=>setRoleForm(false)} disabled={busy}><X size={20}/></button></div><label>Nom du rôle<input value={roleName} onChange={e=>setRoleName(e.target.value)} maxLength={80} required disabled={busy} placeholder="Ex. Caissier"/></label>{editRole&&<p>Les changements de permissions s’appliquent à tous les employés utilisant ce rôle.</p>}<PermissionPicker catalog={overview?.catalog||{}} chosen={chosen} onChange={setChosen} disabled={busy}/><button className="auth-primary" disabled={busy}>{busy?'Enregistrement…':'Enregistrer le rôle'}</button></form>}
        </section>}
        {tab==='team'&&canManage&&editMember&&<EmployeeProfile key={editMember.id} orgId={selected} memberId={editMember.id} roles={detail.roles} catalog={overview?.catalog||{}} onEditRole={r=>{go('roles');openRole(r)}} onBack={()=>{setEditMember(null);setRevision(v=>v+1)}}/>}
        {tab==='team'&&(!editMember||!canManage)&&<section className="org-card"><div className="org-card-title"><div><h2>Mon équipe</h2><p>Employés et invitations.</p></div>{canManage&&<button className="auth-primary org-add-employee" disabled={busy||!detail.roles.length} onClick={()=>{setInviteToken('');setInviteForm(true);window.requestAnimationFrame(()=>document.getElementById('org-invite-form')?.scrollIntoView({block:'start',behavior:'smooth'}))}}><Plus size={18}/> Ajouter un employé</button>}</div>
          {!canReadTeam?<p>Accès réservé aux membres autorisés et sécurisés.</p>:<MemberDirectory key={selected} organizationId={selected} revision={revision} disabled={busy} render={m=><EmployeeCard key={m.id} member={m} role={detail.roles.find(r=>r.id===m.role_id)?.name} disabled={busy} onOpen={canManage&&!m.founder?()=>{setEditMember(m);window.scrollTo(0,0)}:undefined}/>} />}
          {canManage&&!detail.roles.length&&<div className="org-notice security"><ShieldCheck size={20}/><div><strong>Créez un rôle avant d’ajouter un employé.</strong><button className="org-link" onClick={()=>{go('roles');openRole(null)}}>Créer un rôle <ChevronRight size={16}/></button></div></div>}
          {canManage&&inviteForm&&<form id="org-invite-form" className="auth-form org-edit" onSubmit={invite}><div className="org-card-title"><h2>Ajouter un employé</h2><button type="button" className="org-icon" aria-label="Annuler" disabled={busy} onClick={()=>setInviteForm(false)}><X size={20}/></button></div><p>L’employé rejoint votre équipe avec son propre compte et un code privé lié à son téléphone. Son matricule est attribué automatiquement.</p><label>Numéro de téléphone<input name="phone" type="tel" required maxLength={24} placeholder="+223 70 00 00 00" disabled={busy}/></label><label>Rôle<select name="role_id" required disabled={busy}><option value="">Choisir</option>{detail.roles.map(r=><option key={r.id} value={r.id}>{r.name}</option>)}</select></label><button className="auth-primary" disabled={busy}>Créer le code d’invitation</button></form>}
          {canManage&&inviteToken&&<div className="org-edit"><h2>Code privé d'invitation</h2><p>À transmettre uniquement à l'employé concerné. Valable 48 heures et affiché une seule fois.</p><input className="org-token" value={inviteToken} readOnly aria-label="Code privé"/><button className="org-outline" onClick={async()=>{try{await navigator.clipboard.writeText(inviteToken);setSuccess('Code copié.')}catch{setError('Copiez manuellement le code.')}}}><Copy size={16}/> Copier</button><button className="org-link" onClick={()=>setInviteToken('')}>Masquer</button></div>}

          {canManage&&<><h2 className="org-subtitle">Invitations en attente</h2>{detail.invitations.length?detail.invitations.map(i=><div className="org-role" key={i.id}><div><strong>{i.phone}</strong><small>{detail.roles.find(r=>r.id===i.role_id)?.name} · expire le {new Date(i.expires_at).toLocaleDateString('fr-FR')}</small></div><button className="org-link" disabled={busy} onClick={()=>setCancelInvite(i.id)}>Annuler</button>{cancelInvite===i.id&&<div className="org-confirm-inline" role="group" aria-label="Confirmer l’annulation"><p>Ce code ne pourra plus être utilisé.</p><button className="org-outline" disabled={busy} onClick={()=>setCancelInvite('')}>Retour</button><button className="org-danger" disabled={busy} onClick={()=>void mutate(selected+'/invitations/'+i.id+'/cancel/',{},'Invitation annulée.',()=>setCancelInvite(''))}>Confirmer</button></div>}</div>):<p>Aucune invitation en attente.</p>}</>}
        </section>}
      </>}
    </main>
  </div>
}
