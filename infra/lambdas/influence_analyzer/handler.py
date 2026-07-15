import os, json
import boto3
from boto3.dynamodb.conditions import Key
import nli_utils

dynamodb = boto3.resource('dynamodb')

PERSONA_TRAITS_TABLE = os.environ.get('PERSONA_TRAITS_TABLE')
TRAIT_POOL_TABLE = os.environ.get('TRAIT_POOL_TABLE')
TRAIT_INFLUENCE_TABLE = os.environ.get('TRAIT_INFLUENCE_TABLE')

def lambda_handler(event, context):
    for record in event['Records']:
        payload = json.loads(record['body'])
        persona_id = payload['persona_id']
        message_id = payload['message_id']
        ai_reply = payload['llm_reply']
        
        trait_res = dynamodb.Table(PERSONA_TRAITS_TABLE).query(KeyConditionExpression=Key('persona_id').eq(persona_id)) # type: ignore
        active_traits = []
        
        for t in trait_res.get('Items', []):
            t_def = dynamodb.Table(TRAIT_POOL_TABLE).get_item(Key={'trait_name' : t['trait_name']}) # type: ignore
            if 'Item' in t_def:
                active_traits.append(t_def['Item'])
        
        with dynamodb.Table(TRAIT_INFLUENCE_TABLE).batch_writer() as batch: # type: ignore
            for trait in active_traits:
                trait_name = trait['trait_name']
                hypothesis = f"The speaker is exhibiting {trait_name}: {trait['description']}"
                
                entailment_score = nli_utils.get_entailment_score(ai_reply, hypothesis)
                
                batch.put_item(Item= {
                    'persona_id': persona_id,
                    'message_id': f"{message_id}#{trait_name}",
                    'trait_name': trait_name,
                    'nli_score': str(round(entailment_score, 4))
                })
    
    return {
        "statusCode": 200, 
        "body": "Influence Analysis Complete"
    }