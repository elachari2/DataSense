# Audit global DataSense — DS-501 à DS-510

**Date :** 2 décembre 2026
**Périmètre :** code du dépôt, tests, configuration, SQL, documentation, état Git et vérifications sûres de l'environnement local.
**Règle appliquée :** aucun correctif, aucune migration, aucun import et aucun appel Gemini réel n'ont été effectués pendant cet audit. Seul ce rapport est créé.

## 1. Résumé exécutif

### Verdict

DataSense possède un pipeline logiciel cohérent pour un prototype : introspection dynamique, sélection de schéma, génération NL2SQL par Gemini, validation SQL AST, exécution bornée en lecture seule, synthèse et interface Streamlit. Les tests unitaires couvrent largement ces responsabilités.

**Le projet n'est pas prêt pour une démonstration fonctionnelle dans l'environnement observé, ni pour une livraison exposée au réseau.** La page Streamlit n'est pas joignable, le PostgreSQL local n'a pas les tables du dataset arXiv configuré et les tests PostgreSQL réels sont ignorés. De plus, le conteneur PostgreSQL actif publie son port sur toutes les interfaces avec les identifiants de démonstration, alors que le Compose du dépôt demande une écoute locale seulement. Un rapport antérieur signale également une clé Gemini exposée et un `.env` mal formé; leur résolution n'est pas établie.

### Maturité et points forts

- **Maturité :** prototype avancé, testé au niveau unitaire, mais intégration live et sécurité opérationnelle non certifiées.
- **Points forts :** séparation des services, dataset contextuel process-wide, linker fondé sur les métadonnées et les clés étrangères, SQLGlot et allowlist, transaction read-only, `statement_timeout`, fallback Gemini borné, bonnes réponses d'erreur, jeu de tests conséquent.
- **Principaux risques :** port PostgreSQL réellement exposé sur toutes les interfaces; historique d'exposition de clé non clos; base sans schéma métier actif; absence de preuve PostgreSQL/Gemini en direct; garde-fou de test destructif fondé principalement sur le suffixe du nom de base.

### Périmètre des sources

Le dépôt ne contient pas dix fichiers de spécifications DS-501…DS-510 autonomes. Les objectifs de la matrice ci-dessous sont reconstruits à partir des tickets fournis, des documents actuels, des rapports historiques et des changements observés. Les rapports de sprint sont des instantanés historiques et ne remplacent pas une preuve d'exécution actuelle.

## 2. Tableau de vérification des tickets

