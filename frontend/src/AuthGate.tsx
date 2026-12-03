import { useEffect, useRef, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { ArrowLeft, ArrowRight, ArrowLeftRight, Banknote, CheckCircle2, Clock3, Eye, EyeOff, Info, LoaderCircle, LockKeyhole, LogOut, ShieldCheck, Store, UserRound, Wallet, CircleAlert } from 'lucide-react'
import { App } from './App'
import { InstallApp } from './pwa'
import { CommercialIntro } from './CommercialIntro'
import { AuthError, fetchSession, normalizePhone,normalizeEmployeeLogin, submitAuth, opensProfessionalSpace, completedFounderSecurity } from './auth'
import { SecurityPanel, RecoveryPanel } from './SecurityPanel'
import { OrganizationPanel } from './OrganizationPanel'
import { EmployeePassword, EmployeeRecoveryHelp } from './ManagedEmployee'
import type { Account } from './auth'

type Screen = 'welcome' | 'login' | 'register' | 'help'
function Brand({large = false}: {large?: boolean}) {
  return <div className={'auth-brand'+(large?' large':'')}><img src="/warimara.svg" alt="" width="46" height="46"/><div><span>Wari<b>Mara</b></span><small>Votre argent, bien géré.</small></div></div>
}
function Layout({children, variant = 'standard'}: {children: ReactNode; variant?: Screen | 'pending' | 'standard'}) {
  return <div className={"auth-layout auth-variant-"+variant}><aside className="auth-aside"><Brand large/><div className="auth-aside-content"><p className="auth-kicker">Conçu pour les agents Mobile Money</p><h1>Votre activité.<br/>Votre argent.<br/><em>Votre tranquillité.</em></h1><p>Suivez vos espèces, vos comptes électroniques et vos opérations dans un seul espace.</p><div className="auth-benefits"><span><Wallet size={20}/> Une caisse bien organisée</span><span><ArrowLeftRight size={20}/> Dépôts et retraits suivis</span><span><ShieldCheck size={20}/> Vos accès protégés</span></div></div><small>Orange Money · Moov Money · Wave</small></aside><div className="auth-main"><header className="auth-mobile-hero"><div className="auth-mobile-brand"><Brand/></div><div className="auth-mobile-art" aria-hidden="true"><svg viewBox="0 0 120 108" fill="none"><circle cx="65" cy="53" r="49" stroke="currentColor" strokeOpacity=".22"/><circle cx="65" cy="53" r="37" stroke="currentColor" strokeOpacity=".22"/><g transform="rotate(-12 62 56)"><rect x="25" y="25" width="76" height="58" rx="14" fill="#ffffff" fillOpacity=".13" stroke="#ffffff" strokeOpacity=".4"/><path d="M35 44h53M35 54h20" stroke="#fff" strokeOpacity=".75" strokeWidth="3" strokeLinecap="round"/><rect x="68" y="61" width="25" height="13" rx="5" fill="#ffc328"/><circle cx="76" cy="67.5" r="2" fill="#064e3b"/></g><circle cx="97" cy="23" r="13" fill="#ffc328"/><path d="m92 23 3 3 6-6" stroke="#064e3b" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/><path d="M13 74v10m-5-5h10M110 61v8m-4-4h8" stroke="#d5f4e7" strokeWidth="1.5" strokeLinecap="round"/></svg></div><p className="auth-mobile-tagline">Votre activité, <span>en toute sérénité.</span></p></header><div className="auth-card">{children}</div><footer>WariMara · Gestion Mobile Money au Mali</footer></div></div>
}
export function AuthGate() {
  const [account,setAccount] = useState<Account|null>(null)
  const [screen,setScreen] = useState<Screen>('welcome')
  const [loading,setLoading] = useState(true)
  const [startupError,setStartupError] = useState(false)
  const [retry,setRetry] = useState(0)
  const [demo,setDemo] = useState(false)
  const [securityOpen,setSecurityOpen] = useState(false)
  const [organizationOpen,setOrganizationOpen] = useState(false)
  const [needMfa,setNeedMfa] = useState(false)
  const [busy,setBusy] = useState(false)
  const [error,setError] = useState('')
  const [message,setMessage] = useState('')
  const [showPassword,setShowPassword] = useState(false)
  const [employeeLogin,setEmployeeLogin]=useState(false)
  const [kind,setKind] = useState<'independent'|'owner'>('independent')
  const submitting = useRef(false)

  useEffect(()=>{
    const controller = new AbortController()
    setLoading(true); setStartupError(false)
    fetchSession(controller.signal).then(session=>{
      if (!controller.signal.aborted) {setAccount(session.user);setOrganizationOpen(opensProfessionalSpace(session.user));setSecurityOpen(false);setLoading(false)}
    }).catch(()=>{if(!controller.signal.aborted){setStartupError(true);setLoading(false)}})
    return ()=>controller.abort()
  },[retry])

  function navigate(next: Screen) {
    setScreen(next);setError('');setMessage('');setShowPassword(false);setNeedMfa(false)
  }
  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if(submitting.current) return
    const form = new FormData(event.currentTarget)
    setError('');setMessage('');setBusy(true);submitting.current=true
    try {
      const raw=String(form.get('phone')??'').trim()
      const phone=screen==='login'&&employeeLogin?normalizeEmployeeLogin(raw):normalizePhone(raw)
      const password=String(form.get('password')??'')
      const data: Record<string,string> = {phone,password}
      if(screen==='login')data.login_mode=employeeLogin?'employee':'founder'
      if(needMfa && screen==='login') data.otp=String(form.get('otp')??'')
      if(screen==='register') {
        if(password.length<12) throw new Error('Le mot de passe doit contenir au moins 12 caractères.')
        if(password!==String(form.get('confirmation')??'')) throw new Error('Les mots de passe ne correspondent pas.')
        for(const key of ['first_name','last_name','activity_name','email']) data[key]=String(form.get(key)??'').trim()
        data.kind=kind
      }
      const result=await submitAuth(screen==='register'?'register':'login',data)
      if(!result.user) throw new Error('Impossible de restaurer votre compte.')
      setAccount(result.user);setOrganizationOpen(opensProfessionalSpace(result.user));setSecurityOpen(false);setMessage(screen==='register'?'Compte créé avec succès.':'Connexion réussie.')
      setShowPassword(false)
    } catch(e) {if(e instanceof AuthError && e.code==='mfa_required') setNeedMfa(true);setError(e instanceof Error ? e.message : 'Une erreur est survenue.')}
    finally{setBusy(false);submitting.current=false}
  }
  function updateSecurity(next:Account) {
    const completed=completedFounderSecurity(account,next)
    setAccount(next)
    if(completed){setSecurityOpen(false);setDemo(false);setOrganizationOpen(true);setError('');setMessage('')}
  }
  async function signOut() {
    if(submitting.current) return
    setBusy(true);setError('');submitting.current=true
    try {await submitAuth('logout');setAccount(null);setDemo(false);setSecurityOpen(false);setOrganizationOpen(false);navigate('login');setMessage('Vous êtes déconnecté.')}
    catch(e){setOrganizationOpen(false);setError(e instanceof Error?e.message:'Déconnexion impossible. Réessayez.')}
    finally{setBusy(false);submitting.current=false}
  }
  if(loading) return <div className="boot-screen" role="status"><img src="/warimara.svg" width="88" height="88" alt=""/><p className="boot-name">Wari<span>Mara</span></p><p className="boot-tagline">Votre argent, bien géré.</p><div className="boot-status"><span className="boot-spinner" aria-hidden="true"/>Chargement de votre espace…</div></div>
  if(startupError) return <Layout><div className="auth-state-icon warn"><CircleAlert size={27}/></div><h1>Connexion indisponible</h1><p className="auth-intro">Vérifiez votre connexion, puis réessayez. Aucun compte local n'est ouvert automatiquement.</p><button className="auth-primary" onClick={()=>setRetry(v=>v+1)}>Réessayer <ArrowRight size={19}/></button></Layout>
  if(account?.kind==='employee'&&account.must_change_password)return <Layout variant="pending"><EmployeePassword onUpdate={u=>{setAccount(u);setOrganizationOpen(true)}} onLogout={signOut}/></Layout>
  if(account?.kind==='employee'&&organizationOpen)return <OrganizationPanel account={account} onAccountUpdate={setAccount} managed={true} onLogout={signOut} onSecurity={()=>setOrganizationOpen(false)}/>
  if(account?.kind==='employee')return <Layout variant="pending"><div className="auth-state-icon"><UserRound size={28}/></div><h1>Mon espace employé</h1>{error&&<p role="alert" className="auth-feedback error">{error}</p>}<p className="auth-intro">{account.activity_name} · {account.first_name} {account.last_name}</p><button className="auth-primary" onClick={()=>setOrganizationOpen(true)}>Ouvrir mon espace de travail</button><EmployeePassword onUpdate={setAccount} onLogout={signOut} personal/></Layout>
  if(account && demo) return <App onExitDemo={()=>setDemo(false)}/>
  if(account && organizationOpen) return <OrganizationPanel account={account} onAccountUpdate={setAccount} onLogout={signOut} onSecurity={()=>{setOrganizationOpen(false);setSecurityOpen(true)}}/>
  if(account && securityOpen) return <Layout variant="pending"><SecurityPanel account={account} onUpdate={updateSecurity} onBack={()=>{setSecurityOpen(false);setOrganizationOpen(opensProfessionalSpace(account))}}/></Layout>
  if(account) return <Layout variant="pending">
    {message&&<div className="auth-feedback success" role="status"><CheckCircle2 size={20}/><span>{message}</span></div>}
    {error&&<div className="auth-feedback error" role="alert"><CircleAlert size={20}/><span>{error}</span></div>}
    <div className={opensProfessionalSpace(account)?"auth-state-icon":"auth-state-icon warn"}>{opensProfessionalSpace(account)?<ShieldCheck size={28}/>:<Clock3 size={28}/>}</div>
    <p className="auth-kicker">Bonjour, {account.first_name}</p><h1>Votre espace WariMara</h1><p className="auth-intro">Retrouvez votre organisation, votre abonnement et la sécurité de votre compte.</p>
    <div className="auth-account-summary"><div><span>Votre activité</span><strong>{account.activity_name}</strong></div><div><span>Type de compte</span><strong>{account.kind==='owner'?'Propriétaire':'Agent indépendant'}</strong></div><div><span>Téléphone déclaré</span><strong>{account.phone}</strong></div><div><span>Statut</span><strong className={opensProfessionalSpace(account)?undefined:"auth-pending-label"}>{opensProfessionalSpace(account)?'Compte sécurisé':account.phone_verified?'Téléphone vérifié':'Non vérifié'}</strong></div></div>
    <div className="auth-note"><Banknote size={22}/><div><strong>Paiement en espèces uniquement</strong><p>Les abonnements sont activés manuellement après encaissement. Consultez votre organisation pour connaître votre statut.</p></div></div>
    <button className={opensProfessionalSpace(account)?"auth-primary":"auth-secondary"} onClick={()=>setOrganizationOpen(true)} disabled={busy}><Store size={18}/> Mon organisation</button>
    <button className="auth-secondary" onClick={()=>setSecurityOpen(true)} disabled={busy}><ShieldCheck size={18}/> Sécurité de mon compte</button>
    {!opensProfessionalSpace(account)&&<button className="auth-primary" onClick={()=>setDemo(true)} disabled={busy}>Découvrir la démo <ArrowRight size={19}/></button>}
    <button className="auth-secondary" onClick={signOut} disabled={busy}><LogOut size={18}/> {busy?'Déconnexion…':'Se déconnecter'}</button>
  </Layout>
  if(screen==='welcome') return <Layout variant="welcome"><p className="auth-kicker">Bienvenue sur WariMara</p><h1>Gérez votre argent avec sérénité.</h1><p className="auth-intro">Un espace simple pour suivre votre activité Mobile Money, que vous travailliez seul ou avec plusieurs kiosques.</p><div className="auth-network"><span className="network-om">Orange Money</span><span className="network-moov">Moov Money</span><span className="network-wave">Wave</span></div><button className="auth-primary" onClick={()=>navigate('register')}>Créer mon compte <ArrowRight size={19}/></button><button className="auth-secondary" onClick={()=>navigate('login')}>J'ai déjà un compte</button><CommercialIntro/><InstallApp/><p className="auth-caption"><ShieldCheck size={16}/> WariMara ne demande jamais vos codes PIN Mobile Money.</p></Layout>
  if(screen==='help'&&employeeLogin) return <Layout variant="help"><EmployeeRecoveryHelp onBack={()=>navigate('login')}/></Layout>
  if(screen==='help') return <Layout variant="help"><RecoveryPanel onBack={()=>navigate('login')} onDone={()=>{navigate('login');setMessage('Mot de passe modifié. Connectez-vous.')}}/></Layout>
  const registration=screen==='register'
  return <Layout variant={screen}>
    <button className="auth-back" onClick={()=>navigate('welcome')} disabled={busy}><ArrowLeft size={18}/> Accueil</button>
    <p className="auth-kicker">{registration?'Commencer avec WariMara':'Votre espace sécurisé'}</p><h1>{registration?'Créer mon compte':'Bon retour !'}</h1><p className="auth-intro">{registration?'Quelques informations pour créer votre espace.':'Connectez-vous pour retrouver votre compte.'}</p>
    {message&&<div className="auth-feedback success" role="status"><CheckCircle2 size={20}/><span>{message}</span></div>}
    {error&&<div className="auth-feedback error" role="alert"><CircleAlert size={20}/><span>{error}</span></div>}
    <form key={screen} className="auth-form" onSubmit={handleSubmit}>
      {registration&&<>
        <fieldset disabled={busy} className="auth-kind"><legend>Type de compte</legend><div className="auth-kind-grid"><button type="button" aria-pressed={kind==='independent'} onClick={()=>setKind('independent')}><UserRound size={22}/><span>Agent indépendant</span></button><button type="button" aria-pressed={kind==='owner'} onClick={()=>setKind('owner')}><Store size={22}/><span>Propriétaire</span></button></div></fieldset>
        <div className="auth-fields-two"><label>Prénom<input name="first_name" autoComplete="given-name" required maxLength={150} disabled={busy} placeholder="Votre prénom"/></label><label>Nom<input name="last_name" autoComplete="family-name" required maxLength={150} disabled={busy} placeholder="Votre nom"/></label></div>
        <label>Nom de l'activité<input name="activity_name" autoComplete="organization" required maxLength={120} disabled={busy} placeholder="Mon kiosque"/></label>
      </>}
      {!registration&&<div className="employee-login-options"><button type="button" aria-pressed={!employeeLogin} disabled={busy} onClick={()=>{setEmployeeLogin(false);setError('');setNeedMfa(false)}}>Fondateur / indépendant</button><button type="button" aria-pressed={employeeLogin} disabled={busy} onClick={()=>{setEmployeeLogin(true);setError('');setNeedMfa(false)}}>Employé</button></div>}
      {!registration&&employeeLogin?<label>Téléphone ou identifiant professionnel<input key="employee" name="phone" required maxLength={40} autoComplete="username" disabled={busy} placeholder="70 00 00 00 ou WM-…" autoCapitalize="characters"/></label>:<div className="auth-field"><label htmlFor="auth-phone">Numéro de téléphone</label><div className="auth-phone"><span aria-hidden="true"><span className="mali-flag"/>+223</span><input id="auth-phone" name="phone" type="tel" inputMode="tel" autoComplete="tel-national" required maxLength={24} disabled={busy} placeholder="70 00 00 00"/></div></div>}
      {registration&&<label>Adresse e-mail <span className="optional">(facultatif)</span><input name="email" type="email" autoComplete="email" maxLength={254} disabled={busy} placeholder="exemple@email.com"/></label>}
      <div className="auth-field"><label htmlFor="auth-password">Mot de passe</label><div className="auth-password"><input id="auth-password" name="password" type={showPassword?'text':'password'} autoComplete={registration?'new-password':'current-password'} required maxLength={128} minLength={registration?12:undefined} disabled={busy} placeholder={registration?'12 caractères minimum':'Votre mot de passe'}/><button type="button" disabled={busy} aria-label={showPassword?'Masquer le mot de passe':'Afficher le mot de passe'} onClick={()=>setShowPassword(v=>!v)}>{showPassword?<EyeOff size={19}/>:<Eye size={19}/>}</button></div></div>
      {registration?<label>Confirmer le mot de passe<input name="confirmation" type={showPassword?'text':'password'} autoComplete="new-password" required maxLength={128} disabled={busy} placeholder="Répétez votre mot de passe"/></label>:<button type="button" className="auth-forgot" onClick={()=>navigate('help')} disabled={busy}>Mot de passe oublié ?</button>}
      {!registration&&employeeLogin&&<p className="auth-caption">Connectez-vous avec votre téléphone ou votre identifiant WM fourni par votre responsable. Si le numéro est partagé, utilisez votre identifiant WM.</p>}
      {!registration&&needMfa&&<label>Code de double authentification<input name="otp" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} required disabled={busy} placeholder="000000"/></label>}
      <button className="auth-primary" type="submit" disabled={busy}>{busy?<><LoaderCircle className="auth-spin" size={19}/> {registration?'Création…':'Connexion…'}</>:<>{registration?'Créer mon compte':'Se connecter'} <ArrowRight size={19}/></>}</button>
    </form>
    <p className="auth-switch">{registration?'Déjà inscrit ?':'Nouveau sur WariMara ?'} <button onClick={()=>navigate(registration?'login':'register')} disabled={busy}>{registration?'Se connecter':'Créer un compte'}</button></p>
    {registration&&<p className="auth-caption"><Info size={16}/> Le numéro déclaré n'est pas encore vérifié. Aucun accès financier n'est activé automatiquement.</p>}
  </Layout>
}
