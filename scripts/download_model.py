from sentence_transformers import SentenceTransformer
import os

print("Downloading all-MiniLM-L6-v2 to container...")
model = SentenceTransformer("all-MiniLM-L6-v2")
model.save("var/task/minilm-model")
print("Download complete.")

