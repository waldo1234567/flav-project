import json, os, uuid, boto3

sfn_client = boto3.client('stepfunctions')
STATE_MACHINE_ARN = os.environ.get('STATE_MACHINE_ARN')

def lambda_handler(event, context):
    try:
        persona_id = (event.get('pathParameters') or {}).get('persona_id')
        if not persona_id:
            return {
                "statusCode" : 400,
                "body": '{"error": "persona_id required"}'
            }
        execution_name = f"eval-{persona_id}={str(uuid.uuid4())[:8]}"
        
        response = sfn_client.start_execution(
            stateMachineArn=STATE_MACHINE_ARN, # type: ignore
            name=execution_name,
            input = json.dumps({
                "persona_id" : persona_id
            })
        )
        
        return {
            "statusCode": 202,
            "body" : json.dumps({
                "message": f"Pipeline started", 
                "execution_arn": response['executionArn']
            })
        }
        
    except Exception as e:
        return {"statusCode": 500, "body": json.dumps({"error": str(e)})}