| Ticket | Objectif examiné | État constaté et preuves | Verdict |
|---|---|---|---|
| **DS-501** | Rendre le pipeline NL2SQL compatible avec le schéma configuré, sans dépendance exclusive à Olist. | Le prompt reçoit le schéma introspecté, le contexte et les tables autorisées; les tests couvrent des schémas simulés arXiv, Olist et e-commerce. Il n'existe cependant pas de chargeur générique de dataset relationnel et aucun schéma utilisateur n'est présent dans la base locale. | **PARTIELLEMENT TERMINÉ** |
| **DS-502** | Généraliser le SchemaLinker, choisir tables/colonnes, préserver les relations et traiter les ambiguïtés. | Le linker utilise noms, descriptions, types, clés, chemins FK et ambiguïtés; il refuse le repli arbitraire sur toutes les tables et borne le contexte. Les tests sont majoritairement basés sur des schémas simulés; l'introspection PostgreSQL métier n'est pas validée actuellement. | **IMPLÉMENTÉ MAIS NON VÉRIFIÉ** |
| **DS-503** | Propager le dataset actif dans l'orchestrateur sans changement arbitraire par requête. | `DatasetContext` est construit depuis les réglages serveur, propagé au NL2SQL et à l'exécution; des tests vérifient les modes et l'absence de fuite arXiv vers les datasets structurés. La configuration process-wide, sans authentification ni isolation utilisateur, est une limite explicite du choix architectural. | **TERMINÉ ET VÉRIFIÉ** au niveau unitaire |
| **DS-504** | Valider le SQL selon les tables/schémas autorisés et bloquer les opérations non sûres avant exécution. | SQLGlot/PostgreSQL contrôle l'AST, les portées imbriquées, tables, schémas, fonctions, statements multiples et limites. Les tests vérifient le refus et la non-exécution; l'intégration sur PostgreSQL réel n'a pas été exécutée dans cette campagne. | **TERMINÉ ET VÉRIFIÉ** au niveau du validateur |
| **DS-505** | Exécuter uniquement du SQL validé, read-only, avec timeout, plafonds et nettoyage. | Le QueryExecutor revalide, ouvre une transaction read-only, fixe `statement_timeout`, récupère un nombre borné de lignes, ferme le résultat et rollback. Les tests réels de transaction read-only et timeout sont opt-in et ont été ignorés faute d'URL dédiée. | **IMPLÉMENTÉ MAIS NON VÉRIFIÉ** en PostgreSQL réel |
| **DS-506** | Structurer les erreurs, renforcer le fallback réseau borné et traiter les questions non supportées. | La classification d'intention arXiv et les statuts sont validés; les erreurs `httpx2`/`urllib3` reconnues sont couvertes par des mocks et les retries par modèle sont bornés. Aucun appel Gemini réel n'a été exécuté; le refus hors périmètre arXiv dépend encore du classifieur Gemini. | **IMPLÉMENTÉ MAIS NON VÉRIFIÉ** en live |
| **DS-507** | Vérifier le pipeline complet sur PostgreSQL avec un dataset relationnel différent d'Olist. | Le fixture et le harnais existent : filtres, agrégats, jointures, sous-requête, refus SQL, erreurs et ambiguïtés; le modèle LLM est simulé. Les neuf tests d'intégration PostgreSQL ont été ignorés, car `DATASENSE_TEST_DATABASE_URL` est absent. | **BLOQUÉ PAR UNE DÉPENDANCE** |
| **DS-508** | Évaluer NL2SQL sur une banque relationnelle, avec mesures reproductibles et résultats vérifiables. | La banque DS-507 de 15 questions, les SQL de référence, l'évaluateur et le protocole sont présents. Le rapport live `reports/ds507_ecommerce_evaluation.json` n'existe pas; la campagne PostgreSQL + Gemini réel n'a pas été exécutée. Les rapports Olist conservés sont historiques et ne mesurent pas cette banque. | **PARTIELLEMENT TERMINÉ** |
| **DS-509** | Améliorer l'interface Streamlit, présenter le dataset actif et clarifier les vues et résultats. | L'app contient Vue d'ensemble, Assistant, Données et profilage CSV local; `AppTest` couvre ces parcours avec des mocks. La page `127.0.0.1:8501` était injoignable durant l'audit; la base de l'environnement ne contient pas les tables actives. Le CSV reste un profilage local, pas une importation de dataset. | **IMPLÉMENTÉ MAIS NON VÉRIFIÉ** en navigateur/live |
| **DS-510** | Documenter le Backend & IA à partir du code, avec architecture, procédures, preuves et limites. | README, guides spécialisés et guide Backend & IA décrivent le code; le présent audit ajoute la matrice globale et les constats opérationnels. Les chemins Markdown ont été audités et la suite courante est documentée avec ses skips. | **TERMINÉ ET VÉRIFIÉ** |

## 3. Analyse technique transversale

### A. Importation et gestion des datasets

- Le dataset brut actuellement intégré est le snapshot arXiv JSONL; le chemin attendu est `data/raw/arxiv-metadata-oai-snapshot.json`, ignoré par Git. Le lecteur valide les enregistrements un par un et normalise les dates et champs JSON.
- `scripts/05_import_arxiv_postgresql.py` insère par lots transactionnels et utilise `ON CONFLICT DO NOTHING`, ce qui permet de reprendre un import interrompu sans supprimer les enregistrements existants.
- Le seul import de données implémenté dans l'interface est `pd.read_csv` pour le profilage local. Aucun import générique CSV/JSON/XLSX vers PostgreSQL, aucune détection de relations et aucune isolation par utilisateur ne sont présents.
- Le contexte du dataset est process-wide (`DB_NAME`, `DB_ALLOWED_QUERY_TABLES`). Le changement de dataset par utilisateur ou par requête n'est pas pris en charge.
- L'Olist n'est plus le schéma actif fourni par le dépôt. Le mode Olist est reconnu par le nom de base et des tests unitaires utilisent des schémas simulés, mais aucune base ou donnée Olist n'a été intégrée lors de cet audit.

