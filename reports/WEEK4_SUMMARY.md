# DataSense — Rapport de la semaine 4

## Résumé

La semaine 4 a consolidé les tâches backend 1 à 3 : validation SQL, exécution
contrôlée, recherche sémantique des avis et orchestration des questions. Le
fallback Gemini a également été centralisé et couvert par des tests simulés.

## Travaux réalisés

### Tâche 1 — Validation SQL

- Ajout du validateur AST SQLGlot configuré pour PostgreSQL.
- Restriction aux requêtes de lecture, avec contrôles des statements multiples,
  des opérations et fonctions interdites, des schémas et des tables autorisés.
- Ajout de limites de résultats et de contrôles des `LIMIT` et `OFFSET`.
- Intégration de la validation dans le pipeline NL2SQL et l’exécuteur.

### Tâche 2 — Exécution SQL

- Validation avant exécution et transaction PostgreSQL en lecture seule.
- Configuration du timeout, limitation des lignes retournées et nettoyage des
  connexions/transactions.
- Correction d’un cas où un diagnostic PostgreSQL absent pouvait provoquer une
  erreur secondaire lors du traitement d’une panne de connexion.
- Isolation par mocks des tests unitaires qui utilisaient auparavant la
  configuration PostgreSQL de l’application. Le test d’intégration PostgreSQL
  reste opt-in.

### Tâche 3 — Recherche sémantique et orchestration

- Intégration de la recherche des avis avec pgvector et embeddings de dimension
  384.
- Routage des questions vers SQL, recherche sémantique ou analyse mixte.
- Traitement des avis récupérés comme données non fiables dans la synthèse
  Gemini.
- Ajout de documentation sur la préparation de la table et l’utilisation du
  service.

### Fallback Gemini

- Centralisation des appels Gemini utilisés par la classification, le NL2SQL et
  la synthèse.
- Ajout d’une chaîne de modèles configurable, de reprises bornées, de la
  classification des erreurs et d’un cooldown local.
- Les modèles configurés ne sont pas déclarés opérationnels en direct : leurs
  quotas et leur disponibilité pour le projet n’ont pas été vérifiés par un
  appel live.

### Protections locales

- Restriction du port PostgreSQL Compose à `127.0.0.1`.
- Configuration par défaut de Streamlit pour écouter uniquement sur
  `127.0.0.1`; cela ne remplace pas l’authentification nécessaire pour un
  déploiement accessible à distance.

## Vérifications

- Suite complète : **223 tests réussis, 1 ignoré**.
- Les tests ont été exécutés avec une configuration DB non routable et sans
  `DATASENSE_TEST_DATABASE_URL`; le test PostgreSQL opt-in a donc été ignoré.
- Compilation Python, diagnostics syntaxiques Pylance, `pip check` et
  `git diff --check` réussis.
- Aucun appel Gemini live ni vérification PostgreSQL live n’a été réalisé dans
  cette vérification.
- Aucune donnée PostgreSQL, table ou embedding n’a été modifié.

## Commit et publication

- Branche : `main`
- Commit : `6ab24e144f3ff2c60ba71cca1c35dfb37803c59b`
- Message : `Semaine 4 - audit et sécurisation DataSense`
- Le commit a été poussé vers `origin/main`.

## Actions restantes

1. Révoquer et remplacer la clé Gemini exposée dans l’environnement de travail.
   Sa valeur n’est volontairement pas recopiée dans ce rapport.
2. Corriger manuellement la première ligne mal formée de `.env` en séparant la
   commande Python de la variable `DB_HOST`. `.env` n’est pas suivi par Git.
3. Pour la production, utiliser des secrets gérés hors du dépôt, un rôle
   PostgreSQL dédié aux privilèges minimaux et une authentification/autorisation
   pour toute interface accessible sur le réseau.
