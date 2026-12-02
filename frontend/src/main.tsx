import React from 'react'
import { createRoot } from 'react-dom/client'
import { AuthGate } from './AuthGate'
import '@fontsource-variable/dm-sans'
import './styles.css'
import './auth.css'
createRoot(document.getElementById('root')!).render(<React.StrictMode><AuthGate /></React.StrictMode>)
