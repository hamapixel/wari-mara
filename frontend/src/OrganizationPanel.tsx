import { useEffect,useRef,useState } from 'react'
import type { FormEvent } from 'react'
import { RoleDirectory, MemberDirectory } from './OrganizationDirectory'
import { CheckCircle2, CircleAlert, Plus, ShieldCheck, UsersRound, X, ChevronRight } from 'lucide-react'
import { orgRequest } from './organizations'
import type { Overview, Detail, Role, Member } from './organizations'
import { ManagedEmployeeForm, EmployeeCredentials } from './ManagedEmployee'
import type { Credentials } from './ManagedEmployee'
import './organizations.css'
import { ClientBilling } from './ClientBilling'
import { KioskPanel } from './KioskPanel'
import { ClientDirectory } from './ClientDirectory'
import { MobileMoneyPanel } from './MobileMoneyPanel'
import { OrganizationOverview, OrganizationHero, SubscriptionNotice, OrganizationNavigation } from './OrganizationOverview'
import type { OrgTab } from './OrganizationOverview'
import { EmployeeProfile, EmployeeCard, PermissionPicker } from './EmployeeProfile'
import { rolePresets,presetPermissions } from './rolePresets'
import { readTheme, persistTheme } from './organizationTheme'
import { WorkspaceHeader, WorkspaceProfile, OrganizationChooser } from './WorkspaceProfile'
import type { Account } from './auth'

type Tab=OrgTab
const eventNames:Record<string,string>={'role.created':'Rôle créé','role.updated':'Rôle modifié','member.updated':'Employé modifié','employee.created':'Employé créé','employee.password_reset':'Mot de passe employé réinitialisé','invitation.created':'Invitation créée','invitation.cancelled':'Invitation annulée','invitation.accepted':'Invitation acceptée','kiosk.created':'Kiosque créé','kiosk.updated':'Kiosque modifié','kiosk.assigned':'Employé affecté','kiosk.unassigned':'Affectation retirée','mobile_account.created':'Compte électronique créé','mobile_account.correction':'Solde initial corrigé','mobile_account.disable':'Compte électronique désactivé','mobile_account.enable':'Compte électronique réactivé','cash.opened':'Caisse ouverte','cash.entry':'Mouvement d’espèces enregistré','cash.closed':'Caisse clôturée','cash.approved':'Écart de caisse validé','cash.acknowledged':'Écart reconnu personnellement','mobile_operation.deposit':'Dépôt Mobile Money','mobile_operation.withdrawal':'Retrait Mobile Money','mobile_operation.commission':'Commission créditée','mobile_operation.reversal':'Contrepassation Mobile Money','funding.cash_supply':'Apport d’espèces','funding.electronic_supply':'Achat de solde électronique','funding.cash_exchange':'Conversion en espèces','funding.cash_transfer':'Transfert d’espèces','funding.electronic_transfer':'Transfert électronique','funding.received':'Transfert interne reçu'}

