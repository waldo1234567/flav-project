import json
import os
import boto3
import time
from boto3.dynamodb.conditions import Key
import research_utils

dynamodb = boto3.resource('dynamodb')
s3_client = boto3.client('s3')

ASSETS_BUCKET = os.environ.get('ASSETS_BUCKET')
CONVERSATIONS_TABLE = os.environ.get('CONVERSATIONS_TABLE')
PERSONAS_TABLE = os.environ.get('PERSONAS_TABLE')
PERSONA_TRAITS_TABLE = os.environ.get('PERSONA_TRAITS_TABLE')
TRAIT_INFLUENCE_TABLE = os.environ.get('TRAIT_INFLUENCE_TABLE')

def query_all(table, key_condition):
    items = []
    last_key = None
    while True:
        kwargs = {'KeyConditionExpression': key_condition}
        if last_key:
            kwargs['ExclusiveStartKey'] = last_key
        res = table.query(**kwargs)
        items.extend(res.get('Items', []))
        last_key = res.get('LastEvaluatedKey')
        
        if not last_key:
            break
    
    return items

def lambda_handler(event, context):
    try:
        body = json.loads(event.get('body', '{}')) if event.get('body') else event
        persona_id = body.get('persona_id')
        quality_threshold = float(body.get('quality_threshold', 0.0))
        if not persona_id:
            return {
                "statusCode": 400, 
                "body": '{"error": "persona_id required"}'
            }
            
        
        persona_res = dynamodb.Table(PERSONAS_TABLE).get_item(Key={'persona_id' : persona_id}) # type: ignore
        persona_item = persona_res.get('Item', {})
        
        sys_prompt = str(persona_item.get('system_prompt', 'You are a helpful AI.'))
        persona_vad = persona_item.get('vad_params', {"valence": "0.5", "arousal": "0.5", "dominance": "0.5"})
        
        print(f"[INFO] Base Sys PROMPT :  {sys_prompt[:50]}...")

        chats = query_all(dynamodb.Table(CONVERSATIONS_TABLE), Key('persona_id').eq(persona_id)) # type: ignore
        if not chats:
            return {
                "statusCode": 404,
                "body": json.dumps({"error": "No data to export."})
            }
        
        influence_records = query_all(dynamodb.Table(TRAIT_INFLUENCE_TABLE), Key('persona_id').eq(persona_id)) # type: ignore
        
        msg_influence_map = {}
        for record in influence_records:
            msg_id = record.get('message_id')
            msg_influence_map[msg_id] = record.get('response_scores', {})
        
        local_file = f"/tmp/{persona_id}_sft.jsonl"
        s3_key = f"exports/{persona_id}/sft_{int(time.time())}.jsonl"
        
        exported_count = 0
        with open(local_file, 'w') as f:
            for chat in chats:
                user_msg = chat.get('user_message', '')
                ai_reply = chat.get('llm_reply', '')
                msg_id = chat.get('message_id', '')
                
                chat_vad = chat.get('vad_snapshot', persona_vad)
                chat_vad = {k: float(v) for k, v in chat_vad.items()}
                chat_traits = chat.get('traits_snapshot', [])
                
                turn_sys_prompt = sys_prompt
                if chat_traits:
                    turn_sys_prompt += f"\n\nActive Traits: {', '.join([t['name'] for t in chat_traits])}"
                
                cluster = research_utils.assign_query_cluster(user_msg)
                
                raw_influence = msg_influence_map.get(msg_id, {})
                turn_influence = {k: float(v) for k, v in raw_influence.items()}
                
                avg_nli = sum(turn_influence.values()) / len(turn_influence) if turn_influence else 1.0
                quality = research_utils.compute_quality_score(ai_reply, avg_nli)
                
                if quality < quality_threshold:
                    continue
                    
                record = research_utils.build_sft_record(
                    sys_prompt=turn_sys_prompt, user_msg=user_msg, ai_reply=ai_reply,
                    quality_score=quality, cluster_name=cluster, vad_params=chat_vad,
                    active_traits=chat_traits, trait_influence_scores=turn_influence
                )
                f.write(json.dumps(record) + "\n")
                exported_count += 1
                
        if exported_count == 0:
            return {"statusCode": 404, "body": json.dumps({"error": f"No records met the quality threshold of {quality_threshold}."})}
        
        s3_client.upload_file(local_file, ASSETS_BUCKET, s3_key) # type: ignore
        
        url = s3_client.generate_presigned_url(
            'get_object',
            Params={'Bucket': ASSETS_BUCKET, 'Key': s3_key},
            ExpiresIn=3600
        )
        
        return {
            "statusCode": 200,
            "body": json.dumps({
                "message": f"Successfully exported {len(chats)} conversational records.",
                "download_url": url,
                "record_count": exported_count
            })
        }
    except Exception as e:
        return {"statusCode": 500, "body": json.dumps({"error": str(e)})}