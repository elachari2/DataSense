# Architecture Backend & IA

Ce document décrit le comportement implémenté dans le dépôt. Les valeurs d'environnement et les données locales ne sont pas incluses; `.env.example` est le modèle de configuration.

## Architecture d'exécution

DataSense est une application Streamlit qui appelle directement les services Python du Backend. Le dépôt ne fournit pas d'API HTTP séparée. PostgreSQL est utilisé pour les métadonnées et les résultats SQL; Gemini fournit la classification et la génération/synthèse du langage naturel.

```mermaid
flowchart LR
    U[Utilisateur] --> UI[Streamlit app.py]
    UI --> O[QuestionOrchestrator]
    C[Settings et DatasetContext] --> O
    O -->|Mode arXiv seulement| IC[Classification d'intention Gemini]
    O --> NL[NL2SQLService]
    NL --> SL[SchemaLinker]
    SL --> SI[SchemaInspector]
    SI --> DB[(PostgreSQL)]
    NL -->|Prompt avec question et schéma| G[GeminiLLMService]
    NL --> QE[QueryExecutor]
    QE --> V[SQLValidator / SQLGlot]
    V -->|requête autorisée| QE
    QE --> DB
    O -->|Mode arXiv seulement| SS[SemanticSearchService]
    SS --> DB
    O -->|Résultats SQL et/ou sémantiques| G
    G --> UI
```

Le QueryExecutor vérifie lui-même les requêtes avant l'exécution; le SQLValidator n'est donc pas seulement une étape de prompt ou de génération. Le contexte de dataset transmis par les services doit aussi correspondre aux paramètres du processus.

```mermaid
sequenceDiagram
    participant UI as Streamlit
    participant O as QuestionOrchestrator
    participant L as SchemaLinker
    participant N as NL2SQLService
    participant G as GeminiLLMService
    participant Q as QueryExecutor
    participant V as SQLValidator
    participant P as PostgreSQL
    UI->>O: question
    opt Mode arXiv
        O->>G: classifier l'intention (SQL, sémantique, mixte ou non supportée)
        G-->>O: intention structurée
    end
    O->>N: question et contexte du dataset
    N->>L: sélectionner tables, colonnes et relations
    L->>P: introspecter le schéma public
    P-->>L: métadonnées filtrées par allowlist
    L-->>N: schéma pertinent
    N->>G: générer une sortie structurée
    G-->>N: SQL et explication
    N->>Q: valider, puis exécuter si demandé
    Q->>V: analyser la requête PostgreSQL
    V-->>Q: validation et SQL normalisé, ou rejet
    Q->>P: exécuter dans une transaction read-only
    P-->>Q: résultats bornés
    Q-->>O: résultat SQL
    opt Synthèse activée et résultats disponibles
        O->>G: synthétiser les résultats
        G-->>O: réponse
    end
    O-->>UI: réponse, SQL, résultats ou erreur
```

## Configuration et contexte du dataset

La connexion et le dataset sont configurés au niveau du processus, principalement avec les variables `DB_*` et `DB_ALLOWED_QUERY_TABLES`. Il n'existe pas de sélection de dataset par utilisateur ou par requête; après une modification de configuration, redémarrer l'application.

`DatasetContext.from_settings()` détermine le mode dans cet ordre :

1. `olist` si le nom de base est `olist` ou commence par `olist_`.
2. `arxiv` si `arxiv_papers` figure dans les tables autorisées.
3. `user` dans les autres cas.

Les trois modes utilisent le même chemin SQL et le schéma PostgreSQL réellement introspecté. Le mode arXiv active en plus la classification d'intention et la recherche sémantique; les modes Olist et utilisateur sont dirigés directement vers NL2SQL. Un contexte incompatible avec les paramètres serveur est refusé. Cette classification ne crée pas de schéma Olist et ne charge pas de dataset : les tables, les relations, les droits et l'allowlist doivent déjà exister.

