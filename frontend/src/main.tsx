import React from 'react'
import { createRoot } from 'react-dom/client'
import { AuthGate } from './AuthGate'
import { OfflineNotice,registerPwa } from './pwa'
const PlatformAdmin = React.lazy(() => import('./PlatformAdmin'))
import '@fontsource-variable/dm-sans'
import './styles.css'
import './auth.css'
createRoot(document.getElementById('root')!).render(<React.StrictMode><OfflineNotice/>{/^\/admin\/?$/.test(window.location.pathname) ? <React.Suspense fallback={<div className="boot-screen" role="status"><img src="/warimara.svg" width="88" height="88" alt=""/><p className="boot-name">Wari<span>Mara</span></p><p className="boot-tagline">Chargement de l’administration…</p></div>}><PlatformAdmin /></React.Suspense> : <AuthGate />}</React.StrictMode>)

registerPwa()
