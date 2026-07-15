import json, os, uuid, time
import boto3
import requests
import llm_client
from boto3.dynamodb.conditions import Key
import traits_utils

dynamodb = boto3.resource('dynamodb')
PERSONAS_TABLE = os.environ.get('PERSONAS_TABLE')
PERSONA_TRAITS_TABLE = os.environ.get('PERSONA_TRAITS_TABLE')
TRAIT_POOL_TABLE = os.environ.get('TRAIT_POOL_TABLE')
GEMINI_SECRET_ARN = os.environ.get('GEMINI_SECRET_ARN')

def get_persona_data(persona_id):
    p_res = dynamodb.Table(PERSONAS_TABLE).get_item(Key={'persona_id': persona_id}) # type: ignore
    if 'Item' not in p_res: raise ValueError(f"Persona {persona_id} not found")
    
    t_res = dynamodb.Table(PERSONA_TRAITS_TABLE).query(KeyConditionExpression=Key('persona_id').eq(persona_id))
    active_traits = t_res.get('Items', [])
    
    enriched_traits = []
    
    for t in active_traits:
        pool_res = dynamodb.Table(TRAIT_POOL_TABLE).get_item(Key={'trait_name': t['trait_name']}) # type: ignore
        pool_data = pool_res.get('Item', {})
        enriched_traits.append({
            'name': t['trait_name'],
            'strength': float(t.get('strength', 0.0)),
            'vad_shift_vector': pool_data.get('vad_shift_vector', {}),
            'embedding': pool_data.get('embedding', [])
        })
    
    return p_res['Item'], enriched_traits

def lambda_handler(event, context):
    try:
        body = json.loads(event.get('body', '{}'))
        parent_a_id = body.get('parent_a')
        parent_b_id = body.get('parent_b')
        child_id = body.get('child_id')
        
        if not all([parent_a_id, parent_b_id, child_id]):
            return {"statusCode": 400, "body": '{"error": "parent_a, parent_b, and child_id required"}'}
        
        pA, traitsA = get_persona_data(parent_a_id)
        pB, traitsB = get_persona_data(parent_b_id)
        
        mass_a  =traits_utils.calculate_trait_mass(traitsA)
        mass_b = traits_utils.calculate_trait_mass(traitsB)
        total_mass = mass_a + mass_b
        
        weight_a = (mass_a / total_mass) if total_mass > 0 else 0.5
        weight_b = 1.0 - weight_a
        
        child_vad = {}
        for dim in ['valence', 'arousal', 'dominance']:
            val_a = float(pA.get('vad_baseline', {}).get(dim, 0.5))
            val_b = float(pB.get('vad_baseline', {}).get(dim, 0.5))
            child_vad[dim] = round((weight_a * val_a) + (weight_b * val_b), 4)
        
        surviving_traits = traits_utils.fuse_trait_sets(traitsA, traitsB)
        
        dominant_parent = "Parent A" if weight_a >= 0.5 else "Parent B"
        recessive_parent = "Parent B" if weight_a >= 0.5 else "Parent A"
        
        synthesis_prompt = f"""You are synthesizing a new AI persona named '{child_id}'.
Parent A ({weight_a:.0%} influence):
{pA.get('system_prompt', '')}

Parent B ({weight_b:.0%} influence):
{pB.get('system_prompt', '')}

The dominant influence is {dominant_parent} at {max(weight_a, weight_b):.0%}. Let their core character lead, with {recessive_parent} as a secondary texture.

Write a single, cohesive system prompt for {child_id}.
Rules:
- Focus STRICTLY on identity, backstory, and worldview.
- FATAL ERROR TO AVOID: Do NOT write instructions regarding tone, emotion, or syntax. Emotional parameters are injected dynamically at runtime.
- Never reference "Parent A", "Parent B", fusion, or blending.
- Begin directly with "You are {child_id}..."
- Output only the prompt text, nothing else."""

        api_key = llm_client.get_api_key(GEMINI_SECRET_ARN)
        model_name = "gemini-3.5-flash"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
        payload = {"contents": [{"parts": [{"text": synthesis_prompt}]}]}
        res = requests.post(url, json=payload)
        res.raise_for_status()
        child_prompt = res.json()['candidates'][0]['content']['parts'][0]['text'].strip()
        
        dynamodb.Table(PERSONAS_TABLE).put_item(Item = {
            'persona_id': child_id,
            'system_prompt': child_prompt,
            'vad_baseline': {k: str(v) for k, v in child_vad.items()},
            'vad_params': {k: str(v) for k, v in child_vad.items()},
            'last_eval_at': int(time.time()),
            'parents': [parent_a_id, parent_b_id]
        })
        
        for t in surviving_traits:
            dynamodb.Table(PERSONA_TRAITS_TABLE).put_item(Item = {
                'persona_id': child_id,
                'trait_name': t['name'],
                'strength': str(round(t['strength'], 4))
            })
        
        return {"statusCode": 200, "body": json.dumps({"child_id": child_id, "status": "Fused successfully"})}
    
    except Exception as e:
        return {"statusCode": 500, "body": json.dumps({"error": str(e)})}