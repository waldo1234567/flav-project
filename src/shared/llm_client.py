import json
import urllib.request
import boto3

sm_client = boto3.client('secretsmanager')
_GEMINI_API_KEY = None

def get_api_key(secret_arn):
    global _GEMINI_API_KEY
    if not _GEMINI_API_KEY:
        _GEMINI_API_KEY = sm_client.get_secret_value(SecretId=secret_arn)['SecretString'].strip()
    
    return _GEMINI_API_KEY


def get_gemini_embedding(text, secret_arn):
    api_key = get_api_key(secret_arn)
    model_name = "gemini-embedding-001"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:embedContent?key={api_key}"
    headers = {"Content-Type": "application/json"}
    payload = {
        "model": f"models/{model_name}",
        "content": {
            "parts": [{"text": text}]
        }
    }
    
    req = urllib.request.Request(url, data=json.dumps(payload).encode('utf-8'), headers=headers, method='POST')
    with urllib.request.urlopen(req) as response:
        res_body = json.loads(response.read().decode('utf-8'))
        return res_body['embedding']['values']
    

def generate_chat(base_system_prompt, context_text, user_message, secret_arn):
    api_key = get_api_key(secret_arn)
    model_name = "gemini-3.5-flash"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
    sys_prompt = f"{base_system_prompt}\n\nUse this retrieved memory of past conversations to inform your response. If empty, act normally.\n\nMemory:\n{context_text}. Keep your response short to moderate , use longer response ONLY when neccessary."
    
    payload = {
        "system_instruction":  {
            "parts": [{"text": sys_prompt}]
        },
        "contents": [{"role" : "user", "parts" : [{"text": user_message}]}]
    }
    
    req = urllib.request.Request(url, data=json.dumps(payload).encode('utf-8'), headers={'Content-Type': 'application/json'}, method='POST')
    with urllib.request.urlopen(req) as res:
        data = json.loads(res.read().decode('utf-8'))
        reply = data['candidates'][0]['content']['parts'][0]['text']
        tokens = data.get('usageMetadata', {}).get('totalTokenCount', 0)
        return reply, tokens
    
def generate_completion(system_prompt, user_message, secret_arn):
    api_key = get_api_key(secret_arn)
    
    model_name = "gemini-3.5-flash"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
    
    payload = {
        "system_instruction":  {
            "parts" : [{"text" : system_prompt}]
        },
        "contents": [{"role": "user", "parts": [{"text": user_message}]}]
    }
    
    req = urllib.request.Request(url, data=json.dumps(payload).encode('utf-8'), headers={'Content-Type': 'application/json'}, method='POST')
    with urllib.request.urlopen(req) as res:
        data = json.loads(res.read().decode('utf-8'))
        return data['candidates'][0]['content']['parts'][0]['text']