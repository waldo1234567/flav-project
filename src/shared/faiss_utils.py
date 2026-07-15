import os
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

print("Files in root:", os.listdir('.'))
if os.path.exists('/opt'):
    print("Files in /opt:", os.listdir('/opt'))

stats = os.stat('/opt/minilm-model/model.safetensors')
print(f"Model size in bytes: {stats.st_size}") 
print("Exact contents of folder:", os.listdir('/opt/minilm-model'))


MODEL_PATH = os.environ.get('MODEL_DIR', '/opt/minilm-model')
FALLBACK_MODEL_PATH = '/var/task/minilm-model'
print("Initializing local MiniLM model... trying:", MODEL_PATH)
if not os.path.isdir(MODEL_PATH) and os.path.isdir(FALLBACK_MODEL_PATH):
    print(f"Model directory {MODEL_PATH} not found, falling back to {FALLBACK_MODEL_PATH}")
    MODEL_PATH = FALLBACK_MODEL_PATH


_model = SentenceTransformer(MODEL_PATH)

def get_embedding(text):
    vector = _model.encode(text)
    return np.array(vector, dtype=np.float32)

def generate_empty_index():
    return faiss.IndexFlatL2(384)