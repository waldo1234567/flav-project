import time
import uuid
import boto3

dynamodb = boto3.resource('dynamodb')

def log_interaction(conversations_table, metrics_table, persona_id, user_id, request_id, user_message, llm_reply, latency_ms, tokens):
    timestamp = str(int(time.time()))
    message_id = str(uuid.uuid4())
    
    
    cost_usd = (tokens / 1_000_000) * 0.75
    
    # 1. State Persistence
    dynamodb.Table(conversations_table).put_item(Item={
        'persona_id': persona_id, 'message_id': message_id, 'user_id': user_id, 
        'timestamp': timestamp, 'user_message': user_message, 'llm_reply': llm_reply
    })
    
    # 2. CloudWatch/Dashboard Metrics
    dynamodb.Table(metrics_table).put_item(Item={
        'persona_id': persona_id, 'request_id': request_id,
        'timestamp': timestamp, 'latency_ms': latency_ms, 'tokens': tokens,
        'cost_usd' : str(cost_usd)
    })
    
    return message_id