## Responsabilités des composants

- **`backend/config/settings.py`** centralise les paramètres PostgreSQL, Gemini, les timeouts et les limites.
- **`src/db.py`** fournit le moteur SQLAlchemy partagé.
- **`backend/services/dataset_context.py`** représente le dataset configuré et vérifie que le contexte utilisé par une requête correspond aux paramètres serveur.
- **`backend/services/schema_linking.py`** introspecte les tables publiques, colonnes, clés et relations; le SchemaLinker réduit le contexte à l'allowlist et aux éléments jugés pertinents. La sélection est principalement heuristique (noms, descriptions, types et chemins de clés étrangères), avec des correspondances dédiées à arXiv; ce n'est pas une recherche sémantique générale.
- **`backend/services/nl2sql_service.py`** prépare le contexte du schéma, demande à Gemini une sortie structurée, traite la réponse et transmet la requête au QueryExecutor. Il peut valider sans exécuter lorsque l'appelant le demande.
- **`backend/security/sql_validator.py`** analyse le dialecte PostgreSQL avec SQLGlot. Il n'autorise qu'une requête en lecture de type `SELECT`/`UNION` (CTE compris), vérifie les tables et schémas autorisés, les opérations et fonctions permises, les paramètres, et les limites de résultat.
- **`backend/database/query_executor.py`** partage le moteur SQLAlchemy, revalide avant l'exécution, ouvre une transaction PostgreSQL read-only, applique le `statement_timeout` local, limite les lignes récupérées, ferme le curseur et annule la transaction pour libérer les ressources. Les erreurs sont converties en résultats d'erreur avec un code; elles ne deviennent pas des données synthétiques.
- **`backend/services/question_orchestrator.py`** choisit le parcours selon le mode et l'intention, coordonne les résultats partiels et la synthèse, et transforme les erreurs en réponses adaptées à l'interface.
- **`backend/services/llm_service.py`** centralise les appels Gemini. Les tentatives et modèles de repli sont bornés et configurables; les délais d'attente et erreurs reconnus sont traités selon les règles de fallback existantes.
- **`backend/services/semantic_search_service.py`** est réservé au mode arXiv. Il utilise un modèle Sentence Transformers multilingue de 384 dimensions et la similarité cosinus pgvector sur `public.papers_semantic`. L'orchestrateur transmet au plus cinq publications et tronque les résumés à 2 000 caractères pour la synthèse.

### Protections et limites

- La validation AST et l'allowlist limitent les tables, schémas et opérations accessibles; les transactions read-only et le timeout PostgreSQL constituent des protections supplémentaires. Il faut également employer un rôle PostgreSQL aux privilèges minimaux : le compte applicatif et les règles réseau restent des responsabilités de déploiement.
- Les limites SQL et le maximum de lignes proviennent de la configuration. Les résultats sont matérialisés dans un DataFrame pandas; ce plafonnement n'est pas une limite sur le volume total que le moteur PostgreSQL peut devoir analyser.
- Le classifieur Gemini des demandes hors périmètre est utilisé uniquement en mode arXiv et ne constitue pas un filtre déterministe complet. Les modes SQL utilisateur s'appuient surtout sur le schéma et la validation.
- Le fallback Gemini ne reconnaît que les catégories d'erreurs transitoires implémentées. Une erreur réseau inconnue n'est pas nécessairement récupérable et les tests simulés ne prouvent ni la disponibilité des modèles ni les quotas réels.
- La recherche sémantique nécessite l'extension pgvector, la table `papers_semantic` peuplée, et le modèle d'embeddings disponible. L'import des métadonnées et la génération d'embeddings sont des étapes explicites.
- Le téléversement CSV de l'interface sert au profilage local; il ne charge pas les données dans PostgreSQL et ne change pas le dataset actif. L'application n'ajoute pas elle-même une authentification.

## Installation locale et démarrage

