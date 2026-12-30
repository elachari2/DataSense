# Évaluation IA Locale & Confidentialité des Données — DataSense

## 1. Objectif et Distinction Fondamentale

DataSense **n'entraîne pas** de modèle de langage à partir de zéro. L'objectif est de **déployer des modèles ouverts existants** sur votre propre infrastructure afin que des données d'entreprise sensibles puissent être analysées sans jamais transmettre leur contenu à un fournisseur cloud externe.

Deux mécanismes assurent cette séparation :
1. **Abstraction `LLMProvider`** (`backend/services/llm_provider.py`) : interface commune partagée par `GeminiLLMService` (cloud) et `OllamaLLMService` (local HTTP).
2. **Mode strict `LOCAL_ONLY=true`** : force l'utilisation du fournisseur local `ollama` et empêche toute sollicitation de l'API Gemini, même si `LLM_PROVIDER` ou `LLM_API_KEY` sont renseignés.

---

## 2. Profil Matériel Mesuré (Poste Actuel)

Mesures relevées directement sur l'environnement Windows local :
- **Processeur** : Intel(R) Core(TM) i5-8350U @ 1.70 GHz (4 cœurs / 8 threads)
- **Mémoire RAM totale** : 7,8 Go
- **GPU** : Intel(R) UHD Graphics 620 (pas de GPU NVIDIA / CUDA dédié)
- **Espace disque libre** : ~22 Go sur `D:`
- **Ollama** : installé localement (`0.40.22`), service HTTP actif sur `127.0.0.1:11434` avec le modèle `qwen2.5:3b-instruct` importé et vérifié.

---

## 3. Étude Comparative des Modèles Locaux (Qwen vs Llama)

| Modèle (Ollama) | Taille disque (Q4_K_M) | RAM estimée en inférence | Compatibilité poste 8 Go CPU | Qualité FR / EN & NL2SQL | Recommandation |
|---|---|---|---|---|---|
| `qwen2.5:1.5b-instruct` | ~1,1 Go | ~1,8 Go | Confortable (rapide sur CPU) | Correcte sur requêtes simples, plus fragile sur jointures | Secours léger |
| **`qwen2.5:3b-instruct`** | ~2,0 Go | ~2,8 Go | **Recommandé sur CPU 8 Go** | Très bonne compréhension FR/EN et JSON structuré | **Meilleur compromis local 8 Go** |
| `llama3.2:3b` | ~2,0 Go | ~2,8 Go | Bonne sur CPU 8 Go | Solide en anglais, légèrement inférieur à Qwen en français/SQL | Alternative 3B |
| `qwen2.5:7b-instruct` | ~4,7 Go | ~6,0 Go+ | Trop juste sur 7,8 Go partagés (swap probable) | Excellente en FR/EN et SQL complexe | Recommandé si **≥ 16 Go RAM** ou GPU 8 Go VRAM |
| `llama3.1:8b` | ~4,9 Go | ~6,2 Go+ | Trop juste sur 7,8 Go partagés | Très bonne en raisonnement général | Recommandé si **≥ 16 Go RAM** ou GPU 8 Go VRAM |

### Embeddings Locaux

Les embeddings pour la recherche sémantique (textes utilisateurs, avis Olist et publications arXiv) tournent **déjà à 100 % localement** via `SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")` (vecteurs 384 dimensions stockés dans `pgvector`), sans aucun appel externe.

---

## 4. Déploiement Ollama sous Windows (PowerShell)

Lorsque vous souhaitez activer le mode 100 % local :

```powershell
# 1. Installer Ollama depuis https://ollama.com/download/windows
# 2. Télécharger le modèle recommandé pour ce poste
ollama pull qwen2.5:3b-instruct

# 3. Configurer .env :
# LLM_PROVIDER=ollama
# LOCAL_ONLY=true
# OLLAMA_MODEL=qwen2.5:3b-instruct
# OLLAMA_BASE_URL=http://127.0.0.1:11434

# 4. Vérifier et comparer les fournisseurs
.\.venv\Scripts\python.exe scripts\compare_llm_providers.py
```

---

## 5. Sécurité au-delà du Modèle Local

Faire tourner un modèle local ne suffit pas à sécuriser la plateforme. DataSense complète l'architecture locale par :
- **Authentification utilisateur** (mots de passe hachés via `scrypt` + sel aléatoire, jetons signés HMAC-SHA256).
- **Isolation stricte par propriétaire** sur les jeux de données importés et les conversations (HTTP 403 en cas d'accès croisé).
- **Validation SQL en lecture seule** (SQLGlot AST + liste blanche de schémas/tables + `SET TRANSACTION READ ONLY` + `statement_timeout`).
- **Protection anti-injection** : les descriptions utilisateur et valeurs de cellules sont marquées comme données non fiables et bornées en longueur ; les requêtes destructives explicites sont bloquées avant exécution.
- **Limitation d'upload** (`MAX_UPLOAD_MB`, `MAX_DATASET_ROWS`) et confidentialité des journaux (aucune clé API ni mot de passe loggé).

---

## 6. Résultats Mesurés sur ce Poste (`qwen2.5:3b-instruct` vs Gemini)

### Benchmark comparatif (`scripts/compare_llm_providers.py`, 6 prompts NL2SQL FR/EN)

| Fournisseur / Modèle | Mode | JSON valides | SQL valides | Latence moyenne | Remarques |
|---|---|---:|---:|---:|---|
| `gemini` (`gemini-3.1-flash-lite`) | Cloud | 6 / 6 | 6 / 6 | 2,313 s | Mesuré avant activation de `LOCAL_ONLY=true` |
| `ollama` (`qwen2.5:3b-instruct`) | Local CPU | 6 / 6 | 5 / 6 | 17,694 s | 5/5 requêtes SQL valides ; 6e question (`What is the total amount?`) classée à juste titre `clarification_required` (10,941 s – 23,430 s) |

### Test complet de bout en bout en mode strict `LOCAL_ONLY=true`

- **Endpoint confidentialité (`/api/system/privacy`)** : `local_only=true`, `active_provider_local=true`, libellé `Mode local privé activé`.
- **Import + question métier** (*« Combien de chiffre d'affaires total ? »*) : `status="success"`, `visualization="kpi"`, résultat vérifié `1650.0` (somme exacte de `500.0 + 750.0 + 400.0`), données Olist et arXiv inchangées.
- **Observation matérielle CPU 7,8 Go RAM** : sur un prompt NL2SQL complet (~1 256 tokens d'entrée avec profil de dataset), l'inférence CPU avec `qwen2.5:3b-instruct` a pris ~170 s (~8,9 tok/s en lecture de prompt, ~3,8 tok/s en génération), restant sous le délai configuré de 180 s mais confirmant qu'un serveur avec >= 16 Go de RAM ou GPU CUDA est recommandé en production multi-utilisateurs.
