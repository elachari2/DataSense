# DATASENSE — RAPPORT D'AUDIT TECHNIQUE COMPLET DU RÉPERTOIRE
## ÉVALUATION TECHNIQUE PRÉ-SPRINT 3 & ÉTAT DES LIEUX ARCHITECTURAL

**Date de l'audit :** 18 novembre 2026  
**Auditeur :** Senior Software Architect, Senior Data Engineer, Senior AI Engineer & Technical Project Auditor  
**Projet :** DataSense — Plateforme Intelligente d'Analyse de Données E-commerce (Olist NL2SQL & Recherche Sémantique)  
**Périmètre audité :** Semaine 1, Semaine 2, Travaux Préliminaires, Infrastructure et Prototypes Existants (Strictement Pré-Sprint 3)  
**Branche principale :** `main` (synchronisée avec `origin/main` à `37fc0fd`)  

---

## SOMMAIRE EXÉCUTIF

Le projet **DataSense** a pour ambition de concevoir un assistant conversationnel analytique appliqué au dataset e-commerce brésilien **Olist**, combinant Data Engineering relationnel, recherche sémantique vectorielle (`pgvector`) et génération de requêtes SQL assistée par LLM (NL2SQL), le tout orchestré via une interface Streamlit.

L'équipe est composée de deux collaborateurs aux attributions théoriques complémentaires :
- **Responsable A (Data Engineering) :** Exploration, validation, prétraitement, modélisation relationnelle, ingestion PostgreSQL, vectorisation des avis clients (`sentence-transformers`), stockage `pgvector` et questions de référence.
- **Responsable B (Backend & Intelligence Artificielle) :** Architecture backend, intégration LLM (API Gemini), Schema Linking, pipeline NL2SQL (génération, validation `sqlglot`, exécution), interface Streamlit et banc d'évaluation automatisé (30 questions étalons).

### Synthèse des constats techniques majeurs :

