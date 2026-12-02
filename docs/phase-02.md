# P02 — Authentification et sécurité

## Fonctionnalités
- Inscription téléphone +223, Argon2, session Django, CSRF et limitation Redis.
- Vérification du téléphone : code à usage unique de 8 chiffres, valable 10 minutes, 5 essais. Un administrateur système autorisé le génère puis le remet via un canal indépendant contrôlé au numéro déclaré. Aucun PIN opérateur, aucun SMS automatique.
- Vérification e-mail via SMTP configuré. Récupération par e-mail vérifié uniquement. Réponse générique aux demandes de récupération. Les anciens cookies de session deviennent invalides après modification du mot de passe.
- TOTP RFC 6238 : clé manuelle affichée uniquement à l'enrôlement, dérivée d'un secret serveur dédié et d'un nonce aléatoire. Confirmation par mot de passe + téléphone vérifié, verrou de ligne et refus des codes réutilisés. MFA exigée à la connexion une fois activée et pour réinitialiser le mot de passe. Les sessions antérieures à l'activation sont refusées.
- Design existant conservé, nouveaux formulaires réutilisant les composants.
- Aucun accès professionnel actif en P02, même avec téléphone et MFA vérifiés. Pas de paiement en ligne.

## Tester en local
Créer un compte, accéder à Sécurité de mon compte. Générer un code de test depuis un terminal privé :
```powershell
docker compose exec backend python manage.py issue_phone_code "+223XXXXXXXX"
```
Remplacer XXXXXXXX par les huit chiffres du compte de test. Ne pas publier la sortie : le code est temporaire. En exploitation, remettre le code uniquement au numéro déclaré via un canal indépendant, jamais au simple demandeur.

Pour tester le parcours e-mail réel, configurer EMAIL_HOST, EMAIL_PORT (587), EMAIL_HOST_USER, EMAIL_HOST_PASSWORD, DEFAULT_FROM_EMAIL dans le fichier .env local (SMTP avec STARTTLS). Ne pas committer ces données. Sans SMTP, les envois sont indisponibles ; les tests automatisés utilisent une boîte mémoire.
Définir AUTH_FACTOR_KEY avec un secret aléatoire stable et distinct avant tout déploiement ; le changer invalide les codes TOTP existants, nécessite une procédure de migration/réenrôlement. La valeur par défaut n'est utilisable qu'en local.

## Limites / barrières obligatoires avant production
- Comptes privilégiés staff/superuser toujours bloqués au portail client. P03/P04 doivent imposer MFA et téléphone vérifié aux propriétaires/administrateurs avant toute permission sensible côté serveur. Aucun accès privilégié n'existe ici.
- Pas de codes de secours ni récupération MFA automatique ; si perte du second facteur ou aucun e-mail vérifié, procédure d'assistance avec vérification forte à concevoir avant exploitation. Ne jamais désactiver MFA sur simple demande.
- L'envoi SMTP synchrone peut créer des différences de durée de réponse ; une file asynchrone et des protections anti-abus distribuées sont à prévoir avant production.
- Proxy local uniquement, IP regroupées ; configurer proxy de confiance et rate limiting externe en production, cookies Secure HTTPS, secrets distincts, audit et journaux redacts, processus de rotation et sauvegardes. Ne pas exposer Docker de développement.
- Pas de PWA/offline auth dans ce lot.
- Vérifier CI, migrations, tests, audits et parcours navigateur avant fusion. Aucun paiement SaaS en ligne.
