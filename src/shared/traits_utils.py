import numpy as np

def _cosine_sim(vec1, vec2):
    n1 = np.linalg.norm(vec1)
    n2 = np.linalg.norm(vec2)
    
    if n1 < 1e-6 or n2 < 1e-6:
        return 0.0
    
    return float(np.dot(vec1, vec2) / (n1 * n2))

def calculate_trait_mass(traits: list[dict]) -> float:
    return sum(float(t.get('strength', 0.0)) for t in traits if float(t.get('strength', 0.0)) >= 0.30)

def fuse_trait_sets(traits_a: list[dict], traits_b: list[dict]) -> list[dict]:
    
    merged_pool = {}
    all_traits = traits_a + traits_b
    skip_indices = set()
    
    for i, t1 in enumerate(all_traits):
        if i in skip_indices: continue
        
        current_best = t1
        emb1 = np.array([float(x) for x in t1.get('embedding', [])])
        
        for j in range(i+1, len(all_traits)):
            if j in skip_indices: continue
            
            t2 = all_traits[j]
            emb2 = np.array([float(x) for x in t2.get('embedding', [])])
            
            if np.linalg.norm(emb1) > 0 and np.linalg.norm(emb2) > 0:
                sim = _cosine_sim(emb1, emb2)
                
                if sim > 0.85:
                    if float(t2['strength']) > float(current_best['strength']):
                        t2_copy = dict(t2)
                        t2_copy['strength'] = max(float(t1['strength']), float(t2['strength']))
                        current_best = t2_copy
                    else:
                        current_best['strength']  = max(float(t1['strength']), float(t2['strength']))
                    skip_indices.add(j)
        
        merged_pool[current_best['name']] = dict(current_best)
    
    trait_names = list(merged_pool.keys())
    
    
    for i in range(len(trait_names)):
        for j in range(i + 1, len(trait_names)):
            t_a = merged_pool[trait_names[i]]
            t_b = merged_pool[trait_names[j]]
            
            vec_a = np.array([float(t_a.get('vad_shift_vector', {}).get(d, 0.0)) for d in ['valence','arousal','dominance']])
            vec_b = np.array([float(t_b.get('vad_shift_vector', {}).get(d, 0.0)) for d in ['valence','arousal','dominance']])
            
            norm_a = np.linalg.norm(vec_a)
            norm_b = np.linalg.norm(vec_b)
            
            if norm_a < 1e-6 or norm_b < 1e-6:
                continue
            
            conflict_degree = max(0.0, -_cosine_sim(vec_a, vec_b))
            
            if conflict_degree > 0.30:
                annihilation = min(float(t_a['strength']), float(t_b['strength'])) * conflict_degree
                t_a['strength'] = float(t_a['strength']) - annihilation
                t_b['strength'] = float(t_b['strength']) - annihilation
        
    surviving_traits = [t for t in merged_pool.values() if float(t['strength']) >= 0.05]
    
    return surviving_traits