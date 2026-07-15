import json, os, boto3

dynamodb = boto3.resource('dynamodb')
s3_client = boto3.client('s3')
sqs_client = boto3.client('sqs')

PERSONAS_TABLE = os.environ.get('PERSONAS_TABLE')
ASSETS_BUCKET = os.environ.get('ASSETS_BUCKET')
CLEANUP_QUEUE_URL = os.environ.get('CLEANUP_QUEUE_URL')

def lambda_handler(event, context):
    try:
        persona_id = (event.get('pathParameters') or {}).get('persona_id')
        if not persona_id:
            return {
                "statusCode" : 400,
                "headers": {"Content-Type": "application/json"},
                "body" : json.dumps({"error": "persona_id is required in path"})
            }
        
        dynamodb.Table(PERSONAS_TABLE).delete_item(Key={'persona_id': persona_id}) # type: ignore
        
        if ASSETS_BUCKET:
            objects_to_delete = [{'Key': f"{persona_id}/memory.faiss"}, {'Key': f"{persona_id}/memory.json"}]
            try:
                s3_client.delete_objects(Bucket=ASSETS_BUCKET, Delete={'Objects': objects_to_delete}) # type: ignore
            
            except Exception as e:
                print(f"Error deleting S3 objects for persona {persona_id}: {str(e)}")
        
        
        sqs_client.send_message(
            QueueUrl=CLEANUP_QUEUE_URL,  # type: ignore
            MessageBody=json.dumps({"persona_id": persona_id})
        ) 
        
        return {"statusCode": 200, "headers": {"Content-Type": "application/json"}, "body": json.dumps({"message": f"Persona '{persona_id}' deleted. Background cleanup initiated."})}
    except Exception as e: 
        print(f"[ERROR] {str(e)}")
        return {"statusCode": 500, "body": json.dumps({"error": str(e)})}
    
    