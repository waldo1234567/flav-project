import numpy as np
import requests, json
import llm_client

def compute_explanatory_residual(episode_emb : np.ndarray, trait_embeddings: list[np.ndarray]) -> float:
    T = np.array(trait_embeddings)
    if T.shape[0] == 0:
        return 1.0
    
    episode_emb = episode_emb.flatten()
    if T.ndim > 2:
        T = T.reshape(T.shape[0], -1)
    
    coeffs, _, _,_ = np.linalg.lstsq(T.T, episode_emb, rcond=None)
    reconstruction = T.T @ coeffs
    residual_norm = np.linalg.norm(episode_emb - reconstruction)
    episode_norm = np.linalg.norm(episode_emb)
    
    if episode_norm < 1e-8:
        return 0.0  
    
    return float(residual_norm / episode_norm)

def test_cluster_coherence(episode_embeddings: list[np.ndarray], threshold=0.50) -> tuple[bool, np.ndarray, float]:
    if len(episode_embeddings) < 2:
        return False, None

    sims = []
    flat_embeddings = [emb.flatten() for emb in episode_embeddings]
    
    for i in range(len(flat_embeddings)):
        for j in range(i + 1, len(flat_embeddings)):
            vec_i = flat_embeddings[i]
            vec_j = flat_embeddings[j]
            
            sim = np.dot(vec_i, vec_j) / (
                np.linalg.norm(vec_i) * np.linalg.norm(vec_j)
            )
            sims.append(sim)
            
    avg_sim = sum(sims) / len(sims)
    
    centroid = np.mean(flat_embeddings, axis=0)
   
    if avg_sim > threshold:
        return True, centroid, avg_sim

    return False,None, avg_sim


def extract_episodes(chats: list[dict], secret_arn:str) -> list[str]:
    chat_text = "\n".join([f"User: {c.get('user_message')}\nAI: {c.get('llm_reply')}" for c in chats])
    prompt = f"""Extract 3-5 concise, specific behavioral episodes from these interactions. 
    Focus on *what the AI did structurally* or *how it reacted*, not just the topic.
    Format as a strict JSON list of strings.
    Interactions:
    {chat_text}"""

    api_key = llm_client.get_api_key(secret_arn)
    
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash:generateContent?key={api_key}"
    res = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]})
    
    try:
        text = res.json()['candidates'][0]['content']['parts'][0]['text']
        text = text.replace("```json", "").replace("```", "").strip()
        return json.loads(text)
    except:
        return []
    


def synthesize_new_dimension(episodes: list[str], existing_traits: list[str], secret_arn: str) -> dict:
    prompt = f"""These behavioral episodes are NOT explained by existing traits:
    {episodes}
    
    Existing traits: {existing_traits}
    
    Your task:
    1. Name the dimension concisely.
    2. Describe what makes it structurally different from all existing traits.
    3. Estimate the VAD shift vector (range [-0.3, 0.3]).
    
    Return strict JSON: {{"trait_name": "...", "description": "...", "vad_shift_vector": {{"valence": 0.0, "arousal": 0.0, "dominance": 0.0}}}}"""

    api_key = llm_client.get_api_key(secret_arn)
    
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash:generateContent?key={api_key}"
    res = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]})
    
    try:
        text = res.json()['candidates'][0]['content']['parts'][0]['text']
        text = text.replace("```json", "").replace("```", "").strip()
        return json.loads(text)
    except:
        return None