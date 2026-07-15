import os
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

MODEL_PATH = '/var/task/minilm-model'
print("Initializing local MiniLM model...")

_model = SentenceTransformer(MODEL_PATH)

def get_embedding(text):
    vector = _model.encode(text)
    return np.array(vector, dtype=np.float32)

def generate_empty_index():
    return faiss.IndexFlatL2(384)