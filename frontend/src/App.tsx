import { useEffect, useState } from 'react'
import { ArrowDownLeft, ArrowUpRight, Bell, ChartNoAxesColumn, CheckCircle2, ChevronRight, Coins, Home, Moon, Sun, UserRound, Wallet, ArrowLeftRight, WifiOff, Info, Store, X } from 'lucide-react'
import { formatMoney } from './money'
const operators = [
  {name:'Orange Money', initials:'OM', amount:150000, style:'orange'},
  {name:'Moov Money', initials:'M', amount:100000, style:'moov'},
  {name:'Wave', initials:'W', amount:50000, style:'wave'}
]
const navigation = [{name:'Accueil',icon:Home},{name:'Opérations',icon:ArrowLeftRight},{name:'Caisse',icon:Wallet},{name:'Rapports',icon:ChartNoAxesColumn},{name:'Profil',icon:UserRound}]
export function App() {
  const [dark,setDark]=useState(false)
  const [notice,setNotice]=useState(false)
  const [online,setOnline]=useState(navigator.onLine)
  const [health,setHealth]=useState('Vérification…')
  const [tab,setTab]=useState('Accueil')
  useEffect(()=>{
    const update=()=>setOnline(navigator.onLine)
    window.addEventListener('online',update); window.addEventListener('offline',update)
    return ()=>{window.removeEventListener('online',update);window.removeEventListener('offline',update)}
  },[])
  useEffect(()=>{
    const controller=new AbortController()
    if(!online){setHealth('Hors connexion');return}
    fetch('/api/v1/health/ready/',{signal:controller.signal}).then(r=>setHealth(r.ok?'Services disponibles':'Services indisponibles')).catch(()=>{if(!controller.signal.aborted)setHealth('Services indisponibles')})
    return ()=>controller.abort()
  },[online])
  return <div className={'shell'+(dark?' dark':'')}>
    <header className="header"><div className="brand"><span className="mark" aria-hidden="true">W</span><div><strong>Wari<span>Mara</span></strong><small>Votre argent, bien géré.</small></div></div>
      <div className="header-actions"><button className="icon-button" aria-label={dark?'Mode clair':'Mode sombre'} onClick={()=>setDark(!dark)}>{dark?<Sun/>:<Moon/>}</button><button className="icon-button" aria-label="Notifications" aria-expanded={notice} onClick={()=>setNotice(!notice)}><Bell/></button></div>
    </header>
    <nav className="nav" aria-label="Navigation principale">{navigation.map(({name,icon:Icon})=><button key={name} onClick={()=>setTab(name)} aria-current={tab===name?'page':undefined}><Icon size={21}/><span>{name}</span></button>)}</nav>
    <main>
      <div className="demo"><Info size={17}/><span>Aperçu P01 · données fictives · aucune opération réelle</span></div>
      {!online&&<div className="demo"><WifiOff size={18}/> Hors connexion — synchronisation prévue en P19–P20</div>}
      {notice&&<section className="panel notifications" aria-label="Notifications de démonstration"><div className="section-heading"><h2>Notifications</h2><button className="close" aria-label="Fermer les notifications" onClick={()=>setNotice(false)}><X size={20}/></button></div><div className="notification"><CheckCircle2 size={24}/><div><strong>Bienvenue sur WariMara</strong><p>Votre espace de démonstration est prêt.</p><small>À l'instant · exemple</small></div></div></section>}
      {tab==='Accueil'?<>
      <div className="greeting"><div><p className="eyebrow"><Store size={15}/> Kiosque de démonstration</p><h1>Bonjour, bienvenue !</h1><p>Gardez le contrôle de votre activité.</p></div><span className="status"><span/> {health}</span></div>
      <section className="hero"><div><p>Espèces en caisse</p><h2>{formatMoney(200000)}</h2><small>Capital total : {formatMoney(500000)}</small></div><Coins size={50} strokeWidth={1.4}/></section>
      <h2 className="section-title">Soldes électroniques</h2>
      <div className="operators">{operators.map(o=><section key={o.name} className={'operator '+o.style}><span className="operator-icon">{o.initials}</span><h3>{o.name}</h3><strong>{formatMoney(o.amount)}</strong></section>)}</div>
      <div className="metrics"><section className="panel"><small>Commissions du jour</small><strong>{formatMoney(8500)}</strong></section><section className="panel"><small>Opérations du jour</small><strong>23</strong></section></div>
      <h2 className="section-title">Actions rapides</h2><div className="actions"><button onClick={()=>setTab('Opérations')}><ArrowDownLeft/> Dépôt</button><button onClick={()=>setTab('Opérations')}><ArrowUpRight/> Retrait</button></div>
      <section className="panel recent"><div className="section-heading"><h2>Dernières opérations</h2><button onClick={()=>setTab('Opérations')} className="link">Voir tout <ChevronRight size={16}/></button></div><div className="transaction"><ArrowDownLeft/><div><strong>Dépôt · Orange Money</strong><small>Exemple · 09:18</small></div><strong>+ 50 000 F</strong></div><div className="transaction"><ArrowUpRight/><div><strong>Retrait · Wave</strong><small>Exemple · 09:02</small></div><strong>− 30 000 F</strong></div></section>
      </>:<section className="panel placeholder"><h1>{tab}</h1><p>Cette fonctionnalité sera développée dans une phase ultérieure. Le socle ne réalise aucune opération réelle.</p><button className="link" onClick={()=>setTab('Accueil')}>Retour à l'accueil <ChevronRight size={16}/></button></section>}
    </main>
  </div>
}
