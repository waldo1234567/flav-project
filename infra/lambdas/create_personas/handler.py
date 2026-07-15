import json, os, time, boto3
import llm_client

dynamodb = boto3.resource('dynamodb')
PERSONAS_TABLE = os.environ.get('PERSONAS_TABLE')
TRAIT_POOL_TABLE = os.environ.get('TRAIT_POOL_TABLE')
PERSONA_TRAITS_TABLE = os.environ.get('PERSONA_TRAITS_TABLE')
GEMINI_SECRET_ARN = os.environ.get('GEMINI_SECRET_ARN')

def lambda_handler(event, context):
    try:
        body = json.loads(event.get('body', '{}'))
        persona_id = body.get('persona_id')
        sys_prompt = body.get('system_prompt', 'You are a helpful AI.')
        requested_traits = body.get('traits', [])
        auto_init = body.get('auto_init', False)
        
        if not persona_id:
            return {"statusCode": 400, "body": '{"error": "persona_id required"}'}
        
        dynamodb.Table(PERSONAS_TABLE).put_item(Item={ # type: ignore
            'persona_id': persona_id,
            'system_prompt': sys_prompt,
            'created_at': str(int(time.time()))
        })
        
        pool_res = dynamodb.Table(TRAIT_POOL_TABLE).scan() # type: ignore
        valid_pool_names = [str(t['trait_name']) for t in pool_res.get('Items', []) if 'trait_name' in t]
        
        assigned_traits = []
        
        if auto_init and not requested_traits:
            prompt = (
                f"Analyze this AI persona prompt: '{sys_prompt}'.\n"
                f"Select exactly 2 traits from this valid list that best match the personality: {', '.join(valid_pool_names)}.\n"
                "Return ONLY the exact trait names separated by a comma, nothing else."
            )
            
            try:
                llm_reply = llm_client.generate_completion(prompt, sys_prompt, GEMINI_SECRET_ARN)
                requested_traits = [t.strip() for t in llm_reply.split(',')]
            except Exception as e:
                print(f"Auto-init LLM failed: {e}")
        
        if requested_traits:
            with dynamodb.Table(PERSONA_TRAITS_TABLE).batch_writer() as batch: # type: ignore
                for t_name  in requested_traits:
                    matched_names = next((v for v in valid_pool_names if v.lower() == t_name.lower()), None)
                    
                    if matched_names:
                        batch.put_item(Item = {'persona_id': persona_id, 'trait_name' : matched_names})
                        assigned_traits.append(matched_names)
                        
        msg = f"Persona '{persona_id}' created."
        if assigned_traits:
            msg += f" Seed traits attached: {', '.join(assigned_traits)}"
        elif auto_init:
            msg += " (Auto-init found no matching traits)."
        elif requested_traits:
            msg += " (Warning: Provided traits did not match the global pool)."

        return {"statusCode": 201, "body": json.dumps({"message": msg})}
    except Exception as e: 
        return {"statusCode": 500, "body": json.dumps({"error": str(e)})}