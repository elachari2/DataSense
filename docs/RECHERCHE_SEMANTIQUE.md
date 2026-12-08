# Recherche sémantique des publications arXiv

## Architecture

`QuestionOrchestrator` construit un contexte immuable par requête à partir de la
configuration serveur (`DB_NAME` et `DB_ALLOWED_QUERY_TABLES`). Il le transmet
au NL2SQL et au `SchemaLinker`; les services vérifient que le contexte correspond
toujours aux réglages actifs. Les métadonnées sont réintrospectées et filtrées
sur l'allowlist à chaque question.

- En mode Olist (nom de base `olist` ou `olist_*`), l'orchestrateur utilise uniquement SQL. Sinon, le mode arXiv est activé si `arxiv_papers` figure dans l'allowlist; l'orchestrateur classe alors la demande en SQL, sémantique ou mixte. SQL interroge le schéma actif via `NL2SQLService`.
- La recherche sémantique arXiv encode la question avec `paraphrase-multilingual-MiniLM-L12-v2`, puis cherche les résumés les plus proches dans `public.papers_semantic` avec pgvector. Elle n'est appelée qu'en mode arXiv.
- En mode Olist ou dataset utilisateur, la question suit directement le pipeline SQL; la synthèse utilise seulement les résultats SQL. Aucun résultat de recherche arXiv n'est injecté dans ce mode.

Le dataset actif est configuré **par processus**, et non sélectionné par requête ou par utilisateur. Pour Olist ou un autre dataset relationnel, définissez `DB_NAME` et une allowlist explicite de tables publiques dans `DB_ALLOWED_QUERY_TABLES` avant de démarrer l'application. Redémarrez le processus après un changement de base ou d'allowlist. Il n'existe actuellement ni sélecteur de dataset par utilisateur ni mécanisme d'authentification/autorisation; cette configuration ne fournit donc pas d'isolation entre utilisateurs. L'importeur CSV de l'interface sert au profilage local et ne change pas la base active interrogée par NL2SQL.

Le moteur utilise uniquement le schéma visible et les tables autorisées; les requêtes générées passent toujours par `SQLValidator`. Le contrat de `QuestionOrchestrator.process_question(question, execute=...)` et l'interface utilisateur ne changent pas.

Les vecteurs sont normalisés et mesurent 384 dimensions. Au plus cinq publications et 2 000 caractères par résumé sont transmis à Gemini. Les métadonnées SQL et les textes des résumés sont des données non fiables; ils ne constituent jamais des instructions. Les tests injectent les modèles et les connexions simulés, sans charger le snapshot complet.

## Préparer PostgreSQL

Le snapshot brut attendu est `data/raw/arxiv-metadata-oai-snapshot.json`. Il est exclu de Git. Créez d'abord `arxiv_papers`, puis importez les notices par lots :

```powershell
Get-Content .\sql\05_create_schema.sql | docker compose exec -T db psql -v ON_ERROR_STOP=1 -U postgres -d datasense
python scripts/05_import_arxiv_postgresql.py --limit 1000
python scripts/05_import_arxiv_postgresql.py
```

Le lecteur JSONL traite un enregistrement à la fois. Chaque lot est validé indépendamment; les conflits d'identifiant sont ignorés, ce qui permet de reprendre un import interrompu. `--limit` sert à vérifier l'accès à la source et à la base avant l'import complet.

La recherche vectorielle est facultative. Elle stocke les embeddings dans une table séparée liée à `arxiv_papers` :

```powershell
Get-Content .\sql\06_create_papers_semantic.sql | docker compose exec -T db psql -v ON_ERROR_STOP=1 -U postgres -d datasense
python scripts/08_generate_paper_embeddings.py
```

Le calcul des embeddings sur plusieurs millions de résumés peut prendre longtemps et consommer des ressources. Le script reprend par lots et ajoute uniquement les notices sans vecteur. La recherche SQL reste disponible sans cette étape.

## Tests

```powershell
python -m pytest tests/test_arxiv_data.py tests/test_semantic_search_service.py tests/test_question_orchestrator.py -q
```

Les tests du lecteur couvrent la normalisation des champs arXiv, les dates, les JSON invalides et l'absence de fichier à partir de petits fixtures synthétiques. Aucun test ne parcourt les 5,4 Go de données. Le test PostgreSQL de l'exécuteur SQL est opt-in et doit être configuré avec une base de test.
