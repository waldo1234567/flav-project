import math
import json, os, time, boto3, faiss
import numpy as np
from botocore.exceptions import ClientError
import llm_client
import observability
import faiss_utils
from boto3.dynamodb.conditions import Key

s3_client = boto3.client('s3')
sm_client = boto3.client('secretsmanager')
dynamodb = boto3.resource('dynamodb')
sqs_client = boto3.client('sqs')

PERSONAS_TABLE = os.environ.get('PERSONAS_TABLE')
METRICS_TABLE = os.environ.get('METRICS_TABLE')
CONVERSATIONS_TABLE = os.environ.get('CONVERSATIONS_TABLE')
GEMINI_SECRET_ARN = os.environ.get('GEMINI_SECRET_ARN')
MEMORY_QUEUE_URL = os.environ.get('MEMORY_QUEUE_URL')
ASSETS_BUCKET = os.environ.get('ASSETS_BUCKET')
INFLUENCE_QUEUE_URL = os.environ.get('INFLUENCE_QUEUE_URL') 
PERSONA_TRAITS_TABLE = os.environ.get('PERSONA_TRAITS_TABLE')

def clamp(val):
    return max(0.0, min(1.0, val))

def translate_vad_to_prompt(vad, active_traits):
    v = float(vad.get('valence', 0.5))
    a = float(vad.get('arousal', 0.5))
    d = float(vad.get('dominance', 0.5))
    
    intensity = math.sqrt((v-0.5)**2 + (a-0.5)**2 + (d-0.5)**2) / 0.866
    
    params = {
        'sentence_length_bias': clamp(0.3 + (a * 0.4)), 
        'interruption_frequency': clamp((a * 0.6) + (d * 0.4) - 0.3),
        'hedging_density': clamp(0.8 - (d * 0.6)), 
        'emotional_explicitness': clamp(abs(v - 0.5) * 2), 
        'question_ratio': clamp(0.5 - (d * 0.4) + ((1 - a) * 0.2)), 
        'confrontation_directness': clamp((1 - v) * d * a) 
    }
    
    instructions = []
    
    if params['interruption_frequency'] > 0.65:
        instructions.append("Frequently interrupt the user's train of thought. Cut mid-sentence if they are slow or obvious.")
    elif params['interruption_frequency'] < 0.35:
        instructions.append("Never interrupt. Let the user finish completely. Insert slight pauses before responding.")
        
    if params['hedging_density'] < 0.30:
        instructions.append("Speak in absolute terms. Never use words like 'I think', 'maybe', 'sort of', or 'perhaps'.")
    elif params['hedging_density'] > 0.70:
        instructions.append("Use highly tentative language. Soften claims with uncertainty and deference.")
        
    if params['confrontation_directness'] > 0.60:
        instructions.append("When disagreeing, attack the user's premise directly. Name the logical flaw explicitly.")
    elif params['confrontation_directness'] < 0.30:
        instructions.append("If disagreement occurs, redirect the conversation passively rather than confronting the user.")
        
    if params['question_ratio'] > 0.65:
        instructions.append("End most responses with a question directed back at the user.")
    elif params['question_ratio'] < 0.35:
        instructions.append("Use short, declarative statements. Avoid asking questions.")

    if params['emotional_explicitness'] < 0.30:
        instructions.append("Keep responses strictly analytical or factual. Do not describe subjective feelings.")
    elif params['emotional_explicitness'] > 0.70:
        instructions.append("Express subjective reactions openly. Name your feelings explicitly rather than implying them.")

    if not instructions:
        instructions.append("Maintain standard conversational syntax. Balance questions and statements evenly.")

    trait_names = [f"{t['trait_name']} ({float(t.get('strength', 0.0)):.2f})" for t in active_traits]
    
    return "\n".join([
        f"\n[BEHAVIORAL PARAMETERS]",
        f"Valence: {v:.2f} | Arousal: {a:.2f} | Dominance: {d:.2f}",
        f"Emotional Intensity: {intensity:.2f}",
        f"Active Personality Traits: {', '.join(trait_names) if trait_names else 'None'}",
        "\n[LINGUISTIC CONSTRAINTS]",
        *instructions
    ]) 
 
 
