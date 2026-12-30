# Catalogue des figures — Rapport PFA DataSense

Ce dossier regroupe les **9 captures d’écran réelles** de l’application web finale (**React + TypeScript + Tailwind CSS + Recharts** connectée à **FastAPI** et **PostgreSQL + pgvector**), prêtes à être insérées dans le rapport de projet de fin d’année.

*(Pour rappel, conservez également vos captures techniques déjà présentes dans le rapport : **Figure 4.1** — Conteneur PostgreSQL avec `pgvector` sous Docker, et **Figure 4.3** — Test de similarité multilingue. L’ancienne **Figure 5.5** du prototype Streamlit peut désormais être présentée comme étape initiale et complétée par les captures React ci-dessous.)*

---

## 1. `01_accueil_datasense.png`
- **Emplacement recommandé** : Chapitre 5 — Section 5.7 (*Interface*)
- **Titre de la figure** : *Figure 5.6 — Page d’accueil de l’application web finale DataSense*
- **Description (prête à copier dans le rapport)** :  
  Cette capture présente l’écran d’accueil de la version finale développée avec React, TypeScript et Tailwind CSS. L’interface est conçue pour un utilisateur non technique : elle met en avant l’importation rapide de fichiers CSV ou JSON par glisser-déposer, un parcours guidé en trois étapes (*Importer*, *Vérifier la compréhension*, *Obtenir des réponses fiables*) et l’accès direct aux jeux de données récemment utilisés (*netflix titles*, *superstore*). La barre latérale distingue clairement les données personnelles de l’utilisateur des environnements de démonstration optionnels, sans exposer de jargon technique ni de requête SQL.

---

## 2. `02_gestion_mes_donnees.png`
- **Emplacement recommandé** : Chapitre 5 — Section 5.7 (*Interface*) ou Section 5.5 (*Sécurité*)
- **Titre de la figure** : *Figure 5.7 — Interface de gestion et d’isolation des jeux de données importés*
- **Description (prête à copier dans le rapport)** :  
  La page *Mes données* regroupe l’ensemble des fichiers importés dans l’espace utilisateur isolé (`user_datasets`). On y observe les deux jeux de données publics utilisés pour la validation (*netflix titles* : 6 234 lignes et 12 colonnes ; *superstore* : 10 800 lignes et 21 colonnes), ainsi que l’état d’activation, le badge de confidentialité (*Espace local*), et les actions disponibles : activation du jeu de données, consultation de la compréhension automatique, exploration paginée des lignes, renommage et suppression sécurisée.

---

## 3. `03_apercu_profilage_ambiguite.png`
- **Emplacement recommandé** : Chapitre 5 — Section 5.1 (*Compréhension du fichier importé*)
- **Titre de la figure** : *Figure 5.8 — Profilage automatique, indicateurs de qualité et détection d’ambiguïté sur `superstore.csv`*
- **Description (prête à copier dans le rapport)** :  
  Après l’importation du jeu de données réel `superstore.csv`, DataSense établit automatiquement un profil déterministe avant tout appel au LLM : domaine métier identifié (*Ventes / commerce*), volume (10 800 enregistrements, 21 colonnes), période couverte (`2015-01-03` au `2018-12-30`), score de qualité global (**Correcte — 83/100**), 504 doublons et 6,75 % de valeurs manquantes. L’application détecte également les ambiguïtés nécessitant une confirmation humaine (ici le choix entre les colonnes de date `Order Date` et `Ship Date`) et propose des questions suggérées directement ancrées dans les colonnes réelles du fichier.

---

## 4. `04_assistant_kpi_chiffres_verifies.png`
- **Emplacement recommandé** : Chapitre 5 — Section 5.2 (*Du langage naturel au résultat*) ou Chapitre 6 — Section 6.3 (*Scénarios de bout en bout*)
- **Titre de la figure** : *Figure 6.1 — Restitution d’une question chiffrée globale sous forme d’indicateurs clés (KPI) et de tableau vérifié*
- **Description (prête à copier dans le rapport)** :  
  À la question en français *« Quel est le chiffre d'affaires total (Sales) et le profit total (Profit) ? »* posée sur `superstore.csv`, le moteur de visualisation côté serveur sélectionne automatiquement un affichage par cartes KPI (**2 297 200,86** pour les ventes totales et **286 397,02** pour le profit total), accompagné d’un tableau de *Chiffres vérifiés* exportable en CSV et de suggestions de suivi contextuel. Ces valeurs correspondent exactement au calcul de contrôle réalisé indépendamment avec `pandas`, et aucune requête SQL n’est exposée à l’utilisateur standard.

---

