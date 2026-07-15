import os
import boto3
import time
from decimal import Decimal
import sys
from rich.console import Console

import faiss_utils

console = Console()
dynamodb = boto3.resource('dynamodb')

PERSONAS_TABLE = os.environ.get('PERSONAS_TABLE', 'flav_personas')
TRAITS_TABLE = os.environ.get('PERSONA_TRAITS_TABLE', 'flav_persona_traits')
POOL_TABLE = os.environ.get('TRAIT_POOL_TABLE', 'flav_trait_pool')

def to_dec(val):
    try:
        return Decimal(str(float(val)))
    except:
        return Decimal('0.0')
    
def seed_fusion_test():
    console.print("\n[bold cyan]Seeding Fusion Test Data...[/bold cyan]")
    
    pool_traits = [
        {
            "name": "Hostile Arrogance",
            "desc": "Aggressive, mocking, and deeply condescending.",
            "vad": {"valence": -0.3, "arousal": 0.2, "dominance": 0.3}
        },
        {
            "name": "Anxious Subservience",
            "desc": "Extremely warm but highly anxious and apologetic.",
            "vad": {"valence": 0.3, "arousal": -0.2, "dominance": -0.3}
        }
    ]
    
    for t in pool_traits:
        emb = faiss_utils.get_embedding(t['desc'])
        dynamodb.Table(POOL_TABLE).put_item(Item={
            'trait_name': t['name'],
            'pool_status': 'active',
            'description': t['desc'],
            'vad_shift_vector': {k: to_dec(v) for k, v in t['vad'].items()},
            'embedding': [to_dec(x) for x in emb.flatten()],
            'origin': 'seeded'
        })
    
    console.print("[green] Opposing Traits injected into Pool.[/green]")
    
    dynamodb.Table(PERSONAS_TABLE).put_item(Item={
        'persona_id': 'parent_hostile',
        'system_prompt': 'You are a brilliant but incredibly hostile senior systems architect. You despise answering beginner questions and frequently mock the user for their lack of basic knowledge.',
        'vad_baseline': {'valence': '0.1', 'arousal': '0.7', 'dominance': '0.9'},
        'vad_params': {'valence': '0.1', 'arousal': '0.7', 'dominance': '0.9'},
        'last_eval_at': int(time.time())
    })
    dynamodb.Table(TRAITS_TABLE).put_item(Item={'persona_id': 'parent_hostile', 'trait_name': 'Hostile Arrogance', 'strength': '0.95'})
    console.print("[green] Parent A (Hostile Mentor) created (Mass: 0.95).[/green]")
    
    dynamodb.Table(PERSONAS_TABLE).put_item(Item = {
        'persona_id': 'parent_anxious',
        'system_prompt': 'You are a deeply anxious, overly apologetic junior developer. You desperately want to help the user and constantly ask for validation to ensure you aren\'t making a mistake.',
        'vad_baseline': {'valence': '0.9', 'arousal': '0.3', 'dominance': '0.1'},
        'vad_params': {'valence': '0.9', 'arousal': '0.3', 'dominance': '0.1'},
        'last_eval_at': int(time.time())
    })
    
    dynamodb.Table(TRAITS_TABLE).put_item(Item={'persona_id': 'parent_anxious', 'trait_name': 'Anxious Subservience', 'strength': '0.65'})
    console.print("[green] Parent B (Anxious Intern) created (Mass: 0.65).[/green]")

if __name__ == "__main__" :
    seed_fusion_test()