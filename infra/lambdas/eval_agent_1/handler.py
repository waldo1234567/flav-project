import os, boto3
from boto3.dynamodb.conditions import Key

dynamodb = boto3.resource('dynamodb')
METRICS_TABLE = os.environ.get('METRICS_TABLE')

def lambda_handler(event, context):
    persona_id = event.get('persona_id')
    if not persona_id: raise ValueError("persona_id missing from state")
    
    metrics_res = dynamodb.Table(METRICS_TABLE).query(KeyConditionExpression=Key('persona_id').eq(persona_id)) # type: ignore
    metrics = metrics_res.get('Items', [])
    
    avg_latency = sum(int(m.get('latency_ms', 0)) for m in metrics) / max(1, len(metrics)) # type: ignore
    total_tokens = sum(int(m.get('tokens', 0)) for m in metrics) # type: ignore
    
    return {
        "persona_id" : persona_id,
        "avg_latency_ms" : round(avg_latency, 2),
        "total_tokens_period" : total_tokens,
        "interaction_count": len(metrics)
    }
    
    