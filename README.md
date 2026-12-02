# WariMara — Phase 01 Foundation

Votre argent, bien géré. SaaS de gestion des agents Orange Money, Moov Money et Wave au Mali.

**P01 uniquement :** socle local de développement et aperçu graphique fictif. Aucune transaction réelle, aucun paiement en ligne, aucune authentification fonctionnelle à ce stade. Abonnements futurs en espèces et activation manuelle.

## Windows / PowerShell

Prérequis : Docker Desktop (Linux containers), Git.

```powershell
Copy-Item .env.example .env
docker compose up -d --build --wait
docker compose ps
Invoke-RestMethod http://localhost:8050/api/v1/health/ready/
docker compose exec backend python manage.py check
docker compose exec backend python manage.py makemigrations --check --dry-run
docker compose exec backend pytest -q
docker compose exec frontend npm test
docker compose exec frontend npm run build
```

Interface : http://localhost:8050 (boucle locale uniquement). Pour arrêter : `docker compose down` (ne pas ajouter -v si les données doivent être conservées).

Les identifiants .env.example sont exclusivement locaux. Ce compose ne doit pas être exposé en production. Les dépendances sont bornées par versions compatibles ; générer, auditer et committer les fichiers de verrouillage avant validation P01 (voir docs/phase-01.md).
