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
        res = dynamodb.Table(TABLE_NAME).scan() # type: ignore
        return {"statusCode": 200, "body": json.dumps({"personas": res.get('Items', [])}, cls=DecimalEncoder)}
    except Exception as e: return {"statusCode": 500, "body": json.dumps({"error": str(e)})}