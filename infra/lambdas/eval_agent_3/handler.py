import os, json
import llm_client

GEMINI_SECRET_ARN = os.environ.get('GEMINI_SECRET_ARN')

def lambda_handler(event, context):
    try:
        parallel_results = event.get('parallel_results', [])
        persona_id = event.get('persona_id')
        
        if not persona_id:
            raise ValueError("persona_id is missing from state")
        
        metrics = {}
        quality_analysis = ""
        
        for res in parallel_results:
            if 'avg_latency_ms' in res:
                metrics = res
            if 'quality_analysis' in res:
                quality_analysis = res['quality_analysis']
        
        prompt = (
            "You are an AI Psychologist evaluating an AI persona.\n"
            f"Metrics over the past week: Average Latency {metrics.get('avg_latency_ms')}ms, Total Tokens {metrics.get('total_tokens_period')}.\n"
            f"Behavioral Quality Analysis: {quality_analysis}\n\n"
            "Write a brief, 1st-person 'Self-Reflection' journal entry from the perspective of the AI persona summarizing what it learned about its interactions. Keep it under 3 sentences."
        )
        
        self_reflection = llm_client.generate_completion(prompt, "Generate self reflection", GEMINI_SECRET_ARN)
        
        return {
            "persona_id" : persona_id,
            "self_reflection" : self_reflection
        }
    
    except Exception as e:
        print(f"Agent 3 Error: {e}")
        raise e
