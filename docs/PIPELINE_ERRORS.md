# Gestion des questions non supportées et des erreurs

## Parcours et contrats

`QuestionOrchestrator` sélectionne le dataset configuré et route les questions
arXiv vers SQL, recherche sémantique ou les deux. Pour un dataset Olist ou
utilisateur, il conserve le chemin SQL existant. Les résultats restent des
`NL2SQLResponse`; le statut, `error_code`, `error_message` et, pour Gemini,
`provider_status` distinguent les erreurs des résultats valides.

Les statuts principaux sont :

- `unsupported` : le schéma ne contient pas de correspondance exploitable, la
  question est hors périmètre, ou le modèle indique qu'elle ne peut pas être
  traitée.
- `clarification_required` : une référence est ambiguë ou les tables candidates
  ne sont pas reliées par une relation connue.
- `security_rejected` : le SQL produit n'a pas passé le `SQLValidator`; il
  n'est pas exécuté.
- `execution_error` : le SQL a été validé, mais `QueryExecutor` a retourné une
  erreur d'exécution.
- `success` avec `row_count == 0` : l'exécution a réussi sans lignes; ce n'est
  pas une erreur. La synthèse reçoit ce nombre et doit indiquer qu'aucun
  enregistrement ne correspond, sans inventer de résultat.
- `partial` : dans une demande mixte, une source est indisponible mais une
  réponse peut être fournie à partir des sources qui ont réussi. L'indisponibilité
  des autres sources est indiquée au modèle de synthèse.

`SchemaLinker` ne déduit pas de clés étrangères. Quand plusieurs tables
pertinentes sont séparées dans le graphe des relations observées, il demande une
précision et `NL2SQLService` n'appelle pas Gemini pour générer du SQL. Une
absence de correspondance dans le schéma produit `NO_SCHEMA_MATCH`; un schéma
configuré mais inutilisable produit `EMPTY_SCHEMA`.

## Erreurs Gemini et fallback

`GeminiLLMService` est l'unique propriétaire du fallback. Il classe les erreurs
du fournisseur, respecte le nombre maximal de tentatives par modèle et ne
répète pas les quotas journaliers. Les erreurs 5xx, les timeouts, les erreurs de
connexion reconnues, les 404 de modèle et certains 429 peuvent essayer un autre
modèle configuré. Un 400 non lié à la compatibilité du modèle et les erreurs
d'authentification arrêtent le fallback. Un quota explicitement limité au
projet met la chaîne en pause; changer de modèle n'est pas un contournement de
quota.

Les erreurs réseau reconnues sont classées `GEMINI_CONNECTION_ERROR`. Les
messages renvoyés aux consommateurs sont contrôlés et ne contiennent ni le
message brut du fournisseur ni les détails de transport. Les erreurs HTTP
conservent leur catégorie et leur statut fournisseur lorsque disponibles. Les
réponses vides ou JSON invalides sont refusées; les champs propres à SQL ou au
routage sont ensuite validés par le service qui les consomme.

Voir [la politique de fallback Gemini](./GEMINI_MODEL_FALLBACK.md) pour les
paramètres de tentatives, les cooldowns et les tests.

## Sécurité, erreurs de services et logs

Une erreur de génération, de validation, d'exécution ou de synthèse n'est jamais
transformée en résultat SQL réussi. En particulier, une erreur du
`QueryExecutor` n'est pas envoyée à la synthèse comme si elle était un jeu de
données; l'exception est le mode mixte, où les sources réellement disponibles
peuvent encore être synthétisées en signalant les sources manquantes.

Les refus SQL restent soumis au `SQLValidator`; aucun fallback IA ne contourne
la validation. Les exceptions internes sont journalisées par catégorie et type
d'exception, sans loguer la clé API, les prompts, les résultats SQL, les secrets
ou le message brut de la base. Les messages destinés à l'utilisateur ne
contiennent pas de trace d'appel.

La réponse de l'interface existante est conservée; ce changement n'ajoute pas
d'endpoint ni de contrat API et ne modifie pas le frontend.

## Tests et limites

Les tests unitaires simulent les réponses Gemini et les services backend; ils
ne valident pas la disponibilité réelle de Gemini ni celle de PostgreSQL. La
classification des erreurs réseau couvre les classes de transport reconnues du
SDK installé (`httpx2`), les erreurs de résolution de nom et les timeouts
`urllib3`. Une exception inconnue ou une erreur de configuration de transport
non récupérable est traitée comme une erreur de requête et ne déclenche pas de
tentative sur d'autres modèles.

La classification « hors périmètre » de l'orchestrateur arXiv dépend du résultat
structuré du modèle de routage. Aucun filtre lexical local n'est ajouté :
l'application ne possède pas de taxonomie exhaustive des sujets de recherche,
et les mots inconnus ou les faibles résultats de recherche ne suffisent pas à
prouver qu'une question est hors périmètre. Une règle de ce type risquerait de
rejeter une question pertinente sur un sujet peu représenté. Les datasets
structurés utilisent le rapprochement du schéma et refusent les questions sans
correspondance.
