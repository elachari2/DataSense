# DataSense — Résumé des travaux réalisés

## Présentation

DataSense est une application Streamlit d'analyse en langage naturel. Le dataset actif est configuré pour le processus et peut être arXiv, Olist ou un autre schéma relationnel PostgreSQL autorisé. Le parcours NL2SQL est partagé; la classification d'intention et la recherche sémantique des résumés arXiv ne sont activées qu'en mode arXiv.

L'interface comprend une vue d'ensemble, un assistant, un espace Données et un profilage CSV local. Le téléversement CSV ne charge pas de données dans PostgreSQL et ne modifie pas le dataset actif.

## Fonctionnalités mises en place

### Backend et configuration

- Configuration centralisée de PostgreSQL, Gemini et des paramètres d'exécution dans `backend/config/settings.py`.
- Connexion à Gemini via le SDK officiel `google-genai`; la clé est lue depuis `LLM_API_KEY` dans `.env`.
- Timeout de requête Gemini transmis au client SDK.
- Tentatives et modèles de repli bornés pour les catégories d'erreurs transitoires reconnues. Les erreurs inconnues ne sont pas garanties récupérables.
- Contexte de dataset process-wide dans `backend/services/dataset_context.py`; il doit correspondre aux paramètres serveur.

### Introspection de schéma et Schema Linking

- Inspection dynamique des tables, colonnes, clés primaires et clés étrangères PostgreSQL avec SQLAlchemy.
- Sélection d'un sous-ensemble de schéma pertinent pour guider la génération SQL.
- Le schéma utilisé provient des métadonnées réelles de PostgreSQL plutôt que d'une liste de tables inventée.
- En mode arXiv, routage structuré Gemini entre requêtes SQL, recherche sémantique et demandes mixtes.
- Recherche MiniLM/pgvector des résumés arXiv via `SemanticSearchService`; cette fonction n'est pas une recherche d'avis Olist.
- En mode Olist et dataset utilisateur, l'orchestrateur utilise le pipeline SQL et n'active pas la recherche sémantique.

### NL2SQL et exécution SQL

- Pipeline : question → Schema Linking → prompt Gemini → SQL → validation → exécution PostgreSQL → réponse.
- Les questions vides, les erreurs de génération et les requêtes refusées sont signalées.
- `SQLValidator` analyse le dialecte PostgreSQL avec SQLGlot, contrôle les tables/schémas autorisés et rejette mutations, opérations interdites et multi-statements.
- Le QueryExecutor revalide avant l'exécution, utilise une transaction read-only, un `statement_timeout` PostgreSQL et un plafond de lignes.
- Le SchemaLinker utilise les métadonnées réelles, les noms/descriptions/types et les relations; il n'est pas un moteur de recherche sémantique général.

### Interface Streamlit

- **Vue d'ensemble** : métadonnées des tables autorisées dans la base active.
- **Assistant** : réponses NL2SQL sur le dataset configuré; résultats sémantiques arXiv uniquement en mode arXiv.
- **Données** : consultation des tables/colonnes et aperçu borné via le QueryExecutor.
- **Profilage CSV** : aperçu local sans import dans PostgreSQL.

## CSV et base de données : deux usages distincts

Les requêtes SQL utilisent la base et les tables autorisées par `DB_NAME` et `DB_ALLOWED_QUERY_TABLES`. Le CSV téléversé est utilisé uniquement pour le profilage local; il ne change pas les réponses du NL2SQL.

## Recherche sémantique : préparation requise

Le parcours sémantique arXiv requiert `sql/06_create_papers_semantic.sql`, `public.papers_semantic` et les embeddings de 384 dimensions. Le schéma relationnel des publications doit être initialisé séparément. La génération d'embeddings est explicite et peut nécessiter le téléchargement du modèle. Les détails sont décrits dans [`docs/RECHERCHE_SEMANTIQUE.md`](RECHERCHE_SEMANTIQUE.md).

La suite automatise des cas avec mocks; elle ne prouve pas à elle seule la disponibilité de PostgreSQL, du modèle d'embeddings ou de Gemini en direct.

## Données et évaluation

- `data/evaluation/questions.json` est la banque arXiv active (10 questions).
- `reports/baseline_a_results.json` est un rapport historique Olist sur 30 questions :
  il annonce 30/30 générations, 30/30 exécutions et 28/30 résultats équivalents.
  Ces chiffres ne décrivent ni la banque arXiv active ni le dataset utilisateur DS-507.
- `reports/baseline_a_v2_results.json` est également historique; ses anciens
  compteurs d'exécution étaient erronés et ne doivent pas être interprétés comme
  une mesure fiable. Le calcul de ces compteurs a été corrigé pour les nouveaux
  rapports V2, sans réécrire les rapports existants.
- La banque DS-508 distincte contient 15 questions pour le fixture e-commerce
  synthétique DS-507 : 12 questions SQL avec résultats attendus, une question
  ambiguë et deux questions hors schéma. Les tests PostgreSQL DS-507 partagent
  désormais le fichier `tests/fixtures/ds507_ecommerce.sql`.
- `scripts/evaluate_baseline_a.py --user-dataset` mesure le pipeline orchestré
  complet sur PostgreSQL de test et Gemini live. L'évaluation live DS-508 n'a
  pas été exécutée dans le cadre de ce travail; aucun score généré n'est donc
  présenté comme mesuré. Les résultats simulés des tests unitaires ne remplacent
  pas cette campagne.
- Protocole, commandes, dénominateurs et grille qualitative : [`EVALUATION_DS508.md`](EVALUATION_DS508.md).

## Vérification courante et preuves historiques

- Suite exécutée pour la documentation avec `python -m pytest -q -rs` : **310 réussis, 10 ignorés en 12,15 s**.
- Les 10 ignorés sont les tests nécessitant `DATASENSE_TEST_DATABASE_URL` : neuf tests du pipeline PostgreSQL DS-507 et un test PostgreSQL du QueryExecutor.
- Aucun appel Gemini réel ni test PostgreSQL réel n'a été effectué lors de cette exécution; les appels LLM des tests sont simulés.
- Les anciens rapports et contrôles live Olist sont des preuves historiques et ne décrivent pas nécessairement la configuration ou le dataset courant. `reports/WEEK3_BACKEND_AI_VERIFICATION.md` conserve son contexte historique.
- Le guide [Backend & IA](BACKEND_IA.md) décrit les commandes de test, les garanties observées et les limites actuelles.

## Lancer l'application et les tests

Depuis la racine du dépôt, dans PowerShell :

```powershell
.\.venv\Scripts\Activate.ps1
docker compose up -d
python -m streamlit run app.py
```

Ouvrir ensuite `http://localhost:8501`.

Pour lancer les tests automatisés :

```powershell
python -m pytest -q -rs
```

Les tests PostgreSQL réels sont opt-in et exigent une base dédiée avec `DATASENSE_TEST_DATABASE_URL`. Suivre les précautions et commandes dans le [guide Backend & IA](BACKEND_IA.md). Pour relancer l'évaluation live de Baseline A :

```powershell
python scripts/evaluate_baseline_a.py
```

La configuration locale doit être définie dans `.env`. Ne pas partager ni committer ce fichier ou une vraie clé Gemini.
