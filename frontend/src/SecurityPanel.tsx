import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ArrowLeft, ArrowRight, CheckCircle2, CircleAlert, LockKeyhole, ShieldCheck } from 'lucide-react'
import { normalizePhone, submitAuth } from './auth'
import type { Account, Session } from './auth'

type Action = Parameters<typeof submitAuth>[0]
function useSecurityAction(onResult?: (result: Session)=>void) {
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  const [message,setMessage]=useState('')
  const lock=useRef(false)
  async function run(action: Action, data: Record<string,string>={}) {
    if(lock.current) return null
    lock.current=true;setBusy(true);setError('');setMessage('')
    try {
      const result=await submitAuth(action,data)
      setMessage(result.message??'Opération réussie.')
      onResult?.(result)
      return result
    } catch(e) {
      setError(e instanceof Error?e.message:'Service indisponible.')
      return null
    } finally {lock.current=false;setBusy(false)}
  }
  return {busy,error,message,run,setError}
}
function Feedback({error,message}: {error:string;message:string}) {
  return <>{error&&<div className="auth-feedback error" role="alert"><CircleAlert size={20}/><span>{error}</span></div>}{message&&<div className="auth-feedback success" role="status"><CheckCircle2 size={20}/><span>{message}</span></div>}</>
}
function values(e: FormEvent<HTMLFormElement>) {
  e.preventDefault()
  return Object.fromEntries(Array.from(new FormData(e.currentTarget).entries()).map(([k,v])=>[k,String(v)]))
}
export function SecurityPanel({account,onUpdate,onBack}:{account:Account;onUpdate:(a:Account)=>void;onBack:()=>void}) {
  const {busy,error,message,run}=useSecurityAction(result=>{if(result.user)onUpdate(result.user)})
  const [section,setSection]=useState<'phone'|'email'|'mfa'|null>(null)
  const [key,setKey]=useState('')
  const [emailSent,setEmailSent]=useState(false)
  return <>
    <button className="auth-back" disabled={busy} onClick={onBack}><ArrowLeft size={18}/> Mon compte</button>
    <div className="auth-state-icon"><ShieldCheck size={28}/></div><h1>Sécurité du compte</h1><p className="auth-intro">Vérifiez vos coordonnées et protégez vos accès.</p>
    <Feedback error={error} message={message}/>
    <div className="auth-account-summary">
      <div><span>Téléphone</span><strong>{account.phone_verified?'Vérifié':'Non vérifié'}</strong></div>
      <div><span>E-mail</span><strong>{account.email_verified?'Vérifié':account.email?'Non vérifié':'Non renseigné'}</strong></div>
      <div><span>Double authentification</span><strong>{account.mfa_enabled?'Activée':'Non activée'}</strong></div>
    </div>
    {!account.phone_verified&&<button className="auth-secondary" disabled={busy} onClick={()=>{setSection('phone');setKey('')}}>Vérifier mon téléphone</button>}
    {account.email&&!account.email_verified&&<button className="auth-secondary" disabled={busy} onClick={()=>{setSection('email');setKey('')}}>Vérifier mon e-mail</button>}
    {!account.mfa_enabled&&<button className="auth-secondary" disabled={busy||!account.phone_verified} onClick={()=>setSection('mfa')}>Activer la double authentification</button>}
    {!account.phone_verified&&!account.mfa_enabled&&<p className="auth-caption">Vérifiez d'abord votre téléphone pour activer la double authentification.</p>}
    {section==='phone'&&!account.phone_verified&&<div className="auth-note"><LockKeyhole size={20}/><div className="auth-form" style={{minWidth:0,flex:1}}><p>Demandez à l’administration WariMara de vous transmettre un code sur votre numéro déclaré. Ne communiquez jamais vos codes Mobile Money.</p><form className="auth-form" onSubmit={e=>{const data=values(e);void run('phone/confirm',data)}}><label>Code de vérification<input name="code" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{8}" maxLength={8} required disabled={busy}/></label><button className="auth-primary" disabled={busy}>Vérifier</button></form></div></div>}
    {section==='email'&&!account.email_verified&&<form className="auth-form" onSubmit={e=>{const data=values(e);void run('email/confirm',data)}}>
      <p className="auth-intro">Le code sera envoyé à l’adresse enregistrée lors de votre inscription.</p>
      <button type="button" className="auth-secondary" disabled={busy} onClick={async()=>{if(await run('email/send'))setEmailSent(true)}}>{emailSent?'Renvoyer le code':'Envoyer le code'}</button>
      <label>Code reçu<input name="code" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{8}" maxLength={8} required disabled={busy}/></label><button className="auth-primary" disabled={busy}>Vérifier l'e-mail</button>
    </form>}
    {section==='mfa'&&!account.mfa_enabled&&<>{!key?<form className="auth-form" onSubmit={async e=>{const data=values(e);const result=await run('mfa/start',data);if(result?.enrollment_key)setKey(result.enrollment_key)}}><p className="auth-intro">Confirmez votre mot de passe pour commencer.</p><label>Mot de passe<input name="password" type="password" autoComplete="current-password" maxLength={128} required disabled={busy}/></label><button className="auth-primary" disabled={busy}>Configurer</button></form>:<form className="auth-form" onSubmit={async e=>{const data=values(e);if(await run('mfa/confirm',data))setKey('')}}><p className="auth-intro">Dans votre application d'authentification, ajoutez un compte WariMara avec une clé manuelle, basée sur le temps (TOTP). Gardez cette clé privée.</p><label>Clé de configuration<input value={key} readOnly autoComplete="off" spellCheck={false}/></label><label>Code de l'application<input name="otp" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} required disabled={busy}/></label><button className="auth-primary" disabled={busy}>Activer la protection</button></form>}</>}
  </>
}
export function RecoveryPanel({onBack,onDone}:{onBack:()=>void;onDone:()=>void}) {
  const {busy,error,message,run,setError}=useSecurityAction()
  const [phone,setPhone]=useState('')
  const [sent,setSent]=useState(false)
  const [support,setSupport]=useState<{support_email:string;support_phone:string}|null>(null)
  useEffect(()=>{const controller=new AbortController();fetch('/api/v1/support/',{cache:'no-store',signal:controller.signal}).then(r=>{if(!r.ok)throw Error();return r.json()}).then(s=>{if(!controller.signal.aborted&&typeof s.support_email==='string'&&typeof s.support_phone==='string')setSupport(s)}).catch(()=>{});return()=>controller.abort()},[])
  async function requestCode(e:FormEvent<HTMLFormElement>) {
    const data=values(e)
    try {
      const normalized=normalizePhone(data.phone)
      if(await run('reset/send',{phone:normalized})){setPhone(normalized);setSent(true)}
    }catch(e){setError(e instanceof Error?e.message:'Numéro invalide.')}
  }
  async function reset(e:FormEvent<HTMLFormElement>) {
    const data=values(e)
    if(data.password!==data.confirmation){setError('Les mots de passe ne correspondent pas.');return}
    if(await run('reset/confirm',{phone,code:data.code,password:data.password,otp:data.otp??''}))onDone()
  }
  return <>
    <button className="auth-back" onClick={onBack} disabled={busy}><ArrowLeft size={18}/> Connexion</button><div className="auth-state-icon"><LockKeyhole size={26}/></div><h1>Mot de passe oublié ?</h1><p className="auth-intro">La récupération utilise uniquement une adresse e-mail déjà vérifiée. Sans canal vérifié, contactez l’administration.</p>
    <Feedback error={error} message={message}/>
    {!sent?<form className="auth-form" onSubmit={requestCode}><label>Numéro de téléphone<input name="phone" type="tel" autoComplete="tel" placeholder="+223 70 00 00 00" required maxLength={24} disabled={busy}/></label><button className="auth-primary" disabled={busy}>Envoyer un code <ArrowRight size={18}/></button></form>:<form className="auth-form" onSubmit={reset}><label>Code reçu par e-mail<input name="code" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{8}" maxLength={8} required disabled={busy}/></label><label>Nouveau mot de passe<input name="password" type="password" autoComplete="new-password" minLength={12} maxLength={128} required disabled={busy}/></label><label>Confirmer le mot de passe<input name="confirmation" type="password" autoComplete="new-password" minLength={12} maxLength={128} required disabled={busy}/></label><label>Code de double authentification (si activée)<input name="otp" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} disabled={busy}/></label><button className="auth-primary" disabled={busy}>Réinitialiser le mot de passe</button><button type="button" className="auth-secondary" disabled={busy} onClick={()=>setSent(false)}>Demander un nouveau code</button></form>}
    {support&&(support.support_email||support.support_phone)&&<div className="auth-note"><div><strong>Contacter le support</strong>{support.support_email&&<p><a href={"mailto:"+support.support_email}>{support.support_email}</a></p>}{support.support_phone&&<p><a href={"tel:"+support.support_phone}>{support.support_phone}</a></p>}</div></div>}
  </>
}
