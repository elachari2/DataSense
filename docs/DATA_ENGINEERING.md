# DataSense — Documentation technique Data Engineering



## 1. Présentation



Dans le cadre de la Semaine 5 du projet DataSense, un module d'ingestion générique a été développé afin de permettre l'importation, l'analyse et le stockage de datasets fournis par l'utilisateur.



L'objectif est de préparer DataSense à travailler avec des données autres que le dataset e-commerce Olist utilisé initialement.



Le module prend actuellement en charge les formats CSV et JSON. Il repose sur Pandas pour le traitement des données et PostgreSQL pour leur stockage.



**État actuel :** les services backend d'importation, de profilage et de stockage sont implémentés et testés. Leur intégration avec l'interface Streamlit et le moteur NL2SQL générique reste une étape ultérieure.



---



## 2. Architecture du module



Les fonctionnalités sont organisées dans le dossier `backend/ingestion/`.



```text

backend/

└── ingestion/

    ├── __init__.py

    ├── dataset_loader.py

    ├── dataset_profiler.py

    └── dataset_storage.py



tests/

├── test_dataset_loader.py

├── test_dataset_profiler.py

└── test_dataset_storage.py

```



### 2.1. dataset_loader.py — Importation des données



Ce module est responsable du chargement des fichiers fournis par l'utilisateur.



**Fonction principale :** `load_dataset(uploaded_file, filename)`



Responsabilités :

- Identifier le format du fichier à partir de son extension.

- Charger les fichiers CSV avec `pandas.read_csv()`.

- Charger les fichiers JSON avec `pandas.read_json()`.

- Convertir les données en DataFrame Pandas.

- Gérer les erreurs de lecture et les fichiers invalides.

- Refuser les formats non pris en charge.



Formats pris en charge :

- CSV

