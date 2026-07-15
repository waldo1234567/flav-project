import torch
from sentence_transformers import CrossEncoder

MODEL_PATH = '/var/task/nli-model'
print("Initializing local DeBERTa NLI model...")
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