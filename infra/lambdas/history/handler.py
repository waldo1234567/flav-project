import json
import os
import boto3
from boto3.dynamodb.conditions import Key, Attr

dynamodb = boto3.resource('dynamodb')
TABLE_NAME = os.environ.get('CONVERSATIONS_TABLE')

def lambda_handler(event, context):
    try:
        body = json.loads(event.get('body', '{}'))
        persona_id = body.get('persona_id')
        user_id = body.get('user_id', 'cli_user')
        
        if not persona_id:
            return {
                "statusCode" : 400,
                "headers": {"Content-Type": "application/json"},
                "body" : json.dumps({"error": "persona_id is required"})
            }
        
        table = dynamodb.Table(TABLE_NAME) # type: ignore
        
        response = table.query(
            IndexName = 'user_id-timestamp-index',
            KeyConditionExpression=Key('user_id').eq(user_id),
            FilterExpression=Attr('persona_id').eq(persona_id)
        )
        
        items = response.get('Items', [])
        
        formatted_history = []
        
        for item in items:
            formatted_history.append({
                "role" : "User",
                "timestamp" : item.get('timestamp'),
                "text" : item.get('user_message')
            })
            
            formatted_history.append({
                "role" : "AI",
                "timestamp" : item.get('timestamp'),
                "text": item.get('llm_reply')
            })
            
            
        return {
            "statusCode": 200,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"history": formatted_history})
        }
    
    except Exception as e: 
        print(f"[ERROR] {str(e)}")
        return {"statusCode": 500, "body": json.dumps({"error": "Internal Server Error"})}