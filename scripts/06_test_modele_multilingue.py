from sentence_transformers import SentenceTransformer, util

print("=" * 65)
print("DATASENSE - TEST DU MODELE MULTILINGUE")
print("=" * 65)

MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"

print("\nChargement du modèle...")
model = SentenceTransformer(MODEL_NAME)

print("Modèle chargé avec succès.")

# Phrases de recherche scientifique en deux langues
phrases = [
    "Les réseaux neuronaux apprennent des représentations utiles.",
    "Neural networks learn useful representations.",
    "Les systèmes distribués coordonnent des calculs à grande échelle."
]

print("\nGénération des embeddings...")
embeddings = model.encode(
    phrases,
    convert_to_tensor=True,
    normalize_embeddings=True
)

print("Embeddings générés.")

print("\nDimensions des vecteurs :")
print(embeddings.shape)

# Comparaison des deux premières phrases
similarity_1 = util.cos_sim(
    embeddings[0],
    embeddings[1]
).item()

# Comparaison entre une phrase française et une phrase sans rapport
similarity_2 = util.cos_sim(
    embeddings[0],
    embeddings[2]
).item()

print("\nRésultats de similarité :")
print(
    "Français / anglais (même sujet) :",
    round(similarity_1, 4)
)
print(
    "Français / français (sujet différent) :",
    round(similarity_2, 4)
)

print("\nTEST TERMINE.")