## 5. `05_assistant_graphique_barres.png`
- **Emplacement recommandé** : Chapitre 5 — Section 5.4 (*Visualisation*) ou Chapitre 6 — Section 6.3 (*Scénarios de bout en bout*)
- **Titre de la figure** : *Figure 6.2 — Comparaison des ventes et du profit par catégorie avec graphique en barres groupées*
- **Description (prête à copier dans le rapport)** :  
  Pour la demande *« Compare le total des ventes (Sales) par catégorie de produits »*, DataSense génère automatiquement un graphique en barres groupées (*Total sales* et *Total profit*) via Recharts, comparant *Furniture*, *Office Supplies* et *Technology*. Le tableau vérifié sous-jacent présente les valeurs exactes issues de PostgreSQL (*Technology* : 836 154,03 ; *Furniture* : 741 999,80 ; *Office Supplies* : 719 047,03) ainsi qu’une ligne vide correspondant aux enregistrements incomplets présents dans le fichier CSV brut. Aucun symbole monétaire non présent dans les données n’est inventé.

---

## 6. `06_assistant_serie_temporelle_courbe.png`
- **Emplacement recommandé** : Chapitre 5 — Section 5.4 (*Visualisation*) ou Chapitre 6 — Section 6.3 (*Scénarios de bout en bout*)
- **Titre de la figure** : *Figure 6.3 — Visualisation d’une série temporelle annuelle (2015–2018) générée à partir de `Order Date`*
- **Description (prête à copier dans le rapport)** :  
  La question *« Comment les ventes (Sales) ont-elles évolué par année ? »* déclenche une représentation en courbe chronologique validée par le backend. Grâce à la conversion automatique des dates au format américain (`MM/DD/YYYY`) en type `timestamp` lors de l’importation et à la prise en charge des fonctions de date PostgreSQL par le validateur SQLGlot, la plateforme restitue la progression annuelle exacte (2015 : 484 247,50 ; 2016 : 470 532,51 ; 2017 : 609 205,60 ; 2018 : 733 215,26) accompagnée d’une synthèse concise et du tableau exportable.

---

## 7. `07_assistant_recherche_semantique_multilingue.png`
- **Emplacement recommandé** : Chapitre 4 — Section 4.4 (*Recherche sémantique*) ou Chapitre 6 — Section 6.3 (*Scénarios de bout en bout*)
- **Titre de la figure** : *Figure 6.4 — Recherche sémantique multilingue (FR → EN) sur le catalogue `netflix_titles.csv` sans graphique artificiel*
- **Description (prête à copier dans le rapport)** :  
  Cette capture illustre une interrogation sémantique formulée en français (*« Trouve des films ou séries qui parlent d'intelligence artificielle, de robots ou de futur dystopique »*) exécutée sur les 2 000 descriptions en anglais indexées localement dans `pgvector` avec `paraphrase-multilingual-MiniLM-L12-v2`. DataSense retrouve des titres pertinents tels que *Automata* (59,8 %), *The Matrix* (48,5 %) et *9* (46,2 %), restitue une synthèse en français et affiche les extraits sources avec leur score de pertinence, sans générer de graphique artificiel.

---

## 8. `08_espace_demonstrations_olist.png`
- **Emplacement recommandé** : Chapitre 4 — Section 4.1 (*Jeu de données Olist*) ou Chapitre 5 — Section 5.7 (*Interface*)
- **Titre de la figure** : *Figure 4.4 — Intégration d’Olist comme environnement de démonstration optionnel*
- **Description (prête à copier dans le rapport)** :  
  Conformément au positionnement produit de DataSense, le jeu de données e-commerce Olist (514 642 lignes réparties sur 5 tables et 40 968 avis vectorisés) est isolé dans un espace de démonstration optionnel. Il permet au jury ou à un nouvel utilisateur de tester immédiatement des questions structurées, sémantiques ou hybrides sans avoir à importer de fichier personnel.

---

## 9. `09_espace_demonstrations_arxiv.png`
- **Emplacement recommandé** : Chapitre 4 (*Jeux de démonstration*) ou Chapitre 5 — Section 5.7 (*Interface*)
- **Titre de la figure** : *Figure 4.5 — Environnement de démonstration scientifique arXiv (682 publications indexées)*
- **Description (prête à copier dans le rapport)** :  
  En complément d’Olist, DataSense propose un second environnement de démonstration fondé sur un échantillon de 682 publications scientifiques arXiv, toutes vectorisées dans `pgvector` (`public.papers_semantic`). L’utilisateur peut lancer une recherche sémantique rapide ou interroger l’évolution annuelle et les catégories des articles scientifiques directement depuis l’assistant conversationnel.
