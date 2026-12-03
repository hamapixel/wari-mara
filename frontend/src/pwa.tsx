import {useSyncExternalStore,useState} from 'react'
import {Download,WifiOff} from 'lucide-react'
type InstallPrompt=Event&{prompt:()=>Promise<void>;userChoice:Promise<{outcome:string}>}
let deferred:InstallPrompt|null=null
let installed=false
const listeners=new Set<()=>void>()
const notify=()=>listeners.forEach(fn=>fn())
function subscribe(fn:()=>void){listeners.add(fn);return()=>{listeners.delete(fn)}}
function status(){return installed?'installed':deferred?'available':'manual'}
export function isStandalone(){return typeof window!=='undefined'&&((window.matchMedia?.('(display-mode: standalone)').matches??false)||Boolean((navigator as Navigator&{standalone?:boolean}).standalone))}
if(typeof window!=='undefined'){
 installed=isStandalone()
 window.addEventListener('beforeinstallprompt',event=>{event.preventDefault();deferred=event as InstallPrompt;notify()})
 window.addEventListener('appinstalled',()=>{installed=true;deferred=null;notify()})
}
export function InstallApp(){const state=useSyncExternalStore(subscribe,status,()=> 'manual' as const);const [help,setHelp]=useState(false);const [busy,setBusy]=useState(false)
 if(state==='installed')return null
 async function install(){const prompt=deferred;if(!prompt){setHelp(v=>!v);return}setBusy(true);try{await prompt.prompt();const choice=await prompt.userChoice;if(choice.outcome==='accepted')installed=true}catch{setHelp(true)}finally{deferred=null;setBusy(false);notify()}}
 return <div className="pwa-install"><button type="button" className="auth-secondary" disabled={busy} onClick={()=>void install()}><Download size={18}/> Installer WariMara</button>{help&&<p>Sur Android ou ordinateur, ouvrez le menu du navigateur et choisissez Installer l’application. Sur iPhone/iPad dans Safari, choisissez Partager, puis Sur l’écran d’accueil.</p>}</div>}
function subscribeOnline(fn:()=>void){window.addEventListener('online',fn);window.addEventListener('offline',fn);return()=>{window.removeEventListener('online',fn);window.removeEventListener('offline',fn)}}
function onlineSnapshot(){return typeof window==='undefined'||window.navigator.onLine!==false}
export function OfflineNotice(){const online=useSyncExternalStore(subscribeOnline,onlineSnapshot,()=>true);return online?null:<div className="pwa-offline" role="status"><WifiOff size={18}/> Hors connexion. Ne saisissez pas de nouvelle opération avant le retour d’Internet.</div>}
export function registerPwa(){if(typeof navigator!=='undefined'&&'serviceWorker' in navigator&&window.isSecureContext)void navigator.serviceWorker.register('/sw.js',{scope:'/'}).catch(()=>{/* No offline promise if registration fails. */})}
