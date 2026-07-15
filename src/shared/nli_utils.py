import os

import torch
from sentence_transformers import CrossEncoder

MODEL_PATH = os.environ.get('NLI_MODEL_DIR', '/opt/nli-model')
FALLBACK_MODEL_PATH = '/var/task/nli-model'
print("Initializing local DeBERTa NLI model... trying:", MODEL_PATH)
if not os.path.isdir(MODEL_PATH) and os.path.isdir(FALLBACK_MODEL_PATH):
    print(f"NLI model directory {MODEL_PATH} not found, falling back to {FALLBACK_MODEL_PATH}")
    MODEL_PATH = FALLBACK_MODEL_PATH

_classifier = CrossEncoder(MODEL_PATH)

def get_entailment_score(premise, hypothesis):
    scores = _classifier.predict([(premise, hypothesis)])
    probabilities = torch.nn.functional.softmax(torch.tensor(scores), dim = 1)
    
    return probabilities[0][1].item()

def batch_score(premise, hypotheses):
    if not hypotheses:
        return []

    pairs = [(premise, hyp) for hyp in hypotheses]
    scores = _classifier.predict(pairs)
    probabilities = torch.nn.functional.softmax(torch.tensor(scores), dim = 1)
    return [prob[1].item() for prob in probabilities]