import {it,expect} from 'vitest'
import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {InstallApp,OfflineNotice} from './pwa'
import {CommercialIntro} from './CommercialIntro'
it('propose une installation sans demander de données personnelles',()=>{const html=renderToStaticMarkup(createElement(InstallApp));expect(html).toContain('Installer WariMara');expect(html).not.toContain('<input')})
it('ne présente pas de données hors connexion au rendu serveur',()=>{expect(renderToStaticMarkup(createElement(OfflineNotice))).toBe('')})
it('présente les fonctionnalités sans inventer de prix',()=>{const html=renderToStaticMarkup(createElement(CommercialIntro));expect(html).toContain('Voir les abonnements');expect(html).toContain('Clients et crédits');expect(html).not.toContain('FCFA')})
