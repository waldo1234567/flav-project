import os
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

print("Initializing local MiniLM model...")

MODEL_PATH = '/var/task/minilm-model'

if os.path.exists(MODEL_PATH):
    print("Initializing MiniLM model from Lambda container path...")
    _model = SentenceTransformer(MODEL_PATH)
else:
    print("Container path not found. Initializing MiniLM from HuggingFace (local cache)...")
    # This will download and cache the model on your local Windows machine automatically
    _model = SentenceTransformer('all-MiniLM-L6-v2')

def get_embedding(text):
    vector = _model.encode(text)
    return np.array(vector, dtype=np.float32)

def generate_empty_index():
    return faiss.IndexFlatL2(384)