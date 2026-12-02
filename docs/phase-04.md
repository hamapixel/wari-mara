# P04 — Superadministrateur (premier lot)

Portail /admin/ séparé visuellement et API /api/v1/platform/. Cookies session/CSRF plateforme distincts, limités à /api/v1/platform/. Le marqueur serveur interdit la réutilisation d'une session dans l'autre portail. Les anciennes sessions admin doivent être reconnectées. Les comptes clients ne peuvent pas accéder aux données plateforme et les comptes staff ne peuvent pas accéder aux API client.

Premier lot : indicateurs réels, annuaires clients/organisations paginés (10/page), journal de sécurité (connexions et consultations). Les comptes autorisés à se connecter ne sont pas des abonnés actifs. Fiches clients et organisations, suspension/réactivation du compte client avec motif obligatoire et journal. Les sessions précédentes sont invalidées même après réactivation. Aucun paiement ni activation d'abonnement. Notifications internes par administrateur (lecture individuelle ou globale), décision administrative distincte de la vérification OTP et de l'abonnement, coordonnées publiques du support, préférences de thème par administrateur. L'approbation requiert un compte autorisé et un téléphone déjà vérifié; elle n'atteste pas une identité légale et ne déclenche aucun paiement ni activation. Les nouveaux inscrits génèrent une notification; les anciens dossiers apparaissent en attente sans générer de notifications rétroactives. Aucun document KYC n'est collecté dans ce lot. Pas de SMS/push/email automatique.

## Provisionnement local

Dans .env, définir PLATFORM_FACTOR_KEY avec un secret distinct aléatoire et stable d'au moins 32 octets encodés en base64url. Ne pas changer AUTH_FACTOR_KEY existant : les clients ont leur propre clé. Ne jamais committer le secret. Reconstruire/recréer backend puis exécuter dans un terminal privé interactif :
```
docker compose exec backend python manage.py create_platform_admin "+223XXXXXXXX"
```
Choisir un numéro de test distinct de tout compte client. Le mot de passe et le code TOTP sont saisis sans écho. Ajouter la clé affichée dans une application TOTP 6 chiffres/30 secondes; ne pas conserver de capture ou de journal du terminal. Le compte est créé seulement après confirmation du code. Attendre un nouveau code de l'application avant connexion. URL http://localhost:8050/admin/. Le téléphone est un identifiant provisionné par l'opérateur serveur, pas une vérification SMS.

MFA obligatoire et anti-rejeu, session absolue de 30 minutes, contrôle des deux flags privilégiés, CSRF, rate limiting Redis. Les secrets distincts sont indispensables. Aucune récupération MFA publique. Une procédure hors bande de réenrôlement et révocation reste à concevoir avant production. Le journal est applicatif et non immuable face à un administrateur de base de données. Aucun déploiement public avec cette configuration de développement.

## Renouvellement du facteur administrateur
Depuis un terminal serveur privé, lancer `docker compose exec backend python manage.py rotate_platform_mfa "+223XXXXXXXX"`. Le mot de passe existant et un code généré par la nouvelle clé sont requis. L'ancienne clé et les anciennes sessions sont refusées après confirmation. Ne pas partager la nouvelle clé. Ne pas modifier PLATFORM_FACTOR_KEY pour renouveler un seul compte. Cette commande ne constitue pas une récupération publique.

## QR privé (configuration et renouvellement)
Les commandes create_platform_admin et rotate_platform_mfa affichent par défaut un QR TOTP local dans le terminal interactif (aucun service externe). Dans Google Authenticator : +, puis Scanner un code QR. Agrandir la fenêtre si nécessaire; ne pas capturer ni partager ce QR. Confirmer avec le code à six chiffres. Si le scan est impossible, annuler et relancer avec --manual. Le QR contient le secret, au même titre que la clé manuelle. La connexion quotidienne reste téléphone, mot de passe et code TOTP; aucun scan à chaque connexion. Les anciens comptes ne sont pas modifiés par cette mise à jour seule.
