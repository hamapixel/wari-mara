# P03 — Organisations, rôles et permissions (premier lot)

- Création atomique d'une organisation et de son fondateur lors de l'inscription, reprise des comptes P02 via migration.
- Un compte peut appartenir à plusieurs organisations; chaque inscription conserve son organisation personnelle. L'employé rejoint une équipe avec une invitation à usage unique, valable 48 h, liée au téléphone préalablement vérifié. Aucun compte ou mot de passe employé n'est créé par le fondateur.
- Rôles personnalisables selon un catalogue fixe. Seul le fondateur vérifié avec une session MFA peut créer/modifier les rôles, inviter ou suspendre des employés. Les droits de gestion ne sont pas délégables dans ce lot. Les permissions financières sont des définitions pour les phases futures, pas des opérations disponibles.
- Les API vérifient l'appartenance active à l'organisation et la portée de chaque identifiant; mutations sérialisées par organisation. Les données des autres organisations ne sont pas retournées.
- Journal initial des changements d'organisation (événement, auteur, date, cible), à enrichir dans les phases audit.
- L'espace de configuration avant activation est volontairement disponible. Aucune opération financière réelle; barrière côté serveur par défaut. P05 devra ajouter les droits d'abonnement, quotas et contrôle financier à chaque endpoint.
- Limites techniques temporaires: 100 rôles et invitations en attente, 20 événements récents. Les rôles (maximum 100) sont recherchés et paginés côté interface; les employés sont recherchés et paginés côté serveur (10 par page), sans plafond silencieux de 200. La recherche par téléphone est réservée au fondateur. Affectation aux kiosques et quotas commerciaux à venir.
- Écrans WariMara premium, nouveau module isolé du design d'authentification. Tests CI et validation manuelle avant fusion.
