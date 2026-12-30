# DataSense — Plateforme d'Analyse Conversationnelle de Données

**DataSense** permet à n'importe quel utilisateur — sans compétences en SQL, Python ou data science — d'importer ses propres jeux de données (**CSV / JSON**), d'en comprendre automatiquement la structure et la qualité, et de poser des questions en langage naturel (français ou anglais) pour obtenir des **chiffres vérifiés**, des **recherches sémantiques**, des **analyses hybrides** et des **graphiques pertinents**.

Deux corpus de démonstration et de validation restent intégrés en option (**Olist E-commerce** et **arXiv Research**), tout en plaçant les **jeux de données personnels** au cœur de l'expérience utilisateur.

---

## 1. Nouveautés Produit & Architecture

- **Compréhension automatique persistante (`backend/services/dataset_understanding.py`)** : inférence de domaine, rôles des colonnes, signification métier et confiance, détection d'anomalies et de doublons, détection d'ambiguïtés nécessitant confirmation humaine, et questions suggérées basées sur les vraies colonnes.
- **Orchestrateur conversationnel unifié (`backend/services/analysis_service.py`)** : routage automatique (`exploration`, `data_quality`, `clarification_required`, `structured`, `semantic`, `hybrid`) avec mémoire conversationnelle persistante (`user_datasets.conversations`).
- **Moteur de visualisation validé côté backend (`backend/services/visualization_engine.py`)** : sélection déterministe (`kpi`, `bar`, `grouped_bar`, `line`, `donut`, `scatter`, `table`) à partir des résultats réels.
- **Intelligence Hybride réelle** : croisement vérifié par identifiants communs entre indicateurs chiffrés PostgreSQL et extraits sémantiques (`pgvector` + `paraphrase-multilingual-MiniLM-L12-v2`) sur les datasets utilisateurs comme sur la démo Olist (`reviews_semantic` + `order_items`).
- **Fournisseurs IA & Mode Local Privé (`backend/services/llm_provider.py`)** : abstraction `LLMProvider` supportant **Gemini** et **Ollama** (`LOCAL_ONLY=true` empêche toute sortie de données hors infrastructure). Voir [docs/LOCAL_LLM_EVALUATION.md](docs/LOCAL_LLM_EVALUATION.md).
- **Sécurité & Isolation (`backend/security/auth.py`, `sql_validator.py`)** : comptes utilisateurs (`scrypt` + jetons HMAC-SHA256), isolation stricte des datasets et conversations (HTTP 403), validation AST SQLGlot + exécution PostgreSQL `READ ONLY`.
- **Interface Web React + TypeScript + Tailwind + Recharts (`frontend/`)** : conçue pour des utilisateurs non techniques (aucun SQL, schéma ou nom de modèle technique exposé dans l'interface standard).

---

## 2. Démarrage Rapide sous Windows PowerShell

### Prérequis
- Python 3.12 (`.venv`)
- Node.js 18+ & npm
- Docker Desktop (conteneur PostgreSQL 16 + pgvector `datasense_db` sur le port `5544`)

### 1. Démarrer PostgreSQL + pgvector
```powershell
docker compose up -d postgres
```

### 2. Lancer l'API FastAPI (Terminal 1)
```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.api.main:app --host 127.0.0.1 --port 8000 --reload
```

### 3. Lancer l'interface Web React (Terminal 2)
```powershell
cd frontend
npm install
npm run dev
```

Application disponible sur `http://127.0.0.1:5173` (documentation API interactive réservée aux développeurs sur `http://127.0.0.1:8000/docs`).

### Lancer les tests automatisés
```powershell
# Backend (unitaires + intégration + scénarios E2E)
.\.venv\Scripts\python.exe -m pytest -q

# Frontend (Vitest + compilation TypeScript/Vite)
cd frontend
npm test
npm run build
```

---

## 3. Architecture Référence Historique (Baseline)

DataSense conserve intégralement les pipelines et scripts historiques d'ingestion et d'évaluation :

```
DataSense/
├── app.py                              # Assistant SQL/sémantique arXiv et profilage CSV
├── docker-compose.yml                  # Conteneur PostgreSQL 16 avec extension pgvector (port 5544)
├── requirements.txt                    # Dépendances Python déclarées
├── .env.example                        # Modèle de variables d'environnement
├── backend/                            # Architecture Backend modulaire
│   ├── config/
│   │   └── settings.py                 # Configuration centralisée (DB, LLM Gemini, Timeouts)
│   ├── database/
│   │   └── query_executor.py           # Exécution SQL sécurisée, transactions READ ONLY, timeouts
│   ├── security/
│   │   └── sql_validator.py            # Validation AST SQLGlot, tables autorisées et limites
│   └── services/
│       ├── llm_service.py              # Appels Gemini centralisés, fallback, reprise bornée et circuit breaker
│       ├── dataset_context.py          # Contexte immuable du dataset configuré
│       ├── schema_linking.py           # Introspection dynamique SQLAlchemy & Schema Linking
│       ├── nl2sql_service.py           # Pipeline SQL (génération, validation, exécution)
│       ├── semantic_search_service.py   # Recherche pgvector des résumés
│       └── question_orchestrator.py     # Routage Gemini SQL / sémantique / mixte
│   ├── arxiv.py                        # Lecture JSONL en flux et normalisation
├── data/
│   ├── raw/                            # Snapshot arXiv local, ignoré par Git
│   ├── evaluation/
│   │   └── questions.json              # Benchmark SQL arXiv (FR & EN)
├── reports/
│   └── baseline_a_results.json         # Rapport automatisé de performance de la Baseline A
├── docs/
│   ├── BACKEND_IA.md                   # Architecture, protections, tests et limites Backend & IA
│   ├── SQL_SECURITY.md                # Politique de validation et d'exécution SQL
│   ├── PIPELINE_ERRORS.md              # Routage des erreurs et réponses utilisateur
│   ├── GEMINI_MODEL_FALLBACK.md        # Tentatives et modèles de repli Gemini
│   ├── RECHERCHE_SEMANTIQUE.md         # Routage, schéma et préparation des embeddings
│   └── DATA_ENGINEERING.md             # Ingestion, profilage et stockage des datasets utilisateurs
├── scripts/
│   ├── evaluate_baseline_a.py          # Script d'évaluation automatisé (taux de succès, exactitude, temps)
│   ├── 01_exploration_dataset.py       # Profilage JSONL en flux
│   ├── 02_validate_arxiv.py            # Validation des enregistrements et champs
│   ├── 03_analyse_arxiv_categories.py  # Analyses par catégorie et année
│   ├── 04_profile_arxiv_records.py     # Profil des auteurs et versions
│   ├── 05_import_arxiv_postgresql.py   # Import PostgreSQL par lots reprenable
│   └── 08_generate_paper_embeddings.py # Embeddings facultatifs
├── sql/
│   ├── 01_analyses_metier.sql          # Requêtes SQL analytiques de référence
│   ├── 05_create_schema.sql            # Table des publications arXiv
│   └── 06_create_papers_semantic.sql   # Table et index pgvector pour les résumés
├── src/
│   └── db.py                           # Connecteur SQLAlchemy initial et test de connectivité
└── tests/                              # Suite de tests automatisés pytest
    ├── fixtures/arxiv_metadata.jsonl  # Petit corpus synthétique
    ├── test_arxiv_data.py             # Tests de lecture, validation et normalisation JSONL
    ├── test_app.py                    # Tests de l'interface Streamlit
    ├── test_db.py                     # Tests du connecteur SQLAlchemy
    ├── test_settings.py
    ├── test_llm_service.py
    ├── test_schema_linking.py
    ├── test_query_executor.py
    ├── test_query_executor_error_classification.py
    ├── test_sql_validator.py
    ├── test_nl2sql_pipeline_integration.py # Pipeline PostgreSQL opt-in, LLM simulé
    ├── test_nl2sql_service.py
    ├── test_semantic_search_service.py
    ├── test_question_orchestrator.py
    └── test_baseline_evaluation.py
```

Le détail de l'architecture et des vérifications est dans le [guide Backend & IA](docs/BACKEND_IA.md).

---

## 2. Prérequis

- **Python :** 3.12 (recommandé)
- **Docker Desktop :** Actif pour le conteneur PostgreSQL + pgvector
- **Clé API Google Gemini :** Créée via [Google AI Studio](https://aistudio.google.com/app/api-keys)

---

## 3. Installation et Configuration

### Étape 1 : Cloner le dépôt et créer l'environnement virtuel

```powershell
# Cloner et se positionner dans le dossier
cd DataSense

# Créer et activer l'environnement virtuel Python 3.12
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1

# Installer les dépendances
pip install -r requirements.txt
```

### Étape 2 : Configurer les variables d'environnement

Copiez `.env.example` vers `.env` et renseignez votre clé API Gemini :

```ini
DB_HOST=localhost
DB_PORT=5544
DB_NAME=datasense
DB_USER=postgres
DB_PASSWORD=postgres

# Configuration LLM Gemini
LLM_PROVIDER=gemini
LLM_API_KEY=VOTRE_CLE_API_GEMINI_ICI
GEMINI_PRIMARY_MODEL=gemini-3.1-flash-lite
GEMINI_FALLBACK_MODELS=gemini-3.5-flash-lite,gemini-3.6-flash
GEMINI_FALLBACK_ENABLED=true
GEMINI_MAX_RETRIES_PER_MODEL=1
GEMINI_MODEL_COOLDOWN_SECONDS=60
GEMINI_DAILY_QUOTA_COOLDOWN_SECONDS=86400
GEMINI_MAX_RETRY_DELAY_SECONDS=2
LLM_TIMEOUT_SECONDS=30
LLM_TEMPERATURE=0.0
LLM_MAX_OUTPUT_TOKENS=1024
```

`LLM_MODEL` reste accepté comme nom historique si `GEMINI_PRIMARY_MODEL` n'est pas défini. Ne mettez jamais une clé API dans le dépôt.

### Étape 3 : Démarrer la base de données PostgreSQL

```powershell
# Lancer le conteneur Docker PostgreSQL 16 + pgvector
docker compose up -d

# Activer l'extension pgvector
docker exec -it datasense_db psql -U postgres -d datasense -c "CREATE EXTENSION IF NOT EXISTS vector;"

# Vérifier la connexion
python -m src.db
```

Le port PostgreSQL `5544` est publié uniquement sur `127.0.0.1` pour le
développement local; ne l'exposez pas sur une interface réseau avec le compte
superutilisateur de démonstration.

### Étape 4 : Initialiser le schéma et importer la dataset

Placez le snapshot fourni sous `data\raw\arxiv-metadata-oai-snapshot.json`.
Ce dossier est ignoré par Git afin de ne pas versionner le fichier de 5,4 Go.
Si vous remplacez une configuration existante, définissez aussi
`DB_ALLOWED_QUERY_TABLES=arxiv_papers` dans `.env`.

```powershell
# Créer la table des publications
Get-Content .\sql\05_create_schema.sql | docker compose exec -T db psql -v ON_ERROR_STOP=1 -U postgres -d datasense

# Faire un import de vérification, puis importer tout le snapshot
python scripts/05_import_arxiv_postgresql.py --limit 1000
python scripts/05_import_arxiv_postgresql.py
```

Les scripts `01_exploration_dataset.py` et `02_validate_arxiv.py` parcourent
le fichier complet en flux pour générer les rapports de profilage et vérifier
son format. Ils ne sont pas exécutés automatiquement par pytest.

---

## 4. Démarrage de l'Application Streamlit

```powershell
python -m streamlit run app.py
```

L'application s'ouvre sur `http://localhost:8501` et propose :
1. **Vue d'ensemble :** Métadonnées du dataset PostgreSQL actif, limitées aux tables configurées dans `DB_ALLOWED_QUERY_TABLES`. Les comptes de lignes sont déclenchés explicitement depuis l'espace Données.
2. **Assistant conversationnel :** Posez vos questions en français ou en anglais sur le dataset configuré. Les réponses SQL, tableaux et graphiques pertinents sont affichés dans la conversation; la recherche sémantique et les publications sources ne sont disponibles qu'en mode arXiv.
3. **Données :** Consultez les tables/colonnes autorisées et demandez un aperçu borné à 10 lignes via le QueryExecutor existant. Les résultats restent soumis aux contrôles SQL du Backend.
4. **Profilage CSV local :** Inspectez un CSV téléversé dans l'application Streamlit. Ce profilage n'importe pas le fichier dans PostgreSQL et ne modifie pas le dataset actif.
5. **Historique de session :** Les échanges restent disponibles pendant la session Streamlit; « Nouvelle conversation » les efface. Ils ne sont pas persistés dans PostgreSQL.

Le dataset actif demeure configuré pour tout le processus avec `DB_NAME` et `DB_ALLOWED_QUERY_TABLES`; l'interface ne propose pas de bascule de dataset par utilisateur. Aucun service Backend d'import CSV/JSON n'est actuellement disponible. Rendre un fichier téléversé actif nécessitera un mécanisme Backend dédié pour charger les données, vérifier le schéma et mettre à jour l'allowlist de manière contrôlée.

Le serveur Streamlit est configuré pour écouter uniquement sur `127.0.0.1`.
Ne remplacez pas cette adresse par une interface réseau avant d'avoir mis en
place une authentification et une autorisation adaptées à votre environnement.

Pour les résultats tabulaires, le sélecteur de visualisation ne propose que les graphiques compatibles avec les colonnes retournées. Les erreurs destinées à l'utilisateur ne divulguent pas les détails de connexion ou les erreurs internes.

---

## 5. Exécution des Tests Automatisés

Lancer les tests unitaires et les tests d'interface Streamlit avec des services simulés :

```powershell
python -m pytest -q
```

Les tests d'interface se trouvent dans `tests/test_app.py`; ils utilisent `streamlit.testing.v1.AppTest` et des mocks, sans appeler Gemini ni modifier une base réelle. Le test PostgreSQL de timeout est opt-in et nécessite une base de test configurée avec `DATASENSE_TEST_DATABASE_URL`. Les tests du pipeline dynamique (`tests/test_nl2sql_pipeline_integration.py`) utilisent PostgreSQL réel et un LLM simulé; ils créent puis suppriment uniquement des tables `ds507_*`, et refusent de se connecter si le nom de la base ne se termine pas par `_test` ou `_tests`. Les tests qui utilisent la configuration locale de la base doivent être lancés uniquement avec une base de test dédiée.

Pour exécuter les tests du pipeline sur une base dédiée :

```powershell
$env:DATASENSE_TEST_DATABASE_URL = "postgresql+psycopg2://<user>:<password>@localhost:5544/datasense_test"
python -m pytest -q tests/test_nl2sql_pipeline_integration.py
```

Le dataset d'intégration synthétique couvre les filtres, tris, agrégations, jointures et sous-requêtes. Tous les appels Gemini restent simulés; la base `datasense` persistante du Compose n'est pas une base de test et ne doit pas être utilisée pour ces tests.

Les tests du fallback Gemini sont simulés et ne vérifient ni la disponibilité live des modèles ni les quotas du projet :

```powershell
python -m pytest -q tests/test_llm_service.py tests/test_settings.py tests/test_nl2sql_service.py tests/test_question_orchestrator.py tests/test_app.py
```

Le fonctionnement, les limites de quota et le test live optionnel sont détaillés dans [`docs/GEMINI_MODEL_FALLBACK.md`](docs/GEMINI_MODEL_FALLBACK.md).

Dernière vérification locale documentée : **310 réussis, 10 ignorés**. Les tests ignorés sont les tests PostgreSQL opt-in, faute de `DATASENSE_TEST_DATABASE_URL`; aucun appel Gemini réel n'a été effectué. Les détails et les limites sont dans [`docs/BACKEND_IA.md`](docs/BACKEND_IA.md).

---

## 6. Sécurité des requêtes SQL

Les requêtes PostgreSQL générées sont analysées avec SQLGlot avant exécution. La politique de validation, les limites, les fonctions autorisées et les protections PostgreSQL sont décrites dans [`docs/SQL_SECURITY.md`](docs/SQL_SECURITY.md).

Le moteur NL2SQL construit son contexte à partir du schéma PostgreSQL public réellement introspecté, limité aux tables explicitement configurées dans `DB_ALLOWED_QUERY_TABLES`. Pour utiliser Olist ou un autre dataset relationnel, définissez `DB_NAME` et cette allowlist dans `.env`, puis redémarrez l'application. Le dataset est configuré pour tout le processus : il n'existe pas de sélection par requête ni d'isolation par utilisateur. En mode Olist ou dataset utilisateur, l'orchestrateur ne lance pas la recherche sémantique arXiv et synthétise uniquement les résultats SQL. Les clés et relations disponibles sont transmises à Gemini avec le contexte; toute requête produite est ensuite contrôlée par SQLGlot avant exécution. L'importeur CSV de l'interface reste limité au profilage local et ne remplace pas la base PostgreSQL active.

## 7. Bancs d'évaluation NL2SQL

La banque arXiv active contient 10 questions dans
`data/evaluation/questions.json`. Pour rejouer cette Baseline A :

```powershell
python scripts/evaluate_baseline_a.py
```

Le mode DS-508 ajoute une banque distincte de 15 questions fondée sur le
fixture e-commerce synthétique DS-507. Il exécute le pipeline orchestrateur
complet, compare les résultats aux réponses attendues et enregistre le rapport
dans `reports/ds507_ecommerce_evaluation.json`. Il nécessite PostgreSQL de test
et Gemini en direct; aucun résultat DS-508 n'est affirmé avant l'exécution :

```powershell
$env:DATASENSE_TEST_DATABASE_URL = "postgresql+psycopg2://<user>:<password>@localhost:5544/datasense_test"
python scripts/evaluate_baseline_a.py --user-dataset --seed-test-dataset
```

Le seed est opt-in et recrée uniquement les tables `ds507_*`, après contrôle
que le nom de la base finit par `_test` ou `_tests`. N'utilisez pas la base
persistante de démonstration `datasense`. Pour une évaluation partielle, ajoutez
par exemple `--limit 1`; omettez `--seed-test-dataset` si le fixture est déjà
présent. Le délai par défaut est de 8 secondes entre questions pour limiter le
rythme des appels Gemini.

La banque, les dénominateurs des métriques et la grille de notation humaine sont
décrits dans [`docs/EVALUATION_DS508.md`](docs/EVALUATION_DS508.md). Les tests
unitaires valident la structure et les SQL de référence sans appeler Gemini;
les tests PostgreSQL opt-in réutilisent le même fixture avec un LLM simulé.

---

## 8. Recherche sémantique des publications

L'orchestrateur classe les demandes en SQL, sémantique ou mixtes avec une réponse JSON Gemini validée. Au plus cinq résumés sont transmis à Gemini; leur contenu est traité comme donnée non fiable, jamais comme instruction.

Le fichier brut doit être placé dans `data/raw/arxiv-metadata-oai-snapshot.json`. Après avoir importé les publications, créez la table pgvector :

```powershell
Get-Content .\sql\06_create_papers_semantic.sql | docker compose exec -T db psql -v ON_ERROR_STOP=1 -U postgres -d datasense
```

L'import du snapshot reste en flux et se reprend par lots. La génération complète des embeddings est facultative et peut être coûteuse sur plusieurs millions de résumés :

```powershell
python scripts/08_generate_paper_embeddings.py
```

Les tests utilisent des enregistrements synthétiques et n'ouvrent pas le snapshot de 5,4 Go. Les tests sémantiques utilisent des mocks. Le test PostgreSQL opt-in vérifie le mode read-only et le timeout via `DATASENSE_TEST_DATABASE_URL`.

Les détails du routage, des erreurs, du schéma et des commandes sont dans [`docs/RECHERCHE_SEMANTIQUE.md`](docs/RECHERCHE_SEMANTIQUE.md).
