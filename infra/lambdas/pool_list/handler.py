import json
import os
import boto3
from decimal import Decimal

dynamodb = boto3.resource('dynamodb')

class DecimalEncoder(json.JSONEncoder):
    def default(self, o):
        if isinstance(o, Decimal):
            return float(o)
        return super(DecimalEncoder, self).default(o)
    
def lambda_handler(event, context):
    try:
        res = dynamodb.Table(os.environ['TRAIT_POOL_TABLE']).scan()
        items = res.get('Items', [])
        
        return {
            "statusCode": 200,
            "body": json.dumps({"items": items}, cls=DecimalEncoder)
        }
    except Exception as e:
        return {"statusCode": 500, "body": json.dumps({"error": str(e)})}