### B. SchemaLinker

`SchemaInspector` introspecte le schéma public; `SchemaLinker` filtre sur l'allowlist, rapproche lexicalement la question des noms et descriptions, tient compte des types/clefs et préserve des chemins FK connus. Les ambiguïtés et les schémas trop grands sont traités explicitement. Les correspondances arXiv dédiées ne sont pas un système sémantique générique; les synonymes métier des datasets utilisateurs peuvent ne pas être reliés.

### C. NL2SQL, orchestration et Gemini

Le flux d'exécution est : `QuestionOrchestrator` → `DatasetContext` → `SchemaLinker` → prompt NL2SQL → Gemini → SQLValidator → QueryExecutor → PostgreSQL → synthèse Gemini. En mode arXiv, Gemini classe en plus l'intention SQL/sémantique/mixte/non supportée. Olist et les autres datasets suivent le SQL puis la synthèse, sans recherche de publications.

Le fallback est centralisé dans `GeminiLLMService`, utilise des modèles Gemini configurés et des retries par modèle bornés, et désactive les retries internes du SDK. Il n'existe pas de fallback vers un autre fournisseur : `LLM_PROVIDER` est lu dans les réglages, mais le service d'exécution reste Gemini. Les réponses et erreurs sont vérifiées et ne doivent pas fournir de résultats inventés. Certaines exceptions inattendues sont rendues sous un code générique et leurs logs ne conservent que la catégorie/type, ce qui réduit les détails disponibles pour le diagnostic.

### D. Sécurité SQL et exécution

- SQLGlot n'accepte qu'un statement de lecture racine `SELECT`/`UNION` (CTE et sous-requêtes incluses). Les opérations DML/DDL, commandes, schémas non autorisés, fonctions hors allowlist et multi-statements sont refusés.
- Les tables sont qualifiées explicitement en `public`; l'allowlist et l'introspection limitent les objets consultables. Le QueryExecutor revalide juste avant l'exécution.
- Le code demande à PostgreSQL une transaction read-only, fixe un `statement_timeout` local et récupère au plus `DB_MAX_RESULT_ROWS`. Les limites par défaut sont 100 pour le `LIMIT`, 500 lignes récupérées, et 10 000 ms de timeout; les valeurs sont configurables.
- Les tests unitaires mockent connexion, rollback et erreurs. Le test réel qui vérifie `transaction_read_only` et l'expiration de `statement_timeout` n'a pas été exécuté.
- Aucun contournement du validateur ou chemin d'exécution non validé n'a été démontré lors de la lecture des chemins appelés. Cela ne remplace pas un test PostgreSQL réel ni les privilèges minimaux du rôle de base.

### E. Recherche sémantique

La recherche concerne les résumés arXiv, et non les avis Olist. Elle utilise `paraphrase-multilingual-MiniLM-L12-v2`, des vecteurs de 384 dimensions, `pgvector`/cosine, et une table `papers_semantic` reliée à `arxiv_papers`. L'orchestrateur limite la synthèse à cinq publications et 2 000 caractères par résumé.

Dans la base locale, l'extension pgvector est présente, mais `arxiv_papers`, `papers_semantic` et les embeddings sont absents. Les tests du service sémantique utilisent des mocks; aucune recherche réelle n'a été exécutée.

### F. Frontend et UX

