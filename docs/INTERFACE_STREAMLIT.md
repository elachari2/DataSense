# Interface Streamlit

## Utilisation

Lancer l'application depuis la racine du repository :

```powershell
streamlit run app.py
```

Le navigateur ouvre DataSense. L'application présente une vue d'ensemble du dataset PostgreSQL actif, un assistant conversationnel et un espace Données pour consulter les tables/colonnes autorisées et demander un aperçu borné. Le profilage CSV local est indépendant. Saisissez une question dans l'assistant ou choisissez un exemple. Le backend détermine si elle nécessite le pipeline SQL, la recherche sémantique des résumés arXiv ou les deux; l'interface ne génère ni n'exécute elle-même de SQL.

Le dataset actif est configuré pour le processus avec `DB_NAME` et `DB_ALLOWED_QUERY_TABLES`; l'interface ne permet pas de le changer par utilisateur. Voir le [guide Backend & IA](BACKEND_IA.md) pour le routage, la validation SQL et les limites.

## Réponses et sources

- Les réponses texte sont affichées dans la conversation.
- Les résultats SQL sont présentés dans un tableau interactif, avec les lignes et la durée SQL lorsque ces informations sont disponibles.
- Les requêtes SQL validées sont consultables dans un volet repliable.
- Les publications retrouvées sont présentées avec leur score de similarité, leur identifiant arXiv, leur titre et leur résumé.
- Les graphiques ne sont proposés que si les colonnes retournées s'y prêtent : barres pour une dimension de cardinalité limitée et une mesure, courbe pour une date et une mesure, ou nuage de points pour deux mesures. Les résultats d'une seule ligne et les dimensions à plus de 30 valeurs distinctes ne déclenchent pas de graphique.
- Les réponses partielles et les erreurs sont signalées sans afficher de trace d'exception ni de détail de connexion.

## Historique et données locales

Les questions et réponses sont conservées dans `st.session_state` pendant la session Streamlit. Elles ne sont pas écrites dans PostgreSQL et ne survivent pas à la session. Le bouton **Nouvelle conversation** efface l'historique courant.

Le profilage CSV reste local à l'interface : les fichiers importés sont lus avec pandas et ne sont pas transmis à Gemini ni au service de questions. Le téléversement ne charge pas le fichier dans PostgreSQL et ne change pas le dataset actif. Les aperçus PostgreSQL de l'espace Données passent, eux, par le QueryExecutor et ses contrôles SQL.

## Exemples

- « Combien de publications ont été mises à jour en 2020 ? »
- « Quels articles traitent des réseaux neuronaux ? »
- « Quelles sont les catégories les plus fréquentes ? »

La disponibilité réelle des fonctions SQL et sémantiques dépend de la configuration du backend, de PostgreSQL, de Gemini et de `public.papers_semantic`. Voir [RECHERCHE_SEMANTIQUE.md](./RECHERCHE_SEMANTIQUE.md) pour l'initialisation de cette table.

## Tests

Les tests de l'interface utilisent `streamlit.testing.v1.AppTest` avec un orchestrateur simulé :

```powershell
python -m pytest tests/test_app.py -q
```

Ils n'appellent ni Gemini ni une base réelle. Pour la suite complète, voir la commande et les précautions de test dans le [README](../README.md#5-exécution-des-tests-automatisés).
