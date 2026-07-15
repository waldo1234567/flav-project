import json, os, boto3
from boto3.dynamodb.conditions import Key


dynamodb = boto3.resource('dynamodb')
CONVERSATIONS_TABLE = os.environ.get('CONVERSATIONS_TABLE')
METRICS_TABLE = os.environ.get('METRICS_TABLE')

def cleanup_table(table_name, partition_key_name, sort_key_name, persona_id):
    if not table_name: return
    
    table = dynamodb.Table(table_name) # type: ignore
    exclusive_start_key = None
    
    while True:
        
        query_kwargs = {
            'KeyConditionExpression': Key(partition_key_name).eq(persona_id),
        }
        
        if exclusive_start_key:
            query_kwargs['ExclusiveStartKey'] = exclusive_start_key # type: ignore
            
        response = table.query(**query_kwargs) # type: ignore
        items = response.get('Items', [])
        
        if items:
            with table.batch_writer() as batch:
                for item in items:
                    batch.delete_item(Key={
                        partition_key_name: item[partition_key_name],
                        sort_key_name: item[sort_key_name]
                    })
        
        exclusive_start_key = response.get('LastEvaluatedKey')
        if not exclusive_start_key:
            break

def lambda_handler(event, context):
    for record in event['Records']:
        payload = json.loads(record['body'])
        persona_id = payload.get('persona_id')
        
        if not persona_id:
            print("No persona_id found in message, skipping...")
            continue
        
        cleanup_table(CONVERSATIONS_TABLE, 'persona_id', 'message_id', persona_id) # type: ignore
        cleanup_table(METRICS_TABLE, 'persona_id', 'request_id', persona_id)
        
        print(f"Deep cleanup completed for {persona_id}")
    
    return {"statusCode": 200, "body": json.dumps({"message": "Cleanup completed"})}