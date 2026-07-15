import os,boto3
from boto3.dynamodb.conditions import Key
import llm_client

dynamodb = boto3.resource('dynamodb')
CONVERSATIONS_TABLE = os.environ.get('CONVERSATIONS_TABLE')
PERSONAS_TABLE = os.environ.get('PERSONAS_TABLE')
GEMINI_SECRET_ARN = os.environ.get('GEMINI_SECRET_ARN')

EVAL_PROMPT = """
Analyze the following AI conversation transcript. 
1. Evaluate if the AI successfully adhered to its assigned persona prompt.
2. Identify any conversational weaknesses or repetitive loops.
Provide a concise, 3-sentence summary of the conversation quality.
"""

def lambda_handler(event, context):
    persona_id = event.get('persona_id')
    if not persona_id: raise ValueError("persona_id missing from state")
    
    p_res = dynamodb.Table(PERSONAS_TABLE).get_item(Key={'persona_id': persona_id}) # type: ignore
    sys_prompt = p_res.get('Item', {}).get('system_prompt', '')
    
    conv_res = dynamodb.Table(CONVERSATIONS_TABLE).query(KeyConditionExpression=Key('persona_id').eq(persona_id)) # type: ignore
    chats = conv_res.get('Items', [])
    chats.sort(key=lambda x : int(x.get('timestamp', 0))) # type: ignore
    recent_chats = chats[-20:] 
    
    transcript = f"System Prompt: {sys_prompt}\n\n"
    for c in recent_chats: transcript += f"User: {c.get('user_message')}\nAI: {c.get('llm_reply')}\n\n"
    
    analysis = llm_client.generate_completion(EVAL_PROMPT, transcript,GEMINI_SECRET_ARN) 
    
    return {
        "persona_id" : persona_id,
        "quality_analysis" : analysis
    }  