Depuis la racine du dépôt, dans PowerShell :

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Renseigner les paramètres PostgreSQL et la clé Gemini dans `.env` sans les committer. Pour le PostgreSQL local fourni :

```powershell
docker compose up -d
docker exec -it datasense_db psql -U postgres -d datasense -c "CREATE EXTENSION IF NOT EXISTS vector;"
```

Créer ou importer les tables voulues et configurer `DB_ALLOWED_QUERY_TABLES` pour le dataset actif. Pour le dataset arXiv, le schéma est dans `sql/05_create_schema.sql`, le chargeur dans `scripts/05_import_arxiv_postgresql.py`, et le schéma pgvector facultatif dans `sql/06_create_papers_semantic.sql`. Olist et les datasets utilisateurs doivent être préparés séparément; le code ne les importe pas.

```powershell
python -m streamlit run app.py
```

Voir le [README](../README.md) pour les commandes complètes d'installation, d'import et d'évaluation. Les détails spécialisés sont maintenus dans [Sécurité SQL](SQL_SECURITY.md), [Pipeline et erreurs](PIPELINE_ERRORS.md), [Fallback Gemini](GEMINI_MODEL_FALLBACK.md) et [Recherche sémantique](RECHERCHE_SEMANTIQUE.md).

## Tests et éléments de preuve

Commande exécutée pour cette documentation :

```powershell
.\.venv\Scripts\python.exe -m pytest -q -rs
```

**Résultat observé : 310 passed, 10 skipped en 12,15 s.** Les neuf tests du pipeline PostgreSQL DS-507 et le test PostgreSQL du QueryExecutor ont été ignorés, car `DATASENSE_TEST_DATABASE_URL` n'était pas défini. Aucune base PostgreSQL réelle ni aucun appel Gemini réel n'ont été utilisés dans cette exécution; les appels LLM des tests sont simulés.

Pour les tests d'intégration PostgreSQL, définir `DATASENSE_TEST_DATABASE_URL` vers une base dédiée dont le nom finit par `_test` ou `_tests`, puis lancer :

```powershell
$env:DATASENSE_TEST_DATABASE_URL = "postgresql+psycopg2://<user>:<password>@localhost:5544/datasense_test"
python -m pytest -q -rs tests/test_nl2sql_pipeline_integration.py tests/test_query_executor.py
```

Les tests DS-507 utilisent un LLM simulé et créent/suppriment leurs tables `ds507_*` dans la base dédiée. Ne jamais diriger cette variable vers une base de démonstration ou de production. Les tests unitaires valident les composants avec des mocks; ils ne remplacent ni les tests PostgreSQL ni une évaluation Gemini live.

Les fichiers `reports/baseline_a_results.json` et `reports/baseline_a_v2_results.json` sont des rapports historiques sur la banque Olist, pas des résultats de la suite actuelle ni de la banque arXiv active. Le premier rapporte 28 résultats équivalents sur 30 questions; le second rapporte 27/30, mais ses anciens compteurs d'exécution ne doivent pas être lus comme une mesure fiable. Aucune évaluation live DS-508/Gemini n'est documentée comme exécutée. Le protocole est dans [Évaluation DS-508](EVALUATION_DS508.md).

## Références de code

- Routage et synthèse : [QuestionOrchestrator](../backend/services/question_orchestrator.py)
- Génération et Schema Linking : [NL2SQLService](../backend/services/nl2sql_service.py), [SchemaLinker](../backend/services/schema_linking.py)
- Validation et exécution : [SQLValidator](../backend/security/sql_validator.py), [QueryExecutor](../backend/database/query_executor.py)
- Classification des modes : [DatasetContext](../backend/services/dataset_context.py)
- Appels Gemini : [GeminiLLMService](../backend/services/llm_service.py)
- Recherche arXiv : [SemanticSearchService](../backend/services/semantic_search_service.py)