export function OrganizationPanel({account,onAccountUpdate,onSecurity,onLogout,managed=false}:{account:Account;onAccountUpdate:(a:Account)=>void;onSecurity:()=>void;onLogout:()=>void;managed?:boolean}){
  const [overview,setOverview]=useState<Overview|null>(null)
  const [selected,setSelected]=useState('')
  const [detail,setDetail]=useState<Detail|null>(null)
  const [tab,setTab]=useState<Tab>('overview')
  const workspaceInitialized=useRef('')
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
  const [credentials,setCredentials]=useState<Credentials|null>(null)
  const [editMember,setEditMember]=useState<Member|null>(null)
  const [dark,setDark]=useState(readTheme)
  const [profileOpen,setProfileOpen]=useState(false)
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

  function clearForms(){setRoleForm(false);setInviteForm(false);setEditMember(null);setCredentials(null);setCancelInvite('')}
  function choose(id:string){setProfileOpen(false);clearForms();setError('');setSuccess('');setTab('overview');setSelected(id)}
  function go(next:Tab){if(lock.current)return;setProfileOpen(false);clearForms();setError('');setSuccess('');setTab(next);window.scrollTo(0,0)}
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
  const org=detail?.organization
  useEffect(()=>{if(!org||workspaceInitialized.current===org.id)return;workspaceInitialized.current=org.id;if(!org.founder&&org.permissions.includes('kiosks.read')&&['active','trial'].includes(org.access))setTab('kiosks')},[org])
  useEffect(()=>{if(org&&!org.permissions.includes('kiosks.read')&&tab==='kiosks')setTab('overview')},[org,tab])
  const canManage=Boolean(org?.founder&&overview?.strong)
  const canReadTeam=Boolean((overview?.strong||managed)&&org?.permissions.includes('team.read'))
  return <div className={'org-page'+(dark?' org-dark':'')}>
    <WorkspaceHeader employee={managed||org?.founder===false} dark={dark} busy={busy} loading={loading} profileOpen={profileOpen} onTheme={()=>setDark(v=>!v)} onRefresh={()=>{setError('');setRevision(v=>v+1)}} onProfile={()=>{if(lock.current)return;setProfileOpen(v=>!v);window.scrollTo(0,0)}} onLogout={onLogout}/>
    <main className="org-main">
      {profileOpen?<WorkspaceProfile account={account} org={org} onUpdate={onAccountUpdate} onSecurity={onSecurity} onLogout={onLogout} onBack={()=>setProfileOpen(false)}/>:<>
      <section className="org-intro"><div><p className="org-eyebrow">Espace professionnel</p><h1>{managed||org?.founder===false?'Mon espace de travail':'Mon organisation'}</h1><p>{managed||org?.founder===false?'Retrouvez votre kiosque et vos opérations quotidiennes.':'Gérez votre activité, vos points de service et votre équipe.'}</p></div></section>
      {error&&<div className="auth-feedback error" role="alert"><CircleAlert size={20}/><span>{error}</span></div>}
      {success&&<div className="auth-feedback success" role="status"><CheckCircle2 size={20}/><span>{success}</span></div>}
      {overview&&<OrganizationChooser organizations={overview.organizations} selected={selected} disabled={busy||loading} onChoose={choose}/>}
      {loading?<div className="org-card" role="status">Chargement de votre organisation…</div>:!org?<div className="org-card">Aucune organisation accessible. Contactez votre responsable.</div>:<>
        {tab==='overview'&&<><OrganizationHero org={org} onNavigate={go} disabled={busy}/><SubscriptionNotice org={org} onNavigate={go} disabled={busy}/></>}
        {org.founder&&!canManage&&<div className="org-notice security"><ShieldCheck size={20}/><div><strong>Sécurisez votre compte</strong><p>Vérification téléphonique et double authentification obligatoires pour administrer les rôles et employés.</p><button className="org-link" onClick={onSecurity}>Configurer la sécurité</button></div></div>}
        <OrganizationNavigation org={org} tab={tab} onNavigate={go} disabled={busy}/>
        {tab==='kiosks'&&org.permissions.includes('kiosks.read')&&<KioskPanel key={org.id} org={org} canManage={canManage} verified={Boolean(overview?.verified||managed)} onSecurity={onSecurity} revision={revision}/>}
        {tab==='wallets'&&org.founder&&org.permissions.includes('cash.read')&&['active','trial'].includes(org.access)&&<MobileMoneyPanel key={org.id} orgId={org.id} canManage={canManage} revision={revision}/>}
        {tab==='billing'&&org.founder&&<ClientBilling key={org.id} orgId={org.id}/>}
        {tab==='overview'&&!org.founder&&!org.permissions.includes('kiosks.read')&&<section className="org-card employee-workspace-notice"><ShieldCheck size={24}/><h2>Votre accès au kiosque doit être configuré</h2><p>Demandez à votre responsable de vous attribuer le droit de consulter les kiosques et de vous affecter à votre point de service. Aucun droit ne sera ajouté automatiquement.</p></section>}
        {tab==='overview'&&canManage&&['active','trial'].includes(org.access)&&org.permissions.includes('reports.read')&&<ClientDirectory key={org.id+'-clients'} org={org} revision={revision}/>}
        {tab==='overview'&&<OrganizationOverview key={org.id} org={org} detail={detail} catalog={overview?.catalog||{}} verified={Boolean(overview?.verified||managed)} canReadTeam={canReadTeam} revision={revision} eventNames={eventNames} onNavigate={go} disabled={busy}/>}

        {tab==='roles'&&<section className="org-card"><div className="org-card-title"><div><h2>Rôles et permissions</h2><p>Attribuez uniquement les droits nécessaires.</p></div>{canManage&&<button className="org-outline" onClick={()=>openRole(null)} disabled={busy}><Plus size={18}/> Nouveau</button>}</div>
          {!canReadTeam?<p>Accès réservé aux membres autorisés et sécurisés.</p>:<>
            <RoleDirectory key={selected} roles={detail.roles} catalog={overview?.catalog||{}} disabled={busy} render={role=><div className="org-role" key={role.id}><div><strong>{role.name}</strong><small>{role.permissions.length} permission(s)</small><div className="org-chips">{role.permissions.map(k=><span key={k}>{overview?.catalog[k]||k}</span>)}</div></div>{canManage&&<button className="org-link" onClick={()=>openRole(role)} disabled={busy}>Modifier</button>}</div>}/>
          </>}
          {canManage&&roleForm&&<form className="auth-form org-edit" onSubmit={saveRole}><div className="org-card-title"><h2>{editRole?'Modifier le rôle':'Nouveau rôle'}</h2><button type="button" className="org-icon" aria-label="Fermer" onClick={()=>setRoleForm(false)} disabled={busy}><X size={20}/></button></div>{!editRole&&<div className="role-presets"><p>Choisissez un modèle prêt à l’emploi, puis ajustez les permissions.</p>{rolePresets.map(p=><button type="button" key={p.name} className="org-outline role-preset" disabled={busy} onClick={()=>{setRoleName(p.name);setChosen(presetPermissions(p,overview?.catalog||{}))}}><strong>{p.name}</strong><small>{p.description}</small></button>)}</div>}<label>Nom du rôle<input value={roleName} onChange={e=>setRoleName(e.target.value)} maxLength={80} required disabled={busy} placeholder="Ex. Caissier"/></label>{editRole&&<p>Les changements de permissions s’appliquent à tous les employés utilisant ce rôle.</p>}<PermissionPicker catalog={overview?.catalog||{}} chosen={chosen} onChange={setChosen} disabled={busy}/><button className="auth-primary" disabled={busy}>{busy?'Enregistrement…':'Enregistrer le rôle'}</button></form>}
        </section>}
        {tab==='team'&&canManage&&editMember&&<EmployeeProfile key={editMember.id} orgId={selected} memberId={editMember.id} roles={detail.roles} catalog={overview?.catalog||{}} onEditRole={r=>{go('roles');openRole(r)}} onBack={()=>{setEditMember(null);setRevision(v=>v+1)}}/>}
        {tab==='team'&&(!editMember||!canManage)&&<section className="org-card"><div className="org-card-title"><div><h2>Mon équipe</h2><p>{org.founder?'Créez vos comptes employés et attribuez leurs accès.':'Consultez les membres de votre équipe autorisés.'}</p></div>{canManage&&<button className="auth-primary org-add-employee" disabled={busy||!detail.roles.length||!['active','trial'].includes(org.access)} onClick={()=>{setCredentials(null);setInviteForm(true);window.requestAnimationFrame(()=>document.getElementById('org-invite-form')?.scrollIntoView({block:'start',behavior:'smooth'}))}}><Plus size={18}/> Ajouter un employé</button>}</div>
          {!canReadTeam?<p>Accès réservé aux membres autorisés et sécurisés.</p>:<MemberDirectory key={selected} organizationId={selected} revision={revision} disabled={busy} render={m=><EmployeeCard key={m.id} member={m} role={detail.roles.find(r=>r.id===m.role_id)?.name} disabled={busy} onOpen={canManage&&!m.founder?()=>{setEditMember(m);window.scrollTo(0,0)}:undefined}/>} />}
          {canManage&&!detail.roles.length&&<div className="org-notice security"><ShieldCheck size={20}/><div><strong>Créez un rôle avant d’ajouter un employé.</strong><button className="org-link" onClick={()=>{go('roles');openRole(null)}}>Créer un rôle <ChevronRight size={16}/></button></div></div>}
          {canManage&&inviteForm&&<ManagedEmployeeForm key={selected} orgId={selected} roles={detail.roles} busy={busy} onCancel={()=>setInviteForm(false)} onCreate={data=>void mutate<Credentials>(selected+'/members/create/',data,'Employé créé et affecté.',r=>{setCredentials(r);setInviteForm(false)})}/>}
          {canManage&&credentials&&<EmployeeCredentials credentials={credentials} onClose={()=>setCredentials(null)}/>}
          {canManage&&!['active','trial'].includes(org.access)&&<p>Un abonnement ou essai actif est nécessaire pour créer un employé.</p>}
          {canManage&&detail.invitations.length>0&&<><h2 className="org-subtitle">Anciennes invitations en attente</h2>{detail.invitations.length?detail.invitations.map(i=><div className="org-role" key={i.id}><div><strong>{i.phone}</strong><small>{detail.roles.find(r=>r.id===i.role_id)?.name} · expire le {new Date(i.expires_at).toLocaleDateString('fr-FR')}</small></div><button className="org-link" disabled={busy} onClick={()=>setCancelInvite(i.id)}>Annuler</button>{cancelInvite===i.id&&<div className="org-confirm-inline" role="group" aria-label="Confirmer l’annulation"><p>Ce code ne pourra plus être utilisé.</p><button className="org-outline" disabled={busy} onClick={()=>setCancelInvite('')}>Retour</button><button className="org-danger" disabled={busy} onClick={()=>void mutate(selected+'/invitations/'+i.id+'/cancel/',{},'Invitation annulée.',()=>setCancelInvite(''))}>Confirmer</button></div>}</div>):<p>Aucune invitation en attente.</p>}</>}
        </section>}
      </>}
      </>}
    </main>
  </div>
}