1. **Avancement asymétrique marqué entre les deux axes :**
   - **Responsable A (Salma Gouihya)** a réalisé un travail approfondi de Data Engineering et d'expérimentation sémantique (commits `bf998fa` et `37fc0fd`) : scripts d'exploration complets, validation d'intégrité référentielle, gestion fine des doublons complexes sur les avis, conception du schéma SQL DDL (5 tables), requêtes analytiques métier, pipeline d'importation PostgreSQL par lots, et prototypes de recherche sémantique multilingue.
   - **Responsable B (Zoubaida El Achari)** a mis en place le socle d'infrastructure initial le 11 novembre (`491b32c`, `7cbd5cc`, `b144b44`) : configuration Docker (`PostgreSQL 16` + `pgvector`), connecteur SQLAlchemy minimaliste (`src/db.py`), squelette Streamlit (`app.py`), et fichier `README.md`. **Cependant, l'ensemble des livrables IA et NL2SQL assignés au Responsable B est totalement absent (0 % d'implémentation) : aucun appel API Gemini, aucun prompt template, aucun module de Schema Linking, aucun parseur/validateur SQL, et aucune question d'évaluation.**

2. **État de la base de données en direct : Base vide malgré l'infrastructure active :**
   - Le conteneur Docker `datasense_db` tourne correctement sur le port `5544` avec l'extension `vector` activée.
   - **Néanmoins, le schéma `public` de PostgreSQL ne contient actuellement aucune table (`[]`).** Le script DDL (`sql/05_create_schema.sql`) et le script d'ingestion (`scripts/05_import_postgresql.py`) n'ont pas été appliqués à l'instance en cours d'exécution. Les données brutes Olist sont absentes du répertoire (exclues par `.gitignore`).

3. **Recherche sémantique : Prototypes avancés mais stockage vectoriel non matérialisé :**
   - Le modèle multilingue retenu (`paraphrase-multilingual-MiniLM-L12-v2`, 384 dimensions) a été validé fonctionnellement en mémoire.
   - Le commit `37fc0fd` (intitulé *"Week 3:Add pgvector embeddings generation and semantic search"*) introduit le script de génération par lots (`scripts/08_generate_embeddings.py`) et la recherche CLI (`scripts/09_test_recherche_pgvector.py`). Cependant, **la table cible `reviews_semantic` n'a aucune définition DDL dans le projet**, la vue `reviews_semantic_source` est inexistante, et **aucun embedding n'est actuellement stocké en base de données**.

4. **Niveau de maturité globale :** **Niveau 1+ (Prototype initial en Data Engineering / Infrastructure brute sans couche IA)**. L'application Streamlit n'est qu'un profileur générique de fichiers CSV locaux et ne dispose d'aucune interaction avec le schéma Olist ou un quelconque LLM.

---

## 1. STRUCTURE COMPLÈTE DU RÉPERTOIRE

Le projet compte exactement **25 fichiers suivis sous Git**, complétés par des répertoires locaux et virtuels.

```
DataSense/
├── .env                                # Configuration locale des variables d'environnement (non suivi)
├── .env.example                        # Modèle de configuration (suivi)
├── .gitignore                          # Règles d'exclusion Git (.venv, .env, data/raw/, data/olist/, etc.)
├── app.py                              # Interface utilisateur Streamlit (squelette d'aperçu CSV)
├── docker-compose.yml                  # Définition du service PostgreSQL 16 + pgvector
├── README.md                           # Documentation d'installation et prérequis
├── requirements.txt                    # Dépendances Python déclarées
├── data/                               # Données du projet
│   ├── raw/                            # Répertoire prévu pour les données brutes (vide, ignoré)
│   ├── olist/                          # Répertoire Olist ciblé par les scripts (absent localement, ignoré)
│   └── test_orders.csv                 # Échantillon de test (10 commandes, suivi)
├── docs/                               # Documentation technique et rapports (initialement vide)
├── reports/                            # Rapports d'analyse et de profilage générés par Responsible A
│   ├── 01_missing_values.csv           # Inventaire des valeurs manquantes par colonne
│   ├── 01_profiling_summary.csv        # Résumé des volumes, colonnes et doublons des 5 tables
│   ├── 02_integrity_validation.csv     # Résultat des contrôles de clés et d'intégrité référentielle
│   ├── 03_repeated_reviews.csv         # Analyse des 814 review_id dupliqués
│   └── 04_reviews_detail.csv           # Ventilation détaillée des avis répétés par client/commande
├── scripts/                            # Scripts de traitement, d'ingestion et d'expérimentation
│   ├── 01_exploration_dataset.py       # Profilage automatique des 5 fichiers Olist
│   ├── 02_validation_donnees.py        # Contrôles de clés primaires, étrangères, notes et dates
│   ├── 03_analyse_reviews.py           # Détection et typage des doublons sur les avis clients
│   ├── 04_analyse_reviews_detail.py    # Agrégation fine des avis multi-commandes/multi-clients
│   ├── 05_import_postgresql.py         # Pipeline d'ingestion par lots (chunksize=5000) vers PostgreSQL
│   ├── 06_test_modele_multilingue.py   # Test SentenceTransformers (français vs portugais)
│   ├── 07_test_recherche_semantique.py # Prototype de recherche sémantique en mémoire sur 5 000 avis
│   ├── 08_generate_embeddings.py       # Génération et insertion vectorielle dans reviews_semantic
│   └── 09_test_recherche_pgvector.py   # Requêteur CLI de similarité cosinus via l'opérateur <=> pgvector
├── sql/                                # Scripts SQL
│   ├── 01_analyses_metier.sql          # 6 requêtes SQL analytiques de référence
│   └── 05_create_schema.sql            # Script DDL de création des 5 tables Olist et de leurs index
├── src/                                # Code source Python applicatif
│   ├── __init__.py                     # Marqueur de package Python
│   └── db.py                           # Fabrique de moteur SQLAlchemy et test de connectivité
├── tests/                              # Répertoire de tests automatisés (vide, aucun test unitaire)
└── .venv/                              # Environnement virtuel Python 3.12 (exclu de Git)
```

### Analyse des répertoires techniques :
- **`.venv/`** : Environnement virtuel Python 3.12.10. Plusieurs dépendances de `requirements.txt` y sont installées (`pandas`, `streamlit`, `SQLAlchemy`, `psycopg2-binary`, `pgvector`, `sqlglot`), mais `sentence-transformers` et PyTorch ne sont pas installés dans cet environnement.
- **`data/raw/` et `data/olist/`** : Répertoires de données exclus du suivi Git via `.gitignore`. Les 5 CSV officiels d'Olist ne sont pas présents sur le disque workspace.
- **`tests/`** : Répertoire créé à l'initialisation mais rigoureusement vide. Absence totale de tests unitaires (`pytest`) ou d'intégration.
- **`docs/`** : Répertoire créé à l'initialisation mais resté vierge jusqu'au présent rapport d'audit.

---

## 2. AUDIT DE LA BASE DE DONNÉES ET DU DATA ENGINEERING (RESPONSABLE A)

### 2.1 Infrastructure PostgreSQL et Docker
- **Image Docker :** `pgvector/pgvector:pg16` (PostgreSQL version `16.15 (Debian 16.15-1.pgdg12+2)`).
- **Conteneur :** `datasense_db` mappé sur l'hôte au port `5544` (interne `5432`).
- **Base de données :** `datasense`, utilisateur `postgres`, mot de passe `postgres`.
- **Extension pgvector :** L'extension `vector` est active (`SELECT COUNT(*) FROM pg_extension WHERE extname='vector'` retourne `1`).
- **État réel des tables (Vérification en lecture seule) :**
  - Schéma `public` : **0 table**.
  - Aucune table n'a été matérialisée dans le conteneur actif. Le volume `pgdata` est actuellement vide de tables applicatives.

### 2.2 Modélisation relationnelle et DDL (`sql/05_create_schema.sql`)
Le schéma relationnel conçu par le Responsable A couvre 5 tables du périmètre Olist :
1. `customers` : Clé primaire `customer_id`. Clé unique client `customer_unique_id`.
2. `orders` : Clé primaire `order_id`. Clé étrangère `customer_id` référençant `customers(customer_id)`. Statut et 5 horodatages de cycle de commande.
3. `order_items` : Clé primaire composite `(order_id, order_item_id)`. Clé étrangère `order_id` référençant `orders(order_id)`. Prix et frais de port.
4. `order_payments` : Clé primaire composite `(order_id, payment_sequential)`. Clé étrangère `order_id` référençant `orders(order_id)`.
5. `order_reviews` : Clé primaire composite `(review_id, order_id)`. Clé étrangère `order_id` référençant `orders(order_id)`. Contrainte `CHECK (review_score BETWEEN 1 AND 5)`.

**Index d'optimisation créés :**
- `idx_orders_customer` sur `orders(customer_id)`
- `idx_items_order` sur `order_items(order_id)`
- `idx_payments_order` sur `order_payments(order_id)`
- `idx_reviews_order` sur `order_reviews(order_id)`
- `idx_customers_unique_id` sur `customers(customer_unique_id)`

### 2.3 Analyse du jeu de données Olist (Preuves issues des rapports générés)
D'après les analyses archivées dans `reports/` :

| Table Olist | Lignes réelles | Colonnes | Valeurs Manquantes Clés | Doublons de Clés Identifiés |
|---|---|---|---|---|
| `olist_customers_dataset.csv` | 99 441 | 5 | 0 | 0 |
| `olist_orders_dataset.csv` | 99 441 | 8 | `order_approved_at` (160), `delivered_carrier` (1 783), `delivered_customer` (2 965) | 0 |
| `olist_order_items_dataset.csv` | 112 650 | 7 | 0 | 0 |
| `olist_order_payments_dataset.csv` | 103 886 | 5 | 0 | 0 |
| `olist_order_reviews_dataset.csv` | 99 224 | 7 | `review_comment_title` (87 656 soit 88,34 %), `review_comment_message` (58 247 soit 58,7 %) | **814 doublons** sur `review_id` seul |

### 2.4 Traitement spécifique des avis clients (Reviews)
L'audit met en évidence une analyse poussée du problème des avis répétitifs par le Responsable A (`scripts/03_analyse_reviews.py` et `scripts/04_analyse_reviews_detail.py`) :
- 814 `review_id` apparaissent plusieurs fois dans le fichier source, car un même formulaire d'avis a été transmis pour plusieurs commandes ou plusieurs articles achetés simultanément.
- Sur 99 224 avis, seuls **40 977 avis** contiennent un texte de commentaire non vide (`review_comment_message`).
- **Décision architecturale majeure :** Le Responsable A a défini une clé primaire composite `(review_id, order_id)` dans `order_reviews`, évitant ainsi le rejet d'enregistrements lors de l'ingestion relationnelle.

### 2.5 Pipeline d'ingestion (`scripts/05_import_postgresql.py`)
- Lecture par lots de 5 000 lignes (`chunksize=5000`) avec insertion par blocs de 1 000 via SQLAlchemy `to_sql`.
- Prétraitement rigoureux des dates via `pd.to_datetime(..., errors="coerce")`.
- Conversion sécurisée des entiers avec gestion des `NaN` en `None`/`NULL`.
- Encapsulation transactionnelle via `with engine.begin()`.
- Contrôle de non-écrasement (lève une exception si une table contient déjà des données).
- **Statut d'exécution :** Script prêt et fonctionnel, mais non exécuté dans l'environnement actuel (base vierge).

### 2.6 État réel des Embeddings et de pgvector
- **Modèle sélectionné :** `paraphrase-multilingual-MiniLM-L12-v2` (dimension 384). Validé pour sa capacité à projeter des requêtes en français sur des avis en portugais brésilien (`scripts/06_test_modele_multilingue.py`).
- **Génération vectorielle (`scripts/08_generate_embeddings.py`) :**
  - Conçu pour vectoriser les avis ayant un `review_comment_message` non vide.
  - Insertion avec `ON CONFLICT (review_id, order_id) DO NOTHING` et typage `Vector(384)`.
  - **Anomalie critique :** Le script effectue un `INSERT INTO reviews_semantic`, or **la table `reviews_semantic` n'est définie nulle part dans les scripts SQL**. Aucun `CREATE TABLE reviews_semantic (review_id VARCHAR, order_id VARCHAR, review_text TEXT, embedding vector(384), PRIMARY KEY(review_id, order_id))` n'existe dans le dépôt.
  - **Constat factuel :** **0 vecteur n'est stocké en base.** La vectorisation est restée au stade de script prototype.

---

## 3. AUDIT DU BACKEND ET DE L'INTELLIGENCE ARTIFICIELLE (RESPONSABLE B)

### 3.1 Architecture Backend existante
L'architecture backend actuelle est ultra-minimale et se résume à un unique module : `src/db.py` (23 lignes).
- Fournit la fonction `get_engine()` construisant une URL SQLAlchemy psycopg2 à partir de `.env`.
- Fournit la fonction `test_connection()` vérifiant la version de PostgreSQL et la présence de l'extension `vector`.
- Ne contient aucune couche de service, aucun contrôleur, aucun gestionnaire de session avancé, aucun pool de connexions configuré, ni aucun mécanisme de journalisation (`logging`).

### 3.2 Évaluation des composants IA et NL2SQL attendus

| Composant Attendu (Responsable B) | Statut Réel Constaté | Preuve dans le Dépôt | Observations Techniques |
|---|---|---|---|
| **Intégration LLM (API Gemini)** | **NON DÉMARRÉ (0 %)** | Aucune référence dans le code | Aucune dépendance (`google-generativeai`), aucune variable de clé API, aucun client instancié. Mentionné uniquement comme idée alternative dans `README.md`. |
| **Intégration LLM alternative (Groq)** | **NON DÉMARRÉ (0 %)** | `README.md:29` uniquement | Aucun SDK `groq` installé ni fichier d'appel. |
| **Schema Linking** | **NON DÉMARRÉ (0 %)** | Aucune présence | Aucun module d'extraction de schéma, aucun mappage d'entités, aucun injecteur de DDL dans un contexte de prompt. |
| **Ingénierie de Prompts NL2SQL** | **NON DÉMARRÉ (0 %)** | Aucune présence | Aucun template de prompt système, aucun prompt few-shot. |
| **Validation SQL (`sqlglot`)** | **NON DÉMARRÉ (0 %)** | `requirements.txt:7` | Le paquet `sqlglot` est listé dans `requirements.txt`, mais n'est importé dans aucun fichier Python du dépôt. |
| **Exécution & Sécurisation SQL** | **NON DÉMARRÉ (0 %)** | Aucune présence | Aucun exécuteur en lecture seule, aucune vérification AST contre les injections (`DROP`, `DELETE`, `UPDATE`). |
| **Jeuset d'évaluation (30 questions)** | **NON DÉMARRÉ (0 %)** | Aucune présence | Le benchmark d'évaluation NL2SQL n'existe sous aucun format (ni JSON, ni CSV, ni SQL). |
| **Tests automatisés de la baseline** | **NON DÉMARRÉ (0 %)** | Répertoire `tests/` vide | Aucun script de test de précision ou de taux de succès des requêtes générées. |

### 3.3 Audit de l'application Streamlit (`app.py`)
Le fichier `app.py` (36 lignes) constitue un prototype exploratoire générique déconnecté de la mission NL2SQL :
- **Barre latérale :** Affiche l'état de la connexion PostgreSQL via `test_connection()`.
- **Zone principale :** Propose un `st.file_uploader` invitant l'utilisateur à téléverser un fichier CSV quelconque.
- **Fonctionnalités :** Calcule le nombre de lignes, colonnes, doublons, affiche un aperçu des 50 premières lignes et un tableau des valeurs manquantes.
- **Écart architectural :** L'application ne contient **aucun champ de saisie de question en langage naturel**, aucun affichage de résultat SQL, aucun graphique de visualisation, et ne communique pas avec la base de données PostgreSQL pour interroger les tables Olist.

---

## 4. RECONSTRUCTION DE L'ARCHITECTURE ACTUELLE

### 4.1 Architecture Réelle vs Architecture Cible
L'architecture actuelle du dépôt se compose de scripts indépendants et d'une interface déconnectée, loin du pipeline intégré envisagé.

```mermaid
flowchart TD
    subgraph DataEngineering["DATA ENGINEERING (Responsable A)"]
        RawCSVs["Fichiers Olist bruts (data/olist/) [NON SUIVIS]"]
        ExpScript["01_exploration_dataset.py"]
        ValScript["02_validation_donnees.py"]
        RevScript["03 & 04 analyse_reviews.py"]
        Reports["Rapports CSV (reports/) [EXISTANTS]"]
        DDL["sql/05_create_schema.sql [EXISTANT]"]
        ImportScript["05_import_postgresql.py [NON EXÉCUTÉ]"]
        BizSQL["sql/01_analyses_metier.sql [EXISTANT]"]
        
        RawCSVs --> ExpScript --> Reports
        RawCSVs --> ValScript --> Reports
        RawCSVs --> RevScript --> Reports
        DDL -.-> ImportScript
        RawCSVs -.-> ImportScript
    end

    subgraph SemanticPrototype["PROTOTYPES SÉMANTIQUES (Responsable A)"]
        SentenceModel["SentenceTransformer (paraphrase-multilingual)"]
        Test06["06_test_modele_multilingue.py [FONCTIONNEL]"]
        Test07["07_test_recherche_semantique.py [EN MÉMOIRE]"]
        Script08["08_generate_embeddings.py [BLOQUÉ: DDL MANQUANT]"]
        Script09["09_test_recherche_pgvector.py [BLOQUÉ: DONNÉES VIDES]"]
        
        SentenceModel --> Test06
        SentenceModel --> Test07
        SentenceModel --> Script08
        SentenceModel --> Script09
    end

    subgraph Database["INFRASTRUCTURE DATABASE (Responsable B + A)"]
        DockerDB[("PostgreSQL 16 + pgvector (Docker: 5544)")]
        TablesOlist[("Tables Olist (5 tables) [0 LIGNE ACTUELLEMENT]")]
        TableVector[("reviews_semantic [NON CRÉÉE]")]
        
        DockerDB --- TablesOlist
        DockerDB -.- TableVector
        ImportScript -.->|Devrait charger| TablesOlist
        Script08 -.->|Devrait alimenter| TableVector
        Script09 -.->|Devrait interroger| TableVector
    end

    subgraph BackendAI["BACKEND & AI (Responsable B) - ÉTAT ACTUEL"]
        DBMod["src/db.py (get_engine, test_connection)"]
        GeminiClient["Client Gemini API [NON IMPLÉMENTÉ]"]
        SchemaLinker["Schema Linking [NON IMPLÉMENTÉ]"]
        NL2SQL["Pipeline NL2SQL [NON IMPLÉMENTÉ]"]
        SqlglotVal["Validateur sqlglot [NON IMPLÉMENTÉ]"]
        EvalBench["Benchmark 30 questions [NON IMPLÉMENTÉ]"]
        
        DBMod --> DockerDB
    end

    subgraph Frontend["FRONTEND (Responsable B)"]
        StreamlitApp["app.py (Streamlit)"]
        CSVUpload["Aperçu CSV Téléversé [FONCTIONNEL]"]
        DBStatus["État Connexion DB [FONCTIONNEL]"]
        NL2SQLUI["Interface Chat NL2SQL [NON IMPLÉMENTÉ]"]
        
        StreamlitApp --> DBStatus
        StreamlitApp --> CSVUpload
        DBStatus --> DBMod
    end

    classDef existing fill:#d4edda,stroke:#28a745,stroke-width:2px;
    classDef partial fill:#fff3cd,stroke:#ffc107,stroke:#ffc107,stroke-width:2px;
    classDef missing fill:#f8d7da,stroke:#dc3545,stroke-width:2px,stroke-dasharray: 5 5;

    class ExpScript,ValScript,RevScript,Reports,DDL,BizSQL,Test06,Test07,DockerDB,DBMod,StreamlitApp,CSVUpload,DBStatus existing;
    class ImportScript,Script08,Script09 partial;
    class RawCSVs,TablesOlist,TableVector,GeminiClient,SchemaLinker,NL2SQL,SqlglotVal,EvalBench,NL2SQLUI missing;
```

---

## 5. ANALYSE DÉTAILLÉE DES CONTRIBUTIONS PAR RESPONSABLE

### 5.1 Responsable A — Data Engineering (Salma Gouihya)

| Tâche | Fichiers / Preuves | Statut d'Implémentation | Observations Techniques |
|---|---|---|---|
| **Exploration du Dataset** | `scripts/01_exploration_dataset.py`, `reports/01_profiling_summary.csv`, `reports/01_missing_values.csv` | **TERMINÉ (DONE)** | Script autonome robuste, gestion des encodages, export de métriques précises sur les 5 tables. |
| **Validation de l'intégrité** | `scripts/02_validation_donnees.py`, `reports/02_integrity_validation.csv` | **TERMINÉ (DONE)** | Contrôle systématique des doublons, validation des clés étrangères, cohérence des notes (1-5) et parsing des dates. |
| **Analyse fine des avis** | `scripts/03_analyse_reviews.py`, `scripts/04_analyse_reviews_detail.py`, `reports/03_repeated_reviews.csv`, `reports/04_reviews_detail.csv` | **TERMINÉ (DONE)** | Identification cruciale des 814 doublons de `review_id` et analyse des avis multi-commandes/multi-clients. |
| **Modélisation relationnelle (DDL)** | `sql/05_create_schema.sql` | **TERMINÉ (DONE)** | Schéma 3NF propre pour les 5 tables Olist avec index de jointure et clé composite `(review_id, order_id)`. |
| **Requêtes métiers de référence** | `sql/01_analyses_metier.sql` | **TERMINÉ (DONE)** | 6 requêtes SQL analytiques de référence (chiffre d'affaires, délais, distribution des avis). |
| **Pipeline d'import PostgreSQL** | `scripts/05_import_postgresql.py` | **PARTIEL (PARTIAL)** | Code d'ingestion complet et sécurisé par lots, mais **non exécuté dans le conteneur actuel** (base vide). |
| **Validation modèle multilingue** | `scripts/06_test_modele_multilingue.py` | **TERMINÉ (DONE)** | Démonstration réussie de la similarité cosinus cross-lingue (français/portugais) avec MiniLM. |
| **Prototype recherche sémantique** | `scripts/07_test_recherche_semantique.py` | **PARTIEL (PARTIAL)** | Démonstration en mémoire sur échantillon. Contient un bug de pilote (`postgresql+psycopg`) et cible une vue non créée (`reviews_semantic_source`). |
| **Génération d'embeddings pgvector** | `scripts/08_generate_embeddings.py` | **PARTIEL (PARTIAL)** | Poussé sous l'intitulé "Week 3". Logique d'insertion vectorielle en lots prête, mais **la table `reviews_semantic` n'a aucun DDL et n'existe pas en base**. |
| **Recherche vectorielle pgvector** | `scripts/09_test_recherche_pgvector.py` | **PARTIEL (PARTIAL)** | Poussé sous l'intitulé "Week 3". Script CLI interactif prêt, mais bloqué car `reviews_semantic` est absente et vide. |
| **Questions d'évaluation (30 NL2SQL)** | Inexistant | **NON DÉMARRÉ (NOT STARTED)** | Les 30 questions de référence pour l'évaluation NL2SQL n'ont pas été formulées ni validées. |

### 5.2 Responsable B — Backend & IA (Zoubaida El Achari)

| Tâche | Fichiers / Preuves | Statut d'Implémentation | Observations Techniques |
|---|---|---|---|
| **Structure initiale & Docker** | `docker-compose.yml`, `.gitignore`, `src/__init__.py` | **TERMINÉ (DONE)** | Configuration fonctionnelle de `pgvector/pgvector:pg16` sur le port 5544 avec volume persistant `pgdata`. |
| **Couche de connexion DB** | `src/db.py`, `.env.example`, `.env` | **TERMINÉ (DONE)** | Moteur SQLAlchemy configuré avec `psycopg2-binary`, fonction `test_connection()` opérationnelle. |
| **Documentation de démarrage** | `README.md` | **TERMINÉ (DONE)** | Guide d'installation pas-à-pas concis et sélection technologique préliminaire. |
| **Squelette d'interface Streamlit** | `app.py`, `data/test_orders.csv` | **PARTIEL (PARTIAL)** | Interface fonctionnelle pour l'inspection de CSV locaux et statut DB, mais **aucun composant d'interaction avec Olist ni IA**. |
| **Intégration LLM (Gemini API)** | Inexistant | **NON DÉMARRÉ (NOT STARTED)** | Aucun code, aucune clé, aucun client d'inférence. |
| **Configuration Prompts & Templates** | Inexistant | **NON DÉMARRÉ (NOT STARTED)** | Aucun template de prompt structuré pour la génération SQL. |
| **Schema Linking** | Inexistant | **NON DÉMARRÉ (NOT STARTED)** | Aucun mécanisme de détection de tables, colonnes ou relations injectées dans le LLM. |
| **Pipeline de génération NL2SQL** | Inexistant | **NON DÉMARRÉ (NOT STARTED)** | Aucun traitement de questions en langage naturel vers SQL. |
| **Validation SQL (`sqlglot`)** | `requirements.txt:7` | **NON DÉMARRÉ (NOT STARTED)** | Dépendance déclarée mais jamais importée ni exploitée. |
| **Exécution & Sécurisation SQL** | Inexistant | **NON DÉMARRÉ (NOT STARTED)** | Aucun bac à sable d'exécution ni sanitisation des requêtes générées. |
| **Banc d'évaluation automatique** | `tests/` (vide) | **NON DÉMARRÉ (NOT STARTED)** | Aucun framework d'évaluation d'exactitude d'exécution ou d'équivalence SQL. |

### 5.3 Travaux Partagés et Points de Friction Détectés

1. **Absence d'automatisation de l'initialisation DB :**
   - Responsable B a configuré le conteneur Docker sans script d'initialisation automatique (pas de montage dans `/docker-entrypoint-initdb.d/`).
   - Responsable A a écrit le DDL dans `sql/05_create_schema.sql`, mais celui-ci nécessite une exécution manuelle via `psql` ou un script Python d'orchestration qui n'a pas été automatisé.
2. **Incompatibilité de pilote PostgreSQL :**
   - Dans `requirements.txt`, Responsable B a fixé `psycopg2-binary`.
   - Dans `scripts/07_test_recherche_semantique.py`, Responsable A a codé `drivername="postgresql+psycopg"` (Psycopg 3), entraînant un échec immédiat d'exécution si psycopg 3 n'est pas installé. (Le problème a été corrigé dans `scripts/05_import_postgresql.py` lors du commit `37fc0fd`, mais est resté dans le script `07`).
3. **Conventions de nommage de répertoires divergentes :**
   - Le `README.md` rédigé par Responsable B indique que les fichiers bruts doivent être placés dans `data/raw/`.
   - Tous les scripts écrits par Responsable A recherchent explicitement les fichiers dans `data/olist/`.
4. **Cloisonnement architectural des scripts :**
   - Les scripts de `scripts/` n'utilisaient pas initialement le module `src/db.py`.
   - Les scripts récents (`08` et `09`) ont dû insérer artificiellement `sys.path.insert(0, str(BASE_DIR))` pour importer `src.db`, soulignant un manque d'architecture de package partagé unifiée.

---

## 6. RECONSTRUCTION DU PROGRÈS SEMAINE PAR SEMAINE

### SEMAINE 1 (11 novembre – 12 novembre 2026)
- **Objectifs attendus :** Cadrage du projet, mise en place de l'environnement de développement, conteneurisation PostgreSQL avec pgvector, première connexion applicative, exploration initiale et profilage du dataset Olist.
- **Réalisations constatées dans le dépôt :**
  - *Responsable B :* Commits `491b32c`, `7cbd5cc`, `b144b44` le 11/11. Mise en place du `docker-compose.yml`, de `src/db.py`, de `.env.example`, de `README.md` et de `app.py`.
  - *Responsable A :* Commit `bf998fa` le 12/11. Livraison d'un pipeline complet d'exploration (`01_exploration_dataset.py`, `02_validation_donnees.py`), 5 rapports de synthèse CSV, scripts d'analyse des avis (`03`, `04`), script DDL (`sql/05_create_schema.sql`), 6 requêtes d'analyses métiers (`sql/01_analyses_metier.sql`), et premier script d'import (`05_import_postgresql.py`).
- **Livrables validés :** Profilage des données complet, validation d'intégrité, conteneur Docker fonctionnel, schéma DDL écrit.
- **Livrables manquants / retardés :** Exécution du DDL sur la base en production locale, ingestion effective des données brutes dans le conteneur.

### SEMAINE 2 (13 novembre – 17 novembre 2026)
- **Objectifs attendus :**
  - *Responsable A :* Validation du modèle d'embeddings multilingue, configuration du stockage vectoriel `pgvector`, prototypage de la recherche sémantique, préparation des questions étalons.
  - *Responsable B :* Intégration de l'API LLM (Gemini), premier pipeline Schema Linking + NL2SQL élémentaire, intégration Streamlit avec exécution SQL, préparation du banc d'évaluation.
- **Réalisations constatées dans le dépôt :**
  - *Responsable A :* Les scripts `06_test_modele_multilingue.py` et `07_test_recherche_semantique.py` faisaient déjà partie du commit du 12/11. Aucun commit intermédiaire entre le 12 et le 18 novembre.
  - *Responsable B :* **Aucun commit réalisé.** L'ensemble des objectifs de la Semaine 2 assignés au Responsable B est resté vierge.
- **Livrables validés :** Sélection et test du modèle d'embeddings multilingue (`paraphrase-multilingual-MiniLM-L12-v2`).
- **Livrables manquants :** Intégration LLM, Schema Linking, prompt engineering, génération NL2SQL, validation sqlglot, 30 questions de référence, interface conversationnelle Streamlit.

### TRAVAUX DU COMMIT DU 18 NOVEMBRE (Intitulé "Week 3")
- Le commit `37fc0fd` a été poussé le 18/11/2026 à 16h37 par Salma Gouihya avec le message : *"Week 3:Add pgvector embeddings generation and semantic search"*.
- **Contenu :** Correction du pilote dans `05_import_postgresql.py`, ajout de `scripts/08_generate_embeddings.py` et `scripts/09_test_recherche_pgvector.py`.
- **Évaluation :** Ce commit amorce prématurément le code de vectorisation de la Semaine 3 sans que les prérequis de base (création de la table `reviews_semantic`, ingestion des avis Olist en base) n'aient été réalisés.

---

## 7. ÉVALUATION DE LA QUALITÉ TECHNIQUE ET MATRICE DES RISQUES

### 7.1 Analyse Qualité du Code
- **Organisation du code :** Bonne répartition thématique en dossiers (`scripts/`, `sql/`, `reports/`, `src/`). Cependant, les scripts dans `scripts/` sont de nature procédurale et manquent d'encapsulation sous forme de modules ou classes réutilisables.
- **Gestion des dépendances :** Le fichier `requirements.txt` ne fige pas les versions (`==`), ce qui expose le projet à des ruptures de compatibilité lors des futures installations. De plus, `sentence-transformers` est mentionné dans le fichier mais n'est pas présent dans l'environnement virtuel actif.
- **Sécurité et secrets :** Conforme aux bonnes pratiques. Le fichier `.env` est exclu par `.gitignore`, `.env.example` sert de gabarit sans divulguer de données sensibles.
- **Couverture de tests :** **0 %**. Aucune suite de tests automatisée n'existe dans `tests/`.

### 7.2 Registre des Problèmes et Risques Identifiés

| ID | Problème / Dette Technique | Localisation | Gravité | Conséquence Potentielle | Recommandation |
|---|---|---|---|---|---|
| **R-01** | **Absence totale de la couche IA / NL2SQL** | `src/`, `backend/` | **CRITIQUE** | Impossibilité de traiter des requêtes en langage naturel ; objectif fondamental du projet bloqué. | Implémenter en urgence le client Gemini, les templates de prompts et le module d'exécution SQL sécurisé. |
| **R-02** | **Base de données PostgreSQL vide (0 table)** | `datasense_db` (Docker) | **CRITIQUE** | Aucun script ne peut interroger les données relationnelles Olist en direct. | Exécuter le DDL `sql/05_create_schema.sql` puis lancer `scripts/05_import_postgresql.py`. |
| **R-03** | **DDL de la table vectorielle `reviews_semantic` manquant** | `sql/`, `scripts/08` | **CRITIQUE** | Le script `08_generate_embeddings.py` plante immédiatement à l'exécution (`relation does not exist`). | Créer un script SQL `06_create_vector_schema.sql` créant la table avec colonne `vector(384)`. |
| **R-04** | **Incompatibilité du pilote de base de données** | `scripts/07_test_recherche_semantique.py:28` | **ÉLEVÉE** | Échec immédiat du script avec erreur `ModuleNotFoundError: No module named 'psycopg'`. | Aligner la chaîne SQLAlchemy sur `postgresql+psycopg2`. |
| **R-05** | **Dépendance manquante dans le venv (`sentence-transformers`)** | `.venv`, `requirements.txt` | **ÉLEVÉE** | Impossibilité de lancer les scripts d'embeddings sans installer la bibliothèque et PyTorch. | Installer `sentence-transformers` dans l'environnement virtuel `.venv`. |
| **R-06** | **Incohérence des chemins de données brutes** | `README.md` vs `scripts/01-05` | **MOYENNE** | Risque d'erreur `FileNotFoundError` selon l'endroit où le développeur dépose les fichiers Olist. | Harmoniser sur un unique répertoire (ex: `data/olist/` ou `data/raw/`). |
| **R-07** | **Déconnexion de l'application Streamlit** | `app.py` | **MOYENNE** | L'UI ne sert pour l'instant que d'inspecteur de CSV au lieu de vitrine NL2SQL. | Refondre `app.py` pour intégrer un champ de chat, un visualiseur de requêtes SQL et de tables. |
| **R-08** | **Absence du jeu d'évaluation (30 questions)** | Racine / `tests/` | **MOYENNE** | Impossible de mesurer objectivement la précision du NL2SQL (baseline manquante). | Rédiger et valider le fichier structuré des 30 questions de référence avec SQL attendu. |
| **R-09** | **Couverture de tests automatisés nulle** | `tests/` | **MOYENNE** | Risque de régression silencieuse lors de l'intégration des futurs modules backend. | Introduire `pytest` avec des tests de connectivité, de parsing et de validation de schéma. |
| **R-10** | **Dépendances non épinglées** | `requirements.txt` | **FAIBLE** | Instabilité des builds futurs en cas de mise à jour majeure d'un paquet tiers. | Figer les versions des dépendances (`package==x.y.z`). |

---

## 8. TABLEAU DE BORD DE L'ÉTAT DU PROJET

| Domaine / Composant | Responsable | Statut | Preuves Techniques Directes |
|---|---|---|---|
| **Préparation & Profilage du Dataset** | A | **DONE** | Scripts `01`, `02`, `03`, `04` dans `scripts/` et 5 rapports CSV détaillés dans `reports/`. |
| **Modélisation & DDL Relationnel** | A | **DONE** | Fichier `sql/05_create_schema.sql` (5 tables, clés primaires/étrangères, index B-tree). |
| **Requêtes d'Analyses Métier** | A | **DONE** | Fichier `sql/01_analyses_metier.sql` (6 requêtes SQL complètes et commentées). |
| **Infrastructure PostgreSQL + pgvector** | B / Partagé | **DONE** | `docker-compose.yml`, conteneur `datasense_db` actif sur port 5544, extension `vector` activée. |
| **Ingestion des Données en Base** | A | **PARTIAL** | Script `05_import_postgresql.py` complet avec batching, mais **base de données actuellement vide**. |
| **Traitement & Analyse des Avis Clients** | A | **DONE** | Rapports `03_repeated_reviews.csv` et `04_reviews_detail.csv`, résolution par clé composite. |
| **Sélection Modèle d'Embeddings** | A | **DONE** | Script `06_test_modele_multilingue.py` démontrant l'alignement FR-PT avec MiniLM-L12-v2. |
| **Stockage & Génération Vectorielle** | A | **PARTIAL** | Script `08_generate_embeddings.py` présent, mais table `reviews_semantic` absente (0 vecteur stocké). |
| **Architecture Backend Applicative** | B | **PARTIAL** | Fichier `src/db.py` opérationnel (connexion DB brute), mais aucune structure de services. |
| **Intégration LLM (API Gemini)** | B | **NOT STARTED** | Aucun fichier de configuration ni client API présent dans le dépôt. |
| **Schema Linking** | B | **NOT STARTED** | Aucune implémentation de détection de schéma ou d'injection de contexte. |
| **Moteur NL2SQL (Prompt, Gen, Exec)** | B | **NOT STARTED** | Aucune ligne de code relative à la traduction Langage Naturel -> SQL. |
| **Validation SQL (`sqlglot`)** | B | **NOT STARTED** | Dépendance présente dans `requirements.txt`, mais aucune utilisation dans le code. |
| **Interface Streamlit** | B / Partagé | **PARTIAL** | Fichier `app.py` actif pour aperçu de CSV, mais déconnecté d'Olist et des fonctionnalités IA. |
| **Dataset d'Évaluation (30 questions)** | Partagé | **NOT STARTED** | Aucun benchmark de référence trouvé dans le répertoire. |
| **Banc de Tests Automatisés** | Partagé | **NOT STARTED** | Répertoire `tests/` complètement vide. |

---

## 9. ÉVALUATION DE L'ÉTAT DE PRÉPARATION À L'INTÉGRATION (READINESS ASSESSMENT)

Avant de lancer le Sprint 3, sept questions d'intégration critiques doivent trouver une réponse formelle :

### 1. Le backend se connecte-t-il à la base de données existante ?
**OUI, techniquement.** Le connecteur `src/db.py` parvient à joindre l'instance PostgreSQL sur le port 5544 via SQLAlchemy et `psycopg2-binary`, et valide la présence de l'extension pgvector. Cependant, le backend se connecte à un schéma totalement vide de tables métier.

### 2. Le schéma de la base de données est-il accessible à la couche IA ?
**NON.** Actuellement, aucune couche IA n'existe pour introspecter la base. De plus, tant que le script DDL `sql/05_create_schema.sql` n'a pas été exécuté dans PostgreSQL, l'introspection par SQLAlchemy (`inspect(engine).get_table_names()`) retourne une liste vide `[]`.

### 3. Les structures de données existantes sont-elles compatibles avec les futurs services IA ?
**OUI, pour le volet relationnel.** La modélisation de `sql/05_create_schema.sql` est propre, respecte les formes normales et résout l'épineux problème des doublons d'avis grâce à la clé composite `(review_id, order_id)`. Elle est tout à fait adaptée à la génération de requêtes SQL (jointures standards, types monétaires `NUMERIC`, dates horodatées). En revanche, la structure de la table vectorielle `reviews_semantic` reste à définir formellement.

### 4. Les avis et l'infrastructure vectorielle sont-ils prêts pour la recherche sémantique future ?
**NON.** Bien que le modèle `paraphrase-multilingual-MiniLM-L12-v2` soit un choix judicieux, l'infrastructure n'est pas opérationnelle : la table `reviews_semantic` n'existe pas en DDL, la vue `reviews_semantic_source` est absente, aucun embedding n'est injecté en base, et `sentence-transformers` n'est pas installé dans le `.venv`.

### 5. L'application Streamlit existante est-elle prête à recevoir les réponses du backend ?
**NON.** `app.py` est actuellement un script autonome de 36 lignes dédié à l'inspection de CSV uploadés manuellement. Il ne dispose d'aucun composant de chat, d'aucune zone de texte pour poser des questions, d'aucun affichage de requête SQL générée, ni d'aucun tableau de résultats connecté à la base de données.

### 6. La gestion de la configuration et des dépendances est-elle cohérente ?
**PARTIELLEMENT.** La gestion des variables d'environnement (`.env` / `.env.example`) est saine et sécurisée. Néanmoins, il existe des divergences notables :
- Pilote `psycopg2` vs `psycopg` entre les différents scripts.
- Répertoire des données brutes : `data/raw/` dans le README vs `data/olist/` dans les scripts.
- Présence de paquets inutilisés (`sqlglot`) et absence de paquets critiques dans le `.venv` (`sentence-transformers`).

### 7. Existe-t-il des blocages techniques majeurs entre les modules des deux membres ?
**OUI, UN BLOCAGE SÉVÈRE DE DÉPENDANCE :**
- Le travail du Responsable B (NL2SQL) dépend directement de la présence des tables et données réelles Olist en base, or celles-ci n'ont pas encore été chargées par le pipeline du Responsable A.
- Inversement, le travail d'ingestion et de modélisation du Responsable A ne peut être exposé ni valorisé faute d'architecture backend et d'interface utilisateur développées par le Responsable B.
- **Chemin critique pour le Sprint 3 :**
  1. Installer les dépendances manquantes (`sentence-transformers`).
  2. Déposer les CSV Olist dans le dossier convenu.
  3. Exécuter le DDL relationnel et le DDL vectoriel (à créer).
  4. Lancer le script d'ingestion `05_import_postgresql.py`.
  5. Implémenter le socle IA du Responsable B (Client Gemini + Prompt + NL2SQL).

---

## 10. CONCLUSION ET MATURITÉ DU PROJET

### Évaluation Globale de Maturité
Le projet DataSense se situe actuellement à une **maturité de 25 %** par rapport à l'ensemble du périmètre attendu pour la fin de la Semaine 2 :
- **Axe Data Engineering (Responsable A) :** Avancement estimé à **70 %** (analyse solide, modélisation pertinente, pipeline d'importation codé, vectorisation prototypée, mais données non injectées en base et DDL vectoriel manquant).
- **Axe Backend & IA (Responsable B) :** Avancement estimé à **10 %** (infrastructure Docker et squelette de connexion opérationnels, mais **0 % sur le cœur de métier IA / NL2SQL**).

Ce diagnostic objectif établit la référence technique incontestable avant le lancement des travaux de la Semaine 3.
