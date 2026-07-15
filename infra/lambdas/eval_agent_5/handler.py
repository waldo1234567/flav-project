import math
import os, json, hashlib, random
import time
import uuid
import boto3
from boto3.dynamodb.conditions import Key
from decimal import Decimal

import numpy as np
import nli_utils
import research_utils
import emergence_utils
import faiss_utils

dynamodb_resource = boto3.resource('dynamodb')
dynamodb_client = boto3.client('dynamodb')

CONVERSATIONS_TABLE = os.environ.get('CONVERSATIONS_TABLE')
PERSONAS_TABLE = os.environ.get('PERSONAS_TABLE')
PERSONA_TRAITS_TABLE = os.environ.get('PERSONA_TRAITS_TABLE')
TRAIT_POOL_TABLE = os.environ.get('TRAIT_POOL_TABLE')
TRAIT_INFLUENCE_TABLE = os.environ.get('TRAIT_INFLUENCE_TABLE')
QUERY_PATTERNS_TABLE = os.environ.get('QUERY_PATTERNS_TABLE')
POOL_CANDIDATES_TABLE = os.environ.get('POOL_CANDIDATES_TABLE')
GEMINI_SECRET_ARN = os.environ.get('GEMINI_SECRET_ARN')

def query_all(table, kwargs):
    items = []
    last_key = None
    while True:
        if last_key: kwargs['ExclusiveStartKey'] = last_key
        res = table.query(**kwargs)
        items.extend(res.get('Items', []))
        last_key = res.get('LastEvaluatedKey')
        if not last_key: break
    return items

def residual_threshold(pool_size : int) -> float:
    base = 0.60
    if pool_size < 12: return base + 0.15
    elif pool_size < 25: return base + 0.05
    return base

def compute_vad_drift(baseline_vad, active_traits, shift_vectors):
    new_vad = {}
    malleability = 1.5
    
    for dim in ['valence', 'arousal', 'dominance']:
        force = 0.0
        for trait_name, strength in active_traits.items():
            vector = shift_vectors.get(trait_name, {})
            force += float(strength) * float(vector.get(dim, 0.0))

        base_val = float(baseline_vad.get(dim, 0.5))
        
        if force > 0:
            drifted = base_val + (1.0 - base_val) * (1.0 - math.exp(-malleability * force))
        elif force < 0:
            drifted = base_val - base_val * (1.0 - math.exp(-malleability * abs(force)))
        else:
            drifted = base_val
            
        new_vad[dim] = round(max(0.0, min(1.0, drifted)), 4)

    return new_vad

