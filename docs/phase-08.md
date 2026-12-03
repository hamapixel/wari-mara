# P08 — Caisse physique : cadrage initial

Statut : P07 fusionnée sur main (8f60e9b); P08 alignée et PR #8 en brouillon.

## Règles métier proposées
- Les espèces physiques sont distinctes des comptes électroniques et des encaissements SaaS.
- Une caisse ouverte à la fois par kiosque (hypothèse initiale), avec responsable d'ouverture et de clôture et référence unique. Permettre le travail d'un fondateur seul. Si plusieurs caissiers travaillent en parallèle, prévoir une évolution explicite vers des tiroirs individuels, sans mélanger leurs fonds.
- Jour métier Africa/Bamako, horodatages serveur. Aucune fermeture automatique à minuit; une caisse non clôturée doit être signalée et traitée avant une nouvelle ouverture.
- Comptage par coupure avec billets et pièces de 500 distincts. Montants entiers FCFA et quantités non négatives. Sources pour les coupures : https://www.bceao.int/fr/content/billets-et-pieces et https://www.bceao.int/fr/content/pieces-en-circulation.
- Solde attendu calculé côté serveur à partir du fonds d'ouverture et des écritures physiques validées, jamais fourni par le client. Tant que le journal des opérations n'existe pas, ne pas annoncer de solde courant vérifié ni accepter de mouvements fictifs.
- Clôture atomique, comptage réel conservé, écart = compté - attendu. Statuts : équilibré, manque, excédent. Motif en cas d'écart; validation séparée par un responsable autorisé (pas d'auto-approbation). Aucune réécriture de clôture; corrections compensatoires futures.
- L'ouverture suivante peut proposer le montant réellement compté à la clôture précédente, sans l'imposer. Un éventuel retrait de fonds entre journées doit être traçable.

## Sécurité à implémenter
- Réutiliser cash.read, cash.open, cash.close, reconciliation.approve, reports.read et reports.export.
- Le décorateur endpoint de P07 interdit actuellement les POST employés. Ajouter un opt-in strictement limité aux endpoints métier, avec revalidation du compte, abonnement, rôle, affectation, kiosque actif et changement du mot de passe provisoire, sous verrou utilisateur puis organisation. Ne pas desserrer les gardes des opérations administratives.
- Fondateur avec MFA; employés directement créés et permissions explicites. Une permission de clôture seule ne doit pas permettre de modifier un solde initial.
- Contraintes DB contre deux caisses ouvertes, idempotence et contrôle des écritures concurrentes; clôture immuable. Empêcher la fermeture du kiosque ou la révocation du dernier responsable sans traitement sécurisé de la caisse ouverte.
- Rapports filtrés côté serveur, accès intertenant interdit, aucune donnée financière dans les notifications publiques. Événements auditables avec auteur et date.

## UI/UX à implémenter
- Accès Caisse depuis le kiosque et raccourci accueil selon les droits; navigation mobile compacte, sans ajouter aveuglément un septième onglet.
- Carte de caisse du jour, statut, fonds d'ouverture, espèces attendues, action d'ouverture/clôture. Comptage avec saisie directe et +/-; total instantané; confirmation explicite; motif d'écart et état de validation.
- Historique par date et kiosque, pagination, filtre par statut; rapport A4 portrait/paysage et prévisualisation interne avant impression ou PDF du navigateur, document blanc même en thème sombre. Distinguer fonds, flux et écarts (pas de bénéfice déduit des seuls espèces).
- PC, tablette, téléphone; thème clair/sombre; aucune barre visible ou texte coupé.

## Premier lot livré
Module pur cash_count.py et tests de comptage, validation stricte et rapprochement. Pas encore de modèle, migration, API, navigation, rapport ni interface fonctionnelle. L'exécution des tests est à confirmer. Le prochain lot doit intégrer le cycle de caisse et le journal serveur, puis l'UI et les rapports. Ne pas déployer ce travail préparatoire en production.

## Lot cycle métier
Session unique par jour et kiosque, verrou organisation et version pour les écritures. Ouverture par montant déclaré, motif en cas d’écart avec le dernier comptage; mouvements physiques manuels motivés, nouvelle permission cash.move. L’agent ouvre et gère sa propre caisse; le fondateur MFA peut intervenir si l’agent est absent ou suspendu. Après minuit, mouvements interdits jusqu’à clôture; clôture conservée avec comptage et écart. Approbation séparée interdite à l’ouvreur et au clôtureur; elle reconnaît l’écart mais ne change aucun montant. Une entreprise individuelle seule peut continuer, avec un écart en attente tant qu’un autre responsable autorisé n’est pas disponible. Abonnement actif requis y compris clôture; rétablir l’accès pour clôturer si expiré. Fermeture de kiosque refusée avec caisse ouverte. Rapports de clôture par session, journal paginé. Aucun dépôt/retrait opérateur ni double comptage des comptes électroniques. Les écritures et clôtures ne sont pas modifiables par API; corrections compensatoires futures. Version invalide refuse une répétition du mouvement; actualiser et vérifier le journal après interruption réseau.

## Lot UI et tests
Caisse depuis Kiosques > Voir le kiosque, aucune nouvelle navigation globale. Entrées et sorties physiques, clôture par coupures avec saisie et +/−, validation explicite, historique filtré et journal paginés, rapport récapitulatif de clôture avec détail du comptage et prévisualisation interne A4 portrait/paysage (impression ou PDF via navigateur). Pas d'export PDF serveur ni de rapport consolidé multi-kiosques dans ce lot. Thème sombre sur l'espace caisse; document blanc. Les historiques clos de kiosque fermé restent lisibles par le fondateur actif, modifications interdites. Ajout de 8 tests API (dont course PostgreSQL) et 8 tests frontend. À vérifier : migration, CI, contrôle visuel mobile et impression. Les rôles existants ne reçoivent pas automatiquement cash.move; le fondateur doit l'attribuer. La PR reste en brouillon.

## Finition de la fiche kiosque
Navigation interne Caisse / Comptes / Équipe / Réglages, distincte de la navigation fixe principale. Caisse en priorité; seuls les onglets autorisés sont visibles. Les panneaux financiers sont montés à la première visite puis conservés masqués pour préserver les formulaires en cours pendant un changement d’onglet, sans conserver les panneaux dont l’accès est retiré. Les données d’affectation sont chargées uniquement dans Équipe. L’aperçu du rapport ne peut s’afficher hors de l’onglet Caisse. Pour un kiosque fermé, le fondateur sécurisé avec abonnement actif conserve Caisse (historique) et les réglages, pas Comptes. Aucun changement de backend ni de données. Précédente validation locale : 135 tests backend, 80 frontend; scénario 1 000 000 + 250 000 − 150 000 = 1 100 000 FCFA, comptage 1 090 000 et écart −10 000 confirmé; comptes électroniques 52 000 000 FCFA conservés. 8 tests frontend supplémentaires. Reste à vérifier sur PC, téléphone 320/375/390 px, tablette, thème sombre, aperçu/impression et compte employé. PR #8 en brouillon jusqu’à validation et CI réussie.

## Révision P09 : plusieurs sessions par journée
La règle d'une seule session par jour est remplacée par une seule session ouverte simultanément par kiosque. Réouverture par nouvelle session numérotée, fonds précédemment comptés proposés, motif si différence. Les clôtures et écarts antérieurs restent intacts. Voir docs/phase-09.md.
