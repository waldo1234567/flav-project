import json, os, boto3, faiss
import faiss_utils
from botocore.exceptions import ClientError


s3_client = boto3.client('s3')
ASSETS_BUCKET = os.environ.get('ASSETS_BUCKET')

def lambda_handler(event, context):
    
    for record in event['Records']:
        payload = json.loads(record['body'])
        persona_id = payload['persona_id']
        text_to_embed = payload['text']
        
        print(f"Processing embedding for persona_id: {persona_id}")
        
        vector = faiss_utils.get_embedding(text_to_embed)
        dim = vector.shape[1]
        
        faiss_key, json_key = f"{persona_id}/memory.faiss", f"{persona_id}/memory.json"
        local_faiss, local_json = f"/tmp/{persona_id}_memory.faiss", f"/tmp/{persona_id}_memory.json"
        memory_payloads = []
        
        try:
            s3_client.download_file(ASSETS_BUCKET, faiss_key, local_faiss) # type: ignore
            s3_client.download_file(ASSETS_BUCKET, json_key, local_json) # type: ignore
            index = faiss.read_index(local_faiss)
            print("Loaded existing FAISS index")
            
            with open(local_json, 'r') as f:
                memory_payloads = json.load(f)
            if index.d != dim:
                print(f"Dimension mismatch! Index is {index.d}, Vector is {dim}. Overwriting index.")
                index = faiss.IndexFlatL2(dim)
            
        except ClientError as e:
            error_code = e.response.get('Error', {}).get('Code')
            if error_code == '404':
                print("No existing index found. Creating new FAISS index.")
                index = faiss.IndexFlatL2(dim)
            else:
                raise e
            
        index.add(vector) # type: ignore
        faiss.write_index(index, local_faiss)
        
        memory_payloads.append(text_to_embed)
        with open(local_json, 'w') as f:
            json.dump(memory_payloads, f)
        
        s3_client.upload_file(local_faiss, ASSETS_BUCKET, faiss_key) # type: ignore
        s3_client.upload_file(local_json, ASSETS_BUCKET, json_key) # type: ignore
        print(f"Successfully updated memory for {persona_id}")
    
    return {"statusCode": 200, "body": "Success"}


        