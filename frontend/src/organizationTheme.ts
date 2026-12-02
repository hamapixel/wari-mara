const KEY='warimara-client-theme'
export function readTheme(){try{return localStorage.getItem(KEY)==='dark'}catch{return false}}
export function persistTheme(dark:boolean){try{localStorage.setItem(KEY,dark?'dark':'light')}catch{/* storage unavailable */}}
