# P02 — Authentification (premier lot)

Inscription par numéro malien normalisé, mot de passe Argon2, type de compte déclaratif, session Django, CSRF, déconnexion, restauration de session, limitation Redis, écrans mobile first et accès en attente. Le tableau de bord P01 reste une démonstration explicitement identifiée.

## Limites et suite avant validation
- Aucun accès financier réel ni activation réelle. Les abonnements restent exclusivement cash (P05).
- Le téléphone est une identité déclarée, non vérifiée. Aucun SMS ni OTP opérateur demandé. Prévoir une procédure de vérification fiable ; aucun compte ne doit être activé sur la seule base d'un numéro déclaré.
- Pas de récupération automatique avant un canal préalablement vérifié ; écran d'aide seulement.
- Les comptes privilégiés ne peuvent pas se connecter au portail client ; MFA obligatoire à implémenter avant accès privilégié. Les rôles et organisations seront traités en P03.
- Le proxy local regroupe les requêtes sur une même adresse réseau ; limites conservatrices de développement à revoir avec un proxy de confiance en production.
- Configuration locale uniquement, cookies Secure à imposer en HTTPS en production.
- Pas de PWA/offline auth dans ce lot.
- Tester les migrations, CSRF, sessions, limitation, UI responsive et les audits ; aucune fusion P02 avant validation.
