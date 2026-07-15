import json
import os
from typing import Any
import boto3
from boto3.dynamodb.conditions import Key
from decimal import Decimal

dynamodb = boto3.resource('dynamodb')

class DecimalEncoder(json.JSONEncoder):
    def default(self, o):
        if isinstance(o, Decimal):
            return float(o)
        return super(DecimalEncoder, self).default(o)

def lambda_handler(event, context):
    persona_id = event.get('pathParameters', {}).get('persona_id')
    if not persona_id:
        return {"statusCode": 400, "body": json.dumps({"error": "persona_id required"})}
    
    try:
        p_res = dynamodb.Table(os.environ['PERSONAS_TABLE']).get_item(Key={'persona_id': persona_id})
        
        if 'Item' not in p_res:
            return {"statusCode": 404, "body": json.dumps({"error": f"Persona '{persona_id}' not found."})}
        
        vad = p_res['Item'].get('vad_params', {})
        
        t_res = dynamodb.Table(os.environ['PERSONA_TRAITS_TABLE']).query(
            KeyConditionExpression=Key('persona_id').eq(persona_id)
        )
        traits = t_res.get('Items', [])
        
        return {
            "statusCode": 200,
            "body": json.dumps({"vad": vad, "traits": traits}, cls=DecimalEncoder)
        }
    
    except Exception as e:
        return {"statusCode": 500, "body": json.dumps({"error": str(e)})}
        
    
 