- JSON (notamment les tableaux d'objets JSON).



Une exception personnalisée `DatasetImportError` permet de gérer les erreurs d'importation.



### 2.2. dataset_profiler.py — Profilage des données



Ce module analyse le contenu d'un DataFrame avant son stockage.



**Fonction principale :** `profile_dataset(data, preview_rows=10)`



Indicateurs calculés :



| Indicateur | Description |

|---|---|

| row_count | Nombre de lignes |

| column_count | Nombre de colonnes |

| duplicate_rows | Nombre de lignes dupliquées |

| dtype | Type de données de chaque colonne |

| missing_count | Nombre de valeurs manquantes |

| missing_percentage | Pourcentage de valeurs manquantes |

| unique_count | Nombre de valeurs distinctes non manquantes |

| is_empty | Indique si une colonne est entièrement vide |

| sample_values | Quelques valeurs représentatives |



Le module retourne également :

- Un aperçu limité du dataset.

- Des recommandations concernant les problèmes de qualité détectés.



Le profilage ne modifie pas le DataFrame original.



Une attention particulière est portée aux valeurs imbriquées des fichiers JSON, notamment les listes et les objets, lors du calcul des valeurs distinctes et des doublons.



### 2.3. dataset_storage.py — Stockage PostgreSQL



Ce module assure la persistance des datasets importés dans PostgreSQL.



**Fonctions principales :**



| Fonction | Responsabilité |

|---|---|

| `store_dataset(data, filename)` | Stocker un dataset et ses métadonnées |

| `get_active_dataset()` | Récupérer le dataset actuellement actif |

| `list_datasets()` | Lister les datasets importés |

| `_validate_dataset(data, filename)` | Vérifier les données avant stockage |



#### Organisation PostgreSQL



Les données Olist existantes sont conservées séparément des datasets importés.



```text

PostgreSQL : datasense

│

├── public

│   ├── customers

│   ├── orders

│   ├── order_items

│   ├── order_payments

│   ├── order_reviews

│   └── reviews_semantic

│

└── user_datasets

    ├── dataset_<UUID_1>

    ├── dataset_<UUID_2>

    ├── dataset_<UUID_N>

    │

    └── dataset_metadata

```



Le schéma `user_datasets` est créé automatiquement lors du premier stockage.



Chaque dataset possède une table indépendante dont le nom est généré à partir d'un identifiant UUID.



#### Métadonnées enregistrées



La table `dataset_metadata` contient notamment :



| Champ | Description |

|---|---|

| dataset_id | Identifiant unique du dataset |

| original_filename | Nom original du fichier |

| table_name | Nom de la table PostgreSQL |

| row_count | Nombre de lignes |

| column_count | Nombre de colonnes |

| imported_at | Date et heure d'importation |

| is_active | Indique si le dataset est actif |



Le dernier dataset importé devient automatiquement le dataset actif. L'ancien dataset actif est désactivé.



---



## 3. Sécurité et fiabilité



Plusieurs mécanismes ont été intégrés :



- Validation du type de données avant stockage.

- Refus des datasets sans lignes ou sans colonnes.

- Détection des noms de colonnes dupliqués.

- Validation des noms de colonnes et de leur longueur selon les contraintes PostgreSQL.

- Génération automatique des noms de tables à partir d'identifiants UUID.

- Utilisation de paramètres SQL pour les valeurs des métadonnées.

- Utilisation de transactions SQLAlchemy avec `engine.begin()`.

- Annulation des modifications de la transaction en cas d'échec.

- Utilisation de `if_exists="fail"` pour éviter d'écraser une table existante.



Les données Olist restent dans leur schéma existant et ne sont pas remplacées par les données importées.



---



## 4. Technologies utilisées



| Technologie | Utilisation |

|---|---|

| Python 3.12 | Langage de développement |

| Pandas | Importation et manipulation des données |

| PostgreSQL 16 | Stockage relationnel |

| SQLAlchemy | Connexion et gestion des transactions |

| Psycopg2 | Driver PostgreSQL |

| Pytest | Tests automatisés |

| UUID | Identifiants uniques des datasets |



---



## 5. Exemples d'utilisation



### Importer un fichier CSV ou JSON



```python

from backend.ingestion.dataset_loader import load_dataset



data = load_dataset(uploaded_file, "customers.csv")

```



La fonction retourne un DataFrame Pandas.



### Analyser un dataset



```python

from backend.ingestion.dataset_profiler import profile_dataset



profile = profile_dataset(data)



print("Lignes :", profile["row_count"])

print("Colonnes :", profile["column_count"])

print("Doublons :", profile["duplicate_rows"])

print(profile["columns"])

print(profile["recommendations"])

```



### Enregistrer un dataset



```python

from backend.ingestion.dataset_storage import store_dataset



result = store_dataset(data, "customers.csv")



print(result)

```



### Récupérer le dataset actif



```python

from backend.ingestion.dataset_storage import get_active_dataset



active_dataset = get_active_dataset()



print(active_dataset)

```



### Consulter les datasets importés



```python

from backend.ingestion.dataset_storage import list_datasets



datasets = list_datasets()



for dataset in datasets:

    print(dataset)

```



---



## 6. Tests automatisés



Les tests sont organisés par module.



| Fichier | Fonctionnalités testées |

|---|---|

| `test_dataset_loader.py` | Import CSV/JSON et gestion des erreurs |

| `test_dataset_profiler.py` | Profilage, doublons, valeurs manquantes et JSON imbriqué |

| `test_dataset_storage.py` | Validation, stockage simulé, métadonnées et rollback |



### Exécuter les tests d'ingestion



```powershell

python -m pytest tests/test_dataset_loader.py -v

python -m pytest tests/test_dataset_profiler.py -v

python -m pytest tests/test_dataset_storage.py -v

```



### Exécuter toute la suite



```powershell

python -m pytest -v

```



**Dernier résultat obtenu :**

- 252 tests réussis.

- 1 test ignoré.

- Aucune erreur.

- `git diff --check` ne signale aucune anomalie.



Les tests de stockage automatisés utilisent une connexion PostgreSQL simulée pour vérifier les comportements du service. Les imports CSV et JSON ont également été testés séparément avec la véritable base PostgreSQL `datasense`.



Le test ignoré est un test d'intégration PostgreSQL nécessitant une base de test dédiée configurée avec `DATASENSE_TEST_DATABASE_URL`.



---



## 7. Limites actuelles et perspectives



Le module d'ingestion constitue une première étape vers une plateforme capable d'analyser des datasets personnalisés.



Fonctionnalités réalisées :

- Importation CSV et JSON.

- Profilage et diagnostic de qualité.

- Stockage PostgreSQL dynamique.

- Gestion des métadonnées.

- Gestion du dataset actif.



Évolutions prévues :

- Intégration de l'importation dans l'interface Streamlit.

- Connexion du dataset actif au moteur NL2SQL.

- Généralisation du Schema Linking.

- Adaptation des prompts Gemini au schéma importé.

- Renforcement des contrôles de sécurité SQL pour les tables dynamiques.

- Ajout éventuel du format XLSX.

- Évaluation des réponses générées à partir des datasets utilisateurs.



**Objectif final :** permettre à un utilisateur d'importer son propre dataset, d'en comprendre la structure et de poser des questions en langage naturel afin d'obtenir des réponses analytiques pertinentes.


