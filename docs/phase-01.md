# P01 — Foundation

## Périmètre et validation
- Docker Compose local : PostgreSQL, Redis, Django/DRF, React/TypeScript/Vite.
- API de santé live/ready, refus de démarrage hors configuration de développement.
- Modèle utilisateur UUID anticipé pour P02. Aucun endpoint métier ni authentification exposé.
- Aperçu UI fictif, palette validée, navigation responsive, mode sombre, notifications de démonstration.
- Tests santé et formatage de montants.

## À valider avant fusion
- Exécuter les commandes README sur Docker Desktop.
- Vérifier les migrations et le build frontend.
- Vérifier visuellement 320, 375, 768 et 1440 px, thème clair/sombre, clavier.
- Générer package-lock.json et un verrou complet Python (par exemple pip-tools avec hashes), vérifier les audits de dépendances et adapter Docker/CI pour installations verrouillées.
- Ne pas fusionner sans accord. Ne pas exposer ce compose en production.

## Règles durables
- Paiement SaaS exclusivement cash, activation manuelle. Aucun paiement client exécuté par WariMara.
- Dépôt : espèces +, monnaie électronique − ; retrait : inverse, hors frais.
- Isolation tenant côté serveur, journal financier équilibré, idempotence, rapprochement et audit obligatoires avant tout usage réel.
- Pas de PIN/OTP opérateur. PWA/offline et synchronisation dans les phases dédiées.
