import json, os, boto3

from decimal import Decimal

class DecimalEncoder(json.JSONEncoder):
    def default(self, o):
        if isinstance(o, Decimal):
            return float(o) if o % 1 else int(o)
        return super(DecimalEncoder, self).default(o)

dynamodb = boto3.resource('dynamodb')
TABLE_NAME = os.environ.get('PERSONAS_TABLE')

def lambda_handler(event, context):
    try:
        persona_id = (event.get('pathParameters') or {}).get('persona_id')
        if not persona_id:
            return {"statusCode": 400, "body": '{"error": "persona_id required in path"}'}
        
        res = dynamodb.Table(TABLE_NAME).get_item(Key={'persona_id': persona_id}) # type: ignore
        
        if 'Item' not in res:
            return {"statusCode": 404, "body": '{"error": "Persona not found"}'}
            
        return {"statusCode": 200, "body": json.dumps(res['Item'], cls=DecimalEncoder)}
    except Exception as e: return {"statusCode": 500, "body": json.dumps({"error": str(e)})}