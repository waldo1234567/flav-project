import json
import os
import boto3
from decimal import Decimal

dynamodb = boto3.resource('dynamodb')
TRAIT_POOL_TABLE = os.environ.get('TRAIT_POOL_TABLE')

def to_dec(val):
    try:
        f_val = float(val)
        if not __import__('math').isfinite(f_val):
            return Decimal('0.0')
        return Decimal(str(f_val))
    except (ValueError, TypeError):
        return Decimal('0.0')

def lambda_handler(event, context):
    try:
        table = dynamodb.Table(TRAIT_POOL_TABLE)
        
        with open('seed_traits.json', 'r') as f:
            traits = json.load(f)
        
        with table.batch_writer() as batch:
            for trait in traits:
                batch.put_item(Item={
                    'trait_name': trait['trait_name'],
                    'description': trait['description'],
                    'discovery_source': 'system_seed',
                    'pool_status': 'active',
                    'vad_shift_vector': {
                        'valence': to_dec(trait['vad_shift_vector']['valence']),
                        'arousal': to_dec(trait['vad_shift_vector']['arousal']),
                        'dominance': to_dec(trait['vad_shift_vector']['dominance'])
                    }
                })
        
        return {
            "statusCode": 200,
            "body": json.dumps({"message": f"Successfully seeded {len(traits)} traits into the global pool."})
        }
    
    except Exception as e:
        return {"statusCode": 500, "body": json.dumps({"error": str(e)})}