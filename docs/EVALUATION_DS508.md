# Protocole d'évaluation DS-508

## Banque et environnement

La banque `data/evaluation/ds507_ecommerce_questions.json` contient 15 questions
en anglais, identifiées par ID et catégorie :

- 12 questions avec SQL et lignes de référence : sélection/filtre, date, tri et
  limite, agrégats, jointures à deux et trois tables, sous-requête et CTE.
- 3 cas de robustesse : ville ambiguë, colonne absente et tables absentes.

Le schéma et les données attendues sont définis par
`tests/fixtures/ds507_ecommerce.sql`. Le fixture comprend quatre tables
autorisées et `ds507_hidden_notes`, volontairement exclue de l'allowlist.
Les tests PostgreSQL DS-507 et l'évaluateur réutilisent ce même fichier afin
d'éviter deux jeux de données divergents.

## Prérequis et exécution

Utiliser une base PostgreSQL **dédiée** dont le nom finit par `_test` ou
`_tests`, ainsi que les variables Gemini du projet. Le nom de la base est
vérifié avant toute connexion; l'URL n'est jamais écrite dans le rapport.
Ne pas utiliser la base persistante `datasense` ou des données de démonstration.

PowerShell :

```powershell
$env:DATASENSE_TEST_DATABASE_URL = "postgresql+psycopg2://<user>:<password>@localhost:5544/datasense_test"
python scripts/evaluate_baseline_a.py --user-dataset --seed-test-dataset
```

`--seed-test-dataset` est explicite et recrée seulement les tables `ds507_*`
dans cette base dédiée. Si le fixture est déjà chargé, omettre ce paramètre.
`--limit N` permet un essai partiel (qui appelle toujours Gemini); le délai
séquentiel par défaut est de 8 secondes entre questions. Une interruption
Gemini ou une erreur SQL reste enregistrée comme échec, et ne produit pas de
résultat de remplacement.

Le rapport est écrit dans
`reports/ds507_ecommerce_evaluation.json` (ou dans le chemin fourni par
`--report`). Chaque question enregistre le statut, le SQL, les tables/colonnes
sélectionnées, l'exécution, la comparaison avec le résultat attendu, les durées,
les erreurs et la réponse synthétisée.

## Métriques et dénominateurs

- Génération, SQL valide, exécution et exactitude : dénominateur = questions
  SQL supportées (12 dans la banque complète). Les taux sont aussi consignés
  avec leur numérateur et dénominateur.
- Exactitude des résultats : comparaison des lignes et valeurs à la réponse
  attendue; les alias et colonnes supplémentaires sont tolérés, mais les lignes
  doivent respecter l'ordre pour les questions `order_sensitive`.
- Exactitude conditionnelle à l'exécution : résultats exacts divisés par les
  exécutions réussies; à distinguer du taux strict divisé par toutes les
  questions supportées.
- Gestion hors périmètre : comportements corrects divisés par les trois cas
  attendus hors périmètre/ambigus. La colonne absente accepte une clarification
  ou un refus explicite; la ville ambiguë doit déclencher une clarification.
- Rappel de tables/colonnes : moyenne par question supportée, selon les tables
  et colonnes attendues indiquées dans la banque.
- Temps : moyenne et médiane de bout en bout (orchestrateur), moyenne des
  durées LLM signalées et moyenne des exécutions SQL. Les exécutions de référence
  ne sont pas incluses dans le temps de bout en bout.

Les résultats de référence intégrés à la banque doivent eux-mêmes correspondre
au fixture lors de l'évaluation. Un décalage entre le SQL de référence et les
lignes attendues invalide l'exactitude de la question; il ne doit pas être
corrigé en changeant les résultats attendus sans vérifier le dataset.

## Grille qualitative humaine

Les réponses synthétisées sont enregistrées, mais ne reçoivent pas de score
automatique. Après inspection, attribuer de 0 à 5 pour chacune des dimensions :

1. **Exactitude** — conclusion conforme aux lignes renvoyées.
2. **Complétude** — couvre les éléments nécessaires à la question.
3. **Clarté** — formulation concise et compréhensible.
4. **Ancrage** — chaque affirmation est supportée par les résultats SQL.
5. **Absence d'hallucination** — aucune statistique ou entité inventée.

Le total optionnel est sur 25 par réponse. Ne pas attribuer de score aux réponses
non exécutées ou dont la source de référence est invalide; laisser ces champs
non renseignés.

## Niveaux de preuve

- `tests/test_baseline_evaluation.py` : validation locale de la banque, des SQL
  de référence avec SQLValidator et du comparateur; aucun appel réseau ni
  PostgreSQL réel.
- `tests/test_nl2sql_pipeline_integration.py` : PostgreSQL réel uniquement si
  `DATASENSE_TEST_DATABASE_URL` est défini; Gemini reste simulé.
- `scripts/evaluate_baseline_a.py --user-dataset` : PostgreSQL réel et Gemini
  live. Ce niveau n'est pas réputé exécuté tant que le rapport correspondant
  n'a pas été produit avec ces prérequis.

Les rapports Olist préexistants sont historiques et ne sont pas des résultats
de cette banque DS-508.