L'interface est Streamlit, sans API REST intermédiaire. Les pages affichent des métadonnées venant de PostgreSQL, un assistant et des aperçus bornés via QueryExecutor; le fichier CSV est uniquement lu pour le profilage. Il n'y a pas d'authentification applicative. Le serveur Streamlit est configuré pour l'écoute locale, mais le serveur n'était pas joignable pendant l'audit.

Le profilage CSV charge le DataFrame complet avec `pd.read_csv`; le code ne définit pas de plafond métier de taille ou de mémoire. Le plafond générique de téléversement dépend donc de la configuration Streamlit/déploiement.

## 4. Anomalies et risques classés

### A-01 — ÉLEVÉE — Port PostgreSQL effectivement publié sur toutes les interfaces

- **Composants :** sécurité de déploiement, DB.
- **Preuve :** le Compose du dépôt spécifie `127.0.0.1:5544:5432` dans [docker-compose.yml](../docker-compose.yml#L9). Pourtant, `docker inspect`/`docker port` sur le conteneur actif `datasense_db` a retourné `HostIp` vide et `0.0.0.0:5544` ainsi que `[::]:5544`. Les valeurs par défaut de développement sont `postgres/postgres` dans [settings.py](../backend/config/settings.py#L37) et [docker-compose.yml](../docker-compose.yml#L6).
- **Cause établie :** le conteneur en cours ne reflète pas le binding localhost demandé par le fichier Compose actuel, ou a été créé avec une configuration différente.
- **Impact :** PostgreSQL peut être joignable depuis d'autres interfaces réseau, selon les règles de pare-feu, avec des identifiants connus de démonstration.
- **Action recommandée :** avant toute livraison, limiter effectivement le binding au loopback, remplacer le mot de passe de démonstration, vérifier les règles réseau et confirmer le résultat avec `docker inspect`/`docker port`. Préserver le volume et les données; aucune recréation n'a été effectuée pendant cet audit.
- **Validation :** le binding effectif doit être exclusivement loopback pour IPv4 et IPv6; tester ensuite l'accès depuis une interface non locale sans exposer de secrets.

### A-02 — ÉLEVÉE — Historique de clé Gemini exposée et configuration `.env` mal formée

- **Composants :** gestion des secrets, configuration.
- **Preuve :** [WEEK4_SUMMARY.md](../reports/WEEK4_SUMMARY.md#L77) consigne qu'une clé Gemini avait été exposée et demande sa révocation/remplacement; le même rapport signale une première ligne mal formée dans `.env` ([ligne 79](../reports/WEEK4_SUMMARY.md#L79)). La sonde de configuration de cet audit a également émis `python-dotenv could not parse statement starting at line 1`.
- **État :** résolution de la clé non vérifiée. Le fichier `.env` existe, est ignoré par Git et n'a pas été ouvert. Le scan de fichiers sources suivis n'a trouvé aucun motif de clé Google; cela ne prouve ni la révocation de la clé historique ni l'absence d'exposition hors du dépôt.
- **Impact :** une clé encore active peut être utilisée par un tiers; une configuration mal formée peut entraîner l'utilisation silencieuse de valeurs par défaut ou l'absence de clés nécessaires.
- **Action recommandée :** révoquer/remplacer la clé historique si cela n'a pas déjà été fait; corriger `.env` localement sans afficher ni partager sa valeur et confirmer les variables par des booléens/états non sensibles.
- **Validation :** clé remplacée côté Google, ancien secret rejeté, aucune clé dans Git/historique publié ou logs, et `python-dotenv` ne produit plus d'avertissement.

### A-03 — MOYENNE — Dataset actif non provisionné; démonstration actuelle impossible

- **Composants :** data engineering, PostgreSQL, UI.
- **Preuve :** la sonde en lecture seule a établi que PostgreSQL répond et que pgvector est présent, mais qu'aucune table configurée `arxiv_papers` n'existe; la table `papers_semantic` et ses embeddings sont absents. Le snapshot JSONL local existe, mais il n'est pas importé. La page `http://127.0.0.1:8501/` a répondu `ERR_CONNECTION_REFUSED`.
- **Impact :** l'assistant ne peut pas exécuter les questions SQL arXiv et la recherche sémantique n'est pas prête. Le mode Olist/user dépend d'une base préchargée, non fournie par l'application.
- **Action recommandée :** après fermeture des risques A-01/A-02, choisir le dataset de démonstration, préparer une base dédiée non-production, importer le schéma/dataset correspondant, puis lancer l'application et vérifier les états UI.
- **Validation :** les tables configurées sont visibles dans `public`, l'état sémantique indique la dimension attendue si cette fonction est démontrée, et une question complète retourne des résultats réels.

### A-04 — MOYENNE — Garde-fou de base de test seulement fondé sur son nom

- **Composants :** tests PostgreSQL DS-507 et seed d'évaluation DS-508.
- **Preuve :** [test_nl2sql_pipeline_integration.py](../tests/test_nl2sql_pipeline_integration.py#L47) et [evaluate_baseline_a.py](../scripts/evaluate_baseline_a.py#L375) exigent que le nom de base finisse par `_test`/`_tests`. Le fixture commence par `DROP TABLE IF EXISTS public.ds507_*` ([fixture SQL](../tests/fixtures/ds507_ecommerce.sql#L1)); les tests créent et détruisent ces tables.
- **Cause :** le suffixe est un garde-fou utile, mais ne prouve pas que le serveur ou la base est dédiée; une base contenant des données avec ce suffixe reste admissible.
- **Impact :** une variable d'environnement mal configurée peut supprimer/remplacer des tables `ds507_*` sur un serveur non dédié.
- **Action recommandée :** renforcer le précontrôle avec une confirmation explicite, un hôte/role exclusivement test et/ou un schéma temporaire dédié; garder le seed opt-in pour l'évaluation.
- **Validation :** tests de refus pour URL de production ou rôle incorrect et test positif sur une base jetable réellement dédiée.

### A-05 — MOYENNE — Campagne d'intégration réelle incomplète

- **Composants :** DS-505 à DS-508.
- **Preuve :** `DATASENSE_TEST_DATABASE_URL` n'est pas configuré; les neuf tests DS-507 et un test PostgreSQL du QueryExecutor sont ignorés. Le rapport live DS-508 n'existe pas. Aucun appel Gemini réel n'a été fait.
- **Impact :** comportement effectif de transaction read-only, timeout, résultats PostgreSQL, disponibilité Gemini et précision réelle du pipeline non certifiés.
- **Action recommandée :** exécuter d'abord le harnais contre une base jetable dédiée avec LLM simulé; après rotation/validation des secrets, décider explicitement d'une évaluation Gemini live tenant compte des quotas/coûts.
- **Validation :** rapport conservant commandes, versions, numérateurs/dénominateurs et statuts par question; aucune donnée de production.

### A-06 — MOYENNE — Pas d'onboarding/import générique ni d'isolation par utilisateur

- **Composants :** Data Engineering, app, configuration dataset.
- **Preuve :** [app.py](../app.py#L702) n'accepte qu'un CSV destiné à `pd.read_csv`; le dataset actif provient de `DatasetContext`/réglages serveur. Aucun import XLSX/JSON relationnel, génération de clés ou sélection de dataset par utilisateur n'est implémenté.
- **Impact :** un utilisateur doit préparer le schéma et les tables PostgreSQL en dehors de l'app. Le système ne doit pas être présenté comme une plateforme multi-tenant isolée.
- **Nature :** limite fonctionnelle/architecturale connue, pas un défaut d'import silencieux : le CSV est explicitement présenté comme profilage local.
- **Action recommandée :** documenter le prérequis de provisioning; développer un import seulement si demandé, avec contrats de schéma, contrôles d'accès, limites et tests séparés.

### A-07 — FAIBLE — Configuration fournisseur et dépendances peu reproductibles

- **Composants :** configuration et build.
- **Preuve :** `LLM_PROVIDER` est défini dans [settings.py](../backend/config/settings.py#L62), mais les appels sont ceux de `GeminiLLMService`; le fallback est entre modèles Gemini, pas entre fournisseurs. [requirements.txt](../requirements.txt) ne fixe pas de versions et déclare à la fois `psycopg2-binary` et `psycopg[binary]`, alors que `src/db.py` construit le moteur avec `postgresql+psycopg2`.
- **Impact :** le nom `LLM_PROVIDER` peut laisser croire qu'un autre fournisseur est sélectionnable; des installations futures peuvent résoudre des versions différentes et embarquer un pilote inutilisé.
- **Action recommandée :** documenter explicitement Gemini comme seul fournisseur supporté; confirmer l'usage de chaque pilote et adopter un lockfile/versions contrôlées si des builds reproductibles sont exigés.

### A-08 — FAIBLE — Observabilité limitée et profilage CSV non borné par l'application

- **Composants :** gestion d'erreurs, interface.
- **Preuve :** plusieurs frontières orchestrateur/UI interceptent `Exception` et enregistrent surtout le type, puis rendent un code/message générique. Le CSV entier est chargé en mémoire dans [app.py](../app.py#L712), sans limite de taille applicative explicite dans la configuration inspectée.
- **Impact :** certaines erreurs inattendues sont plus difficiles à diagnostiquer; un fichier lourd peut consommer beaucoup de mémoire.
- **Action recommandée :** conserver les messages sûrs côté utilisateur, ajouter une corrélation et une trace interne contrôlée pour les erreurs inattendues, puis fixer/afficher une limite de taille cohérente avec l'usage local.

### Autres risques non démontrés

- L'absence d'authentification est acceptable uniquement pour l'usage local configuré; tout accès réseau nécessite une authentification/autorisation et des rôles DB minimaux.
- Le SchemaLinker reste heuristique pour des vocabulaires génériques; aucune mesure live ne permet d'établir la précision sur des schémas utilisateurs inconnus.
- Aucun contournement SQL en lecture n'a été reproduit. Les protections AST et transactionnelles sont bien présentes, mais la transaction PostgreSQL réelle n'a pas été testée dans l'exécution courante.

## 5. Résultats des vérifications exécutées

| Vérification | Commande/méthode | Résultat observé | Portée et limites |
|---|---|---|---|
| Tests complets | `.\.venv\Scripts\python.exe -m pytest -q -rs -p no:cacheprovider` | **310 réussis, 10 ignorés, 0 échec, 12,05 s** | 9 tests d'intégration DS-507 et 1 test PostgreSQL du QueryExecutor ignorés faute de `DATASENSE_TEST_DATABASE_URL`. |
| Syntaxe Python | `ast.parse` sur `app.py`, `backend/`, `scripts/`, `src/`, `tests/` | **43 fichiers analysés, aucune erreur** | Analyse syntaxique, pas une preuve d'exécution de chaque script. |
| Dépendances installées | `python -m pip check` | **Aucune dépendance cassée** | Ne garantit pas la reproductibilité, les versions ne sont pas verrouillées. |
| Imports Pylance | Analyse des imports workspace | **Aucun module tiers non résolu** | Dépend de l'environnement `.venv` actuellement sélectionné. |
| Diagnostics Pylance | `workspace/diagnostic` | **0 erreur; 22 avertissements** | Avertissements de paramètres/variables non utilisés, surtout dans les tests/mocks. |
| Base PostgreSQL locale | `test_connection()` et `SchemaInspector.introspect()` en lecture seule | Connexion OK; pgvector présent; mode `arxiv`; table autorisée `arxiv_papers` absente; `papers_semantic` absent | Sonde de connectivité et de métadonnées, pas exécution du pipeline ni test sur une base dédiée. |
| Recherche sémantique réelle | État de readiness lu en base | Table et embeddings absents; dimension inconnue | Aucun calcul d'embeddings ou requête de similarité exécuté. |
| Interface live | Ouverture de `http://127.0.0.1:8501/` | `ERR_CONNECTION_REFUSED` | Pas de serveur Streamlit disponible pendant l'audit; tests AppTest uniquement. |
| Gemini live | Non exécuté | **Aucun appel réel** | Le rapport historique signale une clé exposée et l'environnement produit un avertissement dotenv; aucun secret n'a été lu ou utilisé. |
| Secrets suivis Git | Scan de motifs de clés Google dans les fichiers suivis, valeurs jamais affichées | Aucun motif trouvé; `.env` est ignoré/non suivi | Ne vérifie ni le contenu local de `.env` ni l'historique Git complet; l'incident historique reste à clore. |
| Exposition Docker | `docker inspect` et `docker port datasense_db` | Port effectif `0.0.0.0:5544` et `[::]:5544` | Observation de l'environnement local; le Compose versionné spécifie `127.0.0.1`. |

### Cas antérieur non résolu

Une exécution DS-507 précédemment rapportée par l'utilisateur affichait **1 échec, 298 réussis et 7 erreurs** et le conteneur `datasense-ds507-test` n'existait pas. Les traces détaillées n'étant pas disponibles et les tests PostgreSQL étant aujourd'hui ignorés, cet incident ne peut pas être expliqué ni considéré comme résolu sur la seule base du résultat courant.

### Nature des tests

- **Unitaires/mockés :** NL2SQL, SchemaLinker, SQLValidator, orchestration, réponses Gemini, recherche sémantique et AppTest. Ils sont inclus dans les 310 tests réussis.
- **PostgreSQL réel :** tests opt-in DS-507 et test read-only/timeout; non exécutés cette fois.
- **Gemini simulé :** les tests de fallback, génération, classification et synthèse ne consomment pas l'API.
- **Gemini réel :** aucun test.
- **Frontend live :** aucun navigateur Streamlit actif; seule la suite AppTest a été exécutée.
- **Données Olist réelles :** aucune base/dataset Olist interrogée; les cas Olist sont des tests simulés et les rapports Olist sont historiques.

## 6. Analyse de l'intégration globale

### Ce qui est intégré au niveau du code

Le contexte serveur est propagé par l'orchestrateur vers NL2SQL, SchemaLinker, validation et exécution. La recherche arXiv n'est pas appelée pour Olist/user. Les requêtes passent par SQLGlot avant l'accès PostgreSQL, puis le QueryExecutor impose ses contrôles d'exécution. La synthèse reçoit des résultats structurés et distingue échec, résultat vide et sources partielles. Les tests unitaires couvrent ces transitions et les réponses frontend.

### Ce qui reste à prouver en environnement réel

1. Le schéma arXiv et les embeddings ne sont pas présents dans la base locale; l'application n'a donc pas de jeu de données actif exploitable.
2. Les tests d'intégration du pipeline ne sont pas exécutés et l'échec DS-507 antérieurement signalé reste inexpliqué.
3. La chaîne Gemini réelle, ses modèles disponibles, quotas et latence ne sont pas confirmés.
4. Le navigateur ne peut pas joindre Streamlit actuellement.
5. Le mode Olist est structurellement reconnu, mais les tables et résultats Olist ne sont pas installés ni validés.
6. La sécurité opérationnelle du conteneur DB n'est pas cohérente avec le fichier Compose versionné.

## 7. Améliorations recommandées

### À traiter avant toute démonstration partagée

1. Résoudre A-01 : corriger l'exposition effective de PostgreSQL et abandonner les identifiants de démonstration.
2. Résoudre A-02 : révoquer/remplacer la clé potentiellement exposée et corriger `.env` localement; ne pas copier la clé dans un terminal partagé, un rapport ou Git.
3. Choisir le scénario de démonstration. Pour arXiv, initialiser `arxiv_papers` et, si la recherche sémantique est montrée, créer/remplir `papers_semantic`. Pour Olist, préparer séparément le schéma et les données; le dépôt ne les charge plus.
4. Démarrer Streamlit après ces étapes et valider le parcours dans un navigateur avec des données réellement chargées.

### À traiter avant livraison technique

1. Créer une base PostgreSQL jetable et dédiée, puis exécuter les tests DS-507 et QueryExecutor; conserver les sorties complètes du test.
2. Renforcer le garde-fou du seed/test pour qu'un suffixe `_test` seul ne soit pas la seule preuve d'isolation.
3. Après rotation/autorisation de la clé, réaliser si nécessaire un petit smoke test Gemini; produire une campagne DS-508 seulement si les coûts/quota sont acceptés.
4. Clarifier dans la configuration que Gemini est le seul fournisseur disponible; verrouiller les dépendances pour des installations reproductibles si la livraison en dépend.
5. Marquer explicitement les rapports Week 3/Week 4 et l'audit pré-Sprint 3 comme historiques; ne pas présenter leurs anciennes statistiques comme état courant.

### Fonctionnalités facultatives

- Import contrôlé de CSV/JSON/XLSX dans un schéma dédié, avec validation, rollback, protection contre les noms SQL non sûrs et isolation/authentification.
- Limitation mémoire et taille pour le profilage CSV.
- Grille qualitative humaine DS-508 remplie après une vraie campagne.
- Authentification et autorisation avant d'exposer Streamlit ou PostgreSQL hors de la machine.

## 8. Plan d'action priorisé et critères de validation

| Priorité | Tickets/domaines | Action | Critère de validation |
|---|---|---|---|
| **P0** | Infrastructure/sécurité | Restreindre le binding PostgreSQL réel à localhost et remplacer les identifiants par défaut. | `docker inspect` et `docker port` ne montrent que loopback; accès distant refusé; aucune donnée/volume perdu. |
| **P0** | Secrets/configuration | Révoquer/remplacer la clé Gemini historique si encore valide; corriger `.env` sans exposer sa valeur. | Ancienne clé révoquée; nouvelle configuration chargée sans avertissement dotenv; aucune valeur secrète dans Git/logs. |
| **P1** | DS-501/503/509 | Provisionner un dataset de démonstration explicitement choisi et démarrer l'app. | Métadonnées visibles, pages navigables et question de démonstration retourne un résultat issu de PostgreSQL réel. |
| **P1** | DS-505/507 | Créer une base de test réellement dédiée et lancer les intégrations PostgreSQL. | Read-only observé à `on`, timeout PostgreSQL observé, neuf tests DS-507 passent, tables de fixture nettoyées seulement dans cette base. |
| **P1** | DS-508 | Lancer l'évaluation DS-508 avec PostgreSQL dédié et Gemini autorisé, puis examiner les réponses. | Rapport produit avec métriques cohérentes, aucune donnée inventée, résultats de référence concordants et scores qualitatifs identifiés comme humains. |
| **P2** | DS-507/508 | Durcir l'isolation du seed et de l'évaluation. | Un serveur/base non autorisé est refusé même si son nom finit par `_test`; test de garde positif/négatif. |
| **P2** | Maintenabilité | Aligner fournisseur déclaré, pilotes DB et versions de dépendances; corriger les logs internes sans exposer de secrets. | Installation propre reproductible; configuration rejetée explicitement si fournisseur non supporté; erreurs corrélables avec logs sûrs. |
| **P3** | DS-509 / import | Développer un vrai onboarding dataset seulement si requis. | Tests d'upload, validation de schéma, rollback, isolation, tailles limites et droits avant activation par l'utilisateur. |

## 9. Conclusion

L'implémentation est nettement plus complète que les audits pré-Sprint historiques : les composants centraux existent et la suite hors intégration est verte. Les protections SQL et la séparation des modes sont cohérentes dans le code examiné.

Le verdict opérationnel reste toutefois **non prêt pour une démonstration ou livraison dans l'environnement actuel** : serveur web indisponible, base active sans tables du dataset configuré, tests PostgreSQL réels non exécutés, Gemini réel non vérifié et configuration réseau DB plus ouverte que le Compose annoncé. La priorité est de fermer les deux risques de sécurité (port et clé), puis de provisionner un environnement de démonstration et un environnement de test séparé. Aucun correctif n'a été appliqué par cet audit.