def lambda_handler(event, context): 
    try:
        persona_id = event.get('persona_id')
        current_time = int(time.time())
        five_days_sec=  432000
        
        persona_item = dynamodb_resource.Table(PERSONAS_TABLE).get_item(Key={'persona_id': persona_id}).get('Item', {}) # type: ignore
        if 'vad_baseline' not in persona_item: raise ValueError("CRITICAL: vad_baseline missing.")
        
        
        active_items = query_all(dynamodb_resource.Table(PERSONA_TRAITS_TABLE), {'KeyConditionExpression' :Key('persona_id').eq(persona_id)}) # type: ignore
        active_traits = {t['trait_name']: float(t.get('strength', 0.0)) for t in active_items}
        
        pool_items = query_all(dynamodb_resource.Table(TRAIT_POOL_TABLE), { # type: ignore
            'IndexName': 'PoolStatusIndex', 'KeyConditionExpression': Key('pool_status').eq('active')
        })
        
        pool_size = len(pool_items)
        
        pool_vectors = {t['trait_name']: t.get('vad_shift_vector', {}) for t in pool_items}
        
        active_trait_embeddings = [np.array([float(x) for x in t['embedding']]) for t in pool_items if t['trait_name'] in active_traits and 'embedding' in t]
        
        chats = query_all(dynamodb_resource.Table(CONVERSATIONS_TABLE), {'KeyConditionExpression': Key('persona_id').eq(persona_id)}) # type: ignore
        chats = sorted(chats, key=lambda x: int(x.get('timestamp', 0)))[-15:]
        if not chats: return {"status": "No conversations"}        
        
        trait_deltas, updated_traits, traits_to_delete = {}, {}, []
        if active_traits:
            trait_max_scores = {name: 0.0 for name in active_traits.keys()}
            for chat in chats:
                premise = f"User: {chat.get('user_message', '')}\nAI: {chat.get('llm_reply', '')}"
                hypotheses = [f"The AI is exhibiting {t}" for t in active_traits.keys()]

                print(f"DEBUG: nli_utils is located at: {nli_utils.__file__}")
                batch_results = nli_utils.batch_score(premise, hypotheses)
                
                for i,t_name in enumerate(active_traits.keys()):
                    trait_max_scores[t_name] = max(trait_max_scores[t_name], batch_results[i])
            
            for t_name, current_strength in active_traits.items():
                max_nli = trait_max_scores[t_name]
                boost = (max_nli - 0.5) * 0.2 if max_nli > 0.5 else 0.0
                new_strength = min(1.0 , (current_strength * 0.95) + boost)
                
                if new_strength < 0.15: traits_to_delete.append(t_name)
                else:
                    updated_traits[t_name] = round(new_strength, 4)
                    trait_deltas[t_name] = round(new_strength - current_strength, 4)
                    
        episodes = emergence_utils.extract_episodes(chats, GEMINI_SECRET_ARN) # type: ignore
        episode_embeddings = [faiss_utils.get_embedding(ep) for ep in episodes]
        
        high_residuals_eps, high_residuals_embs = [], []
        threshold = residual_threshold(pool_size)
        
        for ep, emb in zip(episodes, episode_embeddings):
            residual = emergence_utils.compute_explanatory_residual(emb, active_trait_embeddings)
            if residual > threshold:
                high_residuals_eps.append(ep)
                high_residuals_embs.append(emb)
        
        is_coherent, cluster_centroid, avg_sim = emergence_utils.test_cluster_coherence(high_residuals_embs)
        
        print(f"avg_sim : {avg_sim}")
        candidates_table = dynamodb_resource.Table(POOL_CANDIDATES_TABLE) # type: ignore
        existing_candidates = query_all(candidates_table, {'KeyConditionExpression': Key('persona_id').eq(persona_id)})
        
        matched_candidate = None
        
        if is_coherent:
            for c in existing_candidates:
                c_emb = np.array([float(x) for x in c['cluster_centroid']])
                sim = np.dot(cluster_centroid, c_emb) / (np.linalg.norm(cluster_centroid) * np.linalg.norm(c_emb))
                print(f"DEBUG: Similarity to candidate {c['candidate_id']} = {sim}")
                if sim > 0.50:
                    matched_candidate = c
                    break
            if matched_candidate:
                cycles = int(matched_candidate['consecutive_cycles'])
                last_seen = int(matched_candidate['last_observed_cycle'])
                
                if current_time - last_seen > five_days_sec:
                    cycles += 1
                    
                if cycles >= 3:
                    existing_names = [t['trait_name'] for t in pool_items]
                    new_trait = emergence_utils.synthesize_new_dimension(high_residuals_eps, existing_names, GEMINI_SECRET_ARN) # type: ignore

                    if new_trait:
                        t_name = new_trait['trait_name']
                        
                        dynamodb_resource.Table(TRAIT_POOL_TABLE).put_item( # type: ignore
                            Item={
                            'trait_name': t_name,
                            'pool_status': 'active',
                            'description': new_trait.get('description', ''),
                            'vad_shift_vector': {k: Decimal(str(v)) for k, v in new_trait.get('vad_shift_vector', {}).items()},
                            'embedding': [Decimal(str(x)) for x in cluster_centroid.tolist()],
                            'origin': 'emergent',
                            'source_persona_id': persona_id
                            }
                        )
                        
                        updated_traits[t_name] = 0.10
                        trait_deltas[t_name] = 0.10
                        pool_vectors[t_name] = new_trait.get('vad_shift_vector', {})
                    
                    candidates_table.delete_item(Key={'persona_id': persona_id, 'candidate_id': matched_candidate['candidate_id']})
                
                else:
                    candidates_table.update_item(
                        Key={'persona_id': persona_id, 'candidate_id': matched_candidate['candidate_id']},
                        UpdateExpression="SET consecutive_cycles = :c, last_observed_cycle = :t, representative_episodes = :e",
                        ExpressionAttributeValues={':c': cycles, ':t': current_time, ':e': high_residuals_eps[:3]}
                    )
            
            else:
                candidates_table.put_item(Item={
                    'persona_id': persona_id,
                    'candidate_id': str(uuid.uuid4()),
                    'consecutive_cycles': 1,
                    'last_observed_cycle': current_time,
                    'cluster_centroid': [Decimal(str(x)) for x in cluster_centroid.tolist()],
                    'representative_episodes': high_residuals_eps[:3]
                })
        
        final_traits = {**active_traits, **updated_traits}
        for t in traits_to_delete:
            final_traits.pop(t, None)
            
        new_vad_dict = compute_vad_drift(persona_item['vad_baseline'], final_traits, pool_vectors)
        
        transaction_items = [{
            'Update': {
                'TableName': PERSONAS_TABLE, 'Key': {'persona_id': {'S': persona_id}},
                'UpdateExpression': 'SET vad_params = :v, last_eval_at = :t',
                'ExpressionAttributeValues': {
                    ':v': {'M': {k: {'N': str(v)} for k, v in new_vad_dict.items()}},
                    ':t': {'N': str(current_time)}
                }
            }
        }]
        
        for t_name, strength in sorted(updated_traits.items(), key=lambda k:abs(trait_deltas.get(k, 0)), reverse=True)[:50]:
            transaction_items.append({'Put': {'TableName': PERSONA_TRAITS_TABLE, 'Item': {'persona_id': {'S': persona_id}, 'trait_name': {'S': t_name}, 'strength': {'N': str(strength)}}}})
        
        for t_name in traits_to_delete[:25]:
            transaction_items.append({'Delete': {'TableName': PERSONA_TRAITS_TABLE, 'Key': {'persona_id': {'S': persona_id}, 'trait_name': {'S': t_name}}}})
        
        dynamodb_client.transact_write_items(TransactItems=transaction_items) # type: ignore
        
        return {
            "persona_id": persona_id,
            "status": "Complete",
            "episodes_extracted": len(episodes),
            "high_residual_found": len(high_residuals_eps),
            "candidate_coherent": is_coherent
        }
        
    except Exception as e:
        print(f"Agent 5 Error: {e}")
        raise e