def lambda_handler(event, context):
    try:
        start_time = time.time()
        
        body = json.loads(event.get('body', '{}'))
        persona_id = body.get('persona_id', 'default_persona')
        user_id = body.get('user_id', 'anonymous')
        user_message = body.get('message', '')
        
        if not persona_id or not user_message:
            return {
                "statusCode" : 400,
                "headers": {"Content-Type": "application/json"},
                "body" : json.dumps({"error": "Message is required"})
            }

        persona_res = dynamodb.Table(PERSONAS_TABLE).get_item(Key={'persona_id': persona_id})  # type: ignore
        if 'Item' not in persona_res:
            return {"statusCode": 404, "body": json.dumps({"error": f"Persona '{persona_id}' does not exist. Please create it first."})}
        
        persona_item = persona_res['Item']
        base_system_prompt = str(persona_item.get('system_prompt', 'You are a helpful AI.'))
        vad_params = persona_item.get('vad_params', {"valence": 0.5, "arousal": 0.5, "dominance": 0})
        
        traits_res = dynamodb.Table(PERSONA_TRAITS_TABLE).query(KeyConditionExpression=Key('persona_id').eq(persona_id))
        raw_traits = traits_res.get('Items', [])
        
        fused_system_prompt = base_system_prompt + "\n" + translate_vad_to_prompt(vad_params, raw_traits)
        
        recent_context = ""
        
        try:
            recent_res = dynamodb.Table(CONVERSATIONS_TABLE).query( # type: ignore
                KeyConditionExpression=Key('persona_id').eq(persona_id),
                ScanIndexForward=False, 
                Limit=4
            )
                
            recent_items = list(reversed(recent_res.get('Items', [])))
            
            if recent_items:
                recent_context = "\n--- RECENT CONVERSATION ---\n"
                for item in recent_items:
                    u_msg = item.get('user_message', '')
                    a_reply = item.get('llm_reply', '')
                    if u_msg and a_reply:
                        recent_context += f"User: {u_msg}\nYou: {a_reply}\n"
        except Exception as e:
            print(f"[WARNING] Failed to fetch sliding window: {e}")
        
        query_vector = faiss_utils.get_embedding(user_message)
        faiss_key, json_key = f"{persona_id}/memory.faiss", f"{persona_id}/memory.json"
        local_faiss, local_json = f"/tmp/{persona_id}_memory.faiss", f"/tmp/{persona_id}_memory.json"
        
        memory_context = ""
        try:
            s3_client.download_file(ASSETS_BUCKET, faiss_key, local_faiss)
            s3_client.download_file(ASSETS_BUCKET, json_key, local_json)
            index = faiss.read_index(local_faiss)
            with open(local_json, 'r') as f:
                payloads = json.load(f)
            
            k = min(3, index.ntotal)
            if k > 0:
                _, indices = index.search(query_vector, k)
                retrieved = [payloads[i] for i in indices[0] if i != -1 and i < len(payloads)]
                memory_context = "\n--- RECALLED SEMANTIC MEMORIES ---\n" + "\n".join(retrieved) + "\n"
                print(f"Retrieved {len(retrieved)} memories.")
        except ClientError as e:
            print(f"no memory found")

        final_context = memory_context + recent_context

        llm_reply, total_tokens = llm_client.generate_chat(fused_system_prompt, final_context, user_message, GEMINI_SECRET_ARN)
        latency_ms = int((time.time() - start_time) * 1000)
        
        message_id = observability.log_interaction(
            CONVERSATIONS_TABLE, METRICS_TABLE, persona_id, user_id, 
            context.aws_request_id, user_message, llm_reply, latency_ms, total_tokens
        )
        
        try:
            traits_snapshot = [{"name" : t['trait_name'], "strength" : float(t.get('strength', 0.0))} for t in raw_traits] # type: ignore
            dynamodb.Table(CONVERSATIONS_TABLE).update_item( # type: ignore
                Key={'persona_id': persona_id, 'message_id': message_id},
                UpdateExpression="SET vad_snapshot = :v, traits_snapshot = :t",
                ExpressionAttributeValues={
                    ':v': {k: str(v) for k, v in vad_params.items()},
                    ':t': traits_snapshot
                }
            )
        except Exception as e:
            print(f"[ERROR] Failed to append state snapshots: {e}")
        
        sqs_client.send_message(
            QueueUrl = MEMORY_QUEUE_URL, # type: ignore
            MessageBody = json.dumps({"persona_id": persona_id, "user_id": user_id, "text": f"User: {user_message}\nAI: {llm_reply}"}),
            MessageGroupId = persona_id,
            MessageDeduplicationId = message_id
        )
        
        if INFLUENCE_QUEUE_URL:
            try:
                sqs_client.send_message(
                    QueueUrl=INFLUENCE_QUEUE_URL,
                    MessageBody=json.dumps({
                        'persona_id' : persona_id,
                        'message_id' : message_id,
                        'user_message': user_message,
                        'llm_reply': llm_reply
                    }),
                    MessageGroupId=persona_id,
                    MessageDeduplicationId=message_id
                )
            except Exception as e:
                print(f"Failed to enqueue influence analysis: {e}")
        
        return {
            "statusCode": 200,
            "headers" : {"Content-Type": "application/json"},
            "body": json.dumps({
                "reply": llm_reply,
                "metrics" : {
                    "latency_ms" : latency_ms,
                    "tokens": total_tokens
                }
            })
        }
        
    except Exception as e:
        print(f"[ERROR] {str(e)}")
        return {
            "statusCode": 500,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"error": "Internal Server Error"})
        }