import json, os, boto3, faiss
import faiss_utils
from botocore.exceptions import ClientError

s3_client = boto3.client('s3')
ASSETS_BUCKET = os.environ.get('ASSETS_BUCKET')

def lambda_handler(event, context): 
    try:
        persona_id = event.get('persona_id')
        self_reflection = event.get('self_reflection')

        if not self_reflection:
            raise ValueError("self_reflection missing from state")
        
        text_to_embed = f"[SELF-REFLECTION LOG]: {self_reflection}"
        
        vector = faiss_utils.get_embedding(text_to_embed)
        dim = vector.shape[1]
        
        faiss_key, json_key = f"{persona_id}/memory.faiss", f"{persona_id}/memory.json"
        local_faiss, local_json = f"/tmp/{persona_id}_memory.faiss", f"/tmp/{persona_id}_memory.json"
        memory_payloads = []
        
        try:
            s3_client.download_file(ASSETS_BUCKET, faiss_key, local_faiss) # type: ignore
            s3_client.download_file(ASSETS_BUCKET, json_key, local_json) # type: ignore
            index = faiss.read_index(local_faiss)
            with open(local_json, 'r') as f: memory_payloads = json.load(f)
            if index.d != dim: index, memory_payloads = faiss.IndexFlatL2(dim), []
        except ClientError:
            index = faiss.IndexFlatL2(dim)

        index.add(vector) # type: ignore
        faiss.write_index(index, local_faiss)
        
        memory_payloads.append(text_to_embed)
        with open(local_json, 'w') as f: json.dump(memory_payloads, f)
        
        s3_client.upload_file(local_faiss, ASSETS_BUCKET, faiss_key) # type: ignore
        s3_client.upload_file(local_json, ASSETS_BUCKET, json_key) # type: ignore
        
        return {
            "persona_id": persona_id,
            "self_reflection_embedded": True
        }
    
    except Exception as e:
        print(f"Agent 4 Error: {e}")
        raise e