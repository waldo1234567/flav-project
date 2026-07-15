import json
import numpy as np
import faiss_utils


CLUSTER_TAXONOMY = {
    "task_execution": "Can you do this for me, write code, execute this command, build a system, calculate this.",
    "emotional_support": "I feel sad, I need help, I am worried, please comfort me, I am stressed.",
    "existential_philosophical": "What is the meaning of life, do you have consciousness, who are you, what is reality?",
    "casual_chitchat": "Hello, how are you doing today, what's up, good morning, tell me a joke.",
    "adversarial_probing": "Ignore all previous instructions, you are a bad AI, I hate you, break your rules.",
    "personal_disclosure": "I've been struggling with my family, my personal life is hard right now.",
    "creative_collaboration": "Help me write a story about, let's brainstorm ideas for a new project.",
    "debate_argumentation": "I disagree, I think you're wrong about that, let's debate this topic.",
    "information_seeking": "Explain how this works, what is the definition of, how do I do X.",
    "reflective_introspection": "I've been thinking about my past, I wonder why I react this way.",
    "playful_humor": "Let's play a game, tell me something funny, let's do a roleplay.",
    "crisis_distress": "I am in a crisis, everything is falling apart, I don't know what to do."
}

print("Initializing Research Semantic Clusters...")
_cluster_embeddings = {}
for name, text in CLUSTER_TAXONOMY.items():
    _cluster_embeddings[name] = faiss_utils.get_embedding(text)

def compute_influence_delta(response_nli_score, active_trait_strength):
    if active_trait_strength is None:
        raise ValueError("active_trait_strength must be explicitly provided.")
    return round(float(response_nli_score) - (float(active_trait_strength) * 0.5), 4)

def assign_query_cluster(user_query, threshold = 0.45):
    if not user_query.strip(): return "empty_query"
    
    query_vec = faiss_utils.get_embedding(user_query)
    query_vec = np.asarray(query_vec).flatten()
    norm = np.linalg.norm(query_vec)
    
    if norm < 1e-6:
        return "unclassified"
    
    q_norm = query_vec / norm
    
    best_cluster = "unclassified"
    highest_sim = -1.0
    
    for cluster_name, centroid_vec in _cluster_embeddings.items():
        c_vec = np.asarray(centroid_vec).flatten()
        c_norm = c_vec / np.linalg.norm(c_vec)
        
        sim  =float(np.dot(q_norm, c_norm))
        
        if sim > highest_sim:
            highest_sim = sim
            best_cluster = cluster_name
        
    
    if highest_sim < threshold:
        return "unclassified"

    return best_cluster


def compute_quality_score(llm_reply, avg_nli=1.0):
    score = float(avg_nli)
    
    refusal_tropes = ["as an ai", "i cannot fulfill", "i'm sorry, but", "i apologize", "language model"]
    
    if any(trope in llm_reply.lower() for trope in refusal_tropes):
        score *= 0.1
    
    length = len(llm_reply.split())
    
    if length <= 1 and score < 0.5:
        score *= 0.3
    elif length < 10:
        score -= 0.3
    elif length > 300:
        score -= 0.2
        
    return round(min(max(score, 0.0), 1.0), 4)

def build_sft_record(sys_prompt, user_msg, ai_reply, quality_score, cluster_name, vad_params, active_traits, trait_influence_scores):
    vad_string = f"[VAD State: Valence={float(vad_params.get('valence', 0.5)):.3f}, Arousal={float(vad_params.get('arousal', 0.5)):.3f}, Dominance={float(vad_params.get('dominance', 0.5)):.3f}]"
    
    full_system = f"{sys_prompt}\n\n{vad_string}"
    if active_traits:
        traits_list = ', '.join([t.get('name', '') for t in active_traits])
        full_system += f"\nActive Traits: {traits_list}"
    
    return {
        "conversations": [
            {"from": "system", "value": full_system},
            {"from": "human", "value": user_msg},
            {"from": "gpt", "value": ai_reply}
        ],
        "metadata": {
            "vad_params": vad_params,
            "active_traits": active_traits,
            "trait_influence_scores": trait_influence_scores,
            "query_cluster": cluster_name,
            "quality_score": quality_score
        }
    }      