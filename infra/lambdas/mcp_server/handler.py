import math
import os
import json
import boto3
import faiss
from botocore.exceptions import ClientError
from fastapi import FastAPI, Request
from mcp.server import Server
from mcp.server.sse import SseServerTransport
import mcp.types as types
from boto3.dynamodb.conditions import Key
import llm_client
import faiss_utils

app = FastAPI()
flav_mcp = Server("flav-personality-engine")

dynamodb = boto3.resource('dynamodb')
s3_client = boto3.client('s3')

PERSONAS_TABLE = os.environ.get('PERSONAS_TABLE')
PERSONA_TRAITS_TABLE = os.environ.get('PERSONA_TRAITS_TABLE')
ASSETS_BUCKET = os.environ.get('ASSETS_BUCKET')
GEMINI_SECRET_ARN = os.environ.get('GEMINI_SECRET_ARN')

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
 
 


@flav_mcp.list_prompts()
async def handle_list_prompt() -> list[types.Prompt]:
    return [ 
        types.Prompt(
            name="load_persona",
            description="Injects a mathematically governed FLAV persona and its memories into the chat.",
            arguments=[
                types.PromptArgument(name="persona_id", description="The ID of the persona", required=True),
                types.PromptArgument(name="user_id", description="The User ID for memory retrieval", required=True),
                types.PromptArgument(name="current_topic", description="What the user is asking about (to trigger FAISS memory)", required=False)
            ]
        )
    ]
    
@flav_mcp.get_prompt()
async def handle_get_prompt(name: str, arguments: dict[str, str] | None) -> types.GetPromptResult:
    if name != "load_persona":
        raise ValueError(f"Unknown prompt: {name}")
    
    persona_id = arguments.get("persona_id") # type: ignore
    user_id = arguments.get("user_id") # type: ignore
    current_topic = arguments.get("current_topic", "") # type: ignore
    
    persona_res = dynamodb.Table(PERSONAS_TABLE).get_item(Key={'persona_id': persona_id}) # type: ignore
    if 'Item' not in persona_res:
        raise ValueError(f"Persona '{persona_id}' not found in database.")
    
    persona_item = persona_res['Item']
    base_prompt = persona_item.get('system_prompt', 'You are a helpful AI.')
    vad_params = persona_item.get('vad_params', {"valence": 0.5, "arousal": 0.5, "dominance": 0})
    
    # 2. Fetch Active Traits
    traits_res = dynamodb.Table(PERSONA_TRAITS_TABLE).query( # type: ignore
        KeyConditionExpression=Key('persona_id').eq(persona_id)
    )
    
    raw_traits = traits_res.get('Items', [])
    
    behavioral_prompt = translate_vad_to_prompt(vad_params, raw_traits)
    
    memory_context = ""
    if current_topic:
        try:
            # Use your existing DeBERTa/MiniLM setup to embed the topic
            query_vector = faiss_utils.get_embedding(current_topic)
            faiss_key, json_key = f"{persona_id}/memory.faiss", f"{persona_id}/memory.json"
            local_faiss, local_json = f"/tmp/{persona_id}_memory.faiss", f"/tmp/{persona_id}_memory.json"
            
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
                
        except ClientError:
            pass # No memory index exists yet for this persona
        except Exception as e:
            print(f"[ERROR] Memory retrieval failed: {str(e)}")
        
    compiled_system_prompt = f"{base_prompt}\n{behavioral_prompt}\n{memory_context}"

    return types.GetPromptResult(
        description=f"FLAV Persona: {persona_id}",
        messages=[
            types.PromptMessage(
                role="user", 
                content=types.TextContent(
                    type="text",
                    text=f"Please adopt the following persona instructions and memories for the remainder of this conversation:\n\n{compiled_system_prompt}"
                )
            )
        ]
    )
    

sse_transport = SseServerTransport("/messages")

@app.get("/sse")
async def sse_endpoint(request: Request):
    async with sse_transport.connect_sse(request.scope, request.receive, request._send) as streams:
        await flav_mcp.run(streams[0], streams[1], flav_mcp.create_initialization_options())

@app.post("/messages")
async def messages_endpoint(request: Request):
    await sse_transport.handle_post_message(request.scope, request.receive, request._send)
    
    