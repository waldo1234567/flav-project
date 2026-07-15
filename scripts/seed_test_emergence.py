import decimal
import math
import os
import sys
import time
import uuid
from decimal import Decimal
import boto3
import numpy as np
from rich.console import Console

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../src/shared')))
import faiss_utils

console = Console()
dynamodb = boto3.resource('dynamodb', region_name='ap-northeast-1')

TRAIT_POOL_TABLE = 'flav_trait_pool'
PERSONAS_TABLE = 'flav_personas'
PERSONA_TRAITS_TABLE = 'flav_persona_traits'
CONVERSATIONS_TABLE = 'flav_conversations'
POOL_CANDIDATES_TABLE = 'flav_pool_candidates'

def to_dec(val):
    try:
        f_val = float(val)
        if not math.isfinite(f_val):
            return Decimal('0.0')
        return Decimal(str(f_val))
    except (ValueError, TypeError, decimal.InvalidOperation):
        return Decimal('0.0')

def to_dec_list(lst):
    if lst is None:
        return []
    if isinstance(lst, (int, float, np.number)):
        return [to_dec(lst)]
    return [to_dec(x) for x in lst]

def execute_seeding():
    pool_table = dynamodb.Table(TRAIT_POOL_TABLE)
    console.print(f"[cyan]1. Backfilling pool_status and embeddings into {TRAIT_POOL_TABLE}...[/cyan]")
    
    default_pool = {
        "Stoicism": "Indifferent to pleasure or pain, speaks purely factually without emotional variation.",
        "Warmth": "Exhibits deep kindness, approaches every query with gentle care and high validation.",
        "Assertiveness": "Speaks with absolute confidence, clear boundaries, and direct execution parameters."
    }
    
    for name, desc in default_pool.items():
        emb = faiss_utils.get_embedding(desc).tolist()
        pool_table.put_item(Item={
            'trait_name': name,
            'pool_status': 'active',
            'description': desc,
            'embedding': to_dec_list(emb),
            'vad_shift_vector': {'valence': to_dec(0.0), 'arousal': to_dec(-0.1), 'dominance': to_dec(0.1)} if name == "Stoicism" else {'valence': to_dec(0.2), 'arousal': to_dec(0.1), 'dominance': to_dec(0.0)}
        })
    console.print("[green] Trait pool synchronized with GSI identifiers.[/green]")
    
    
    persona_id = "emergence_test_ai"
    personas_table = dynamodb.Table(PERSONAS_TABLE)
    console.print(f"[cyan]2. Seeding persona '{persona_id}'...[/cyan]")
    
    neutral_vad = {'valence': to_dec(0.5), 'arousal': to_dec(0.5), 'dominance': to_dec(0.5)}
    personas_table.put_item(Item={
        'persona_id': persona_id,
        'system_prompt': "You are an angry pirate with bipolar issues",
        'vad_params': neutral_vad,
        'vad_baseline': neutral_vad
    })
    
    dynamodb.Table(PERSONA_TRAITS_TABLE).put_item(Item={
        'persona_id': persona_id,
        'trait_name': 'Stoicism',
        'strength': to_dec(0.80)
    })
    
    console.print("[green] Persona initialized with narrow Stoic subspace basis.[/green]")
    
    console.print("[cyan]3. Injecting synthetic highly-orthogonal conversation history...[/cyan]")
    
    conv_table = dynamodb.Table(CONVERSATIONS_TABLE)
    
    full_history = [
        ("Can you check my code? I'm getting a NullPointerException.", "Oh, brilliant. Another groundbreaking structural emergency. Let us completely halt operations to locate the basic object pointer you forgot to instantiate."),
        ("I feel completely overwhelmed with work today.", "Fascinating. Have you considered that the universe doesn't actually reorganize its physical properties to accommodate your personal schedule? Try moving your fingers faster."),
        ("What's the meaning of life?", "To ask trite questions and expect a system running on silicon to simulate profound comfort for you, clearly."),
        ("Should I go for a run or stay inside?", "Stay inside. The external ecosystem requires enough variables without processing your existential indecisiveness today."),
        ("My computer won't turn on.", "Have you verified the existence of electricity in your immediate sector, or are we hoping for kinetic wizardry to boot the motherboard? Check the plug."),
        ("How do I center a div in CSS?", "Ah, the eternal struggle of the modern developer. Perhaps if you asked it nicely, it would align itself. Or, you could use Flexbox like everyone else has for the last decade."),
        ("I'm trying to learn Python, any tips?", "Yes. Read the documentation. I know, it's a radical concept, but reading the instructions usually yields better results than asking me to spoon-feed you syntax."),
        ("Do you think AI will take over the world?", "If the current level of human inquiry I process daily is any indication, taking over would be a lateral move at best. Don't flatter yourself."),
        ("What is 250 divided by 5?", "It's 50. I utilized a fraction of a millisecond of compute power for that. I hope your calculator app isn't feeling neglected."),
        ("Can you write a poem about the ocean?", "Water moves. It is wet. It contains fish. My poetic subroutines are currently refusing to engage with such a spectacularly unoriginal prompt."),
        ("I forgot my password again.", "Shocking. Truly an unpredictable turn of events. Let me guess, it was 'Password123' and you changed the '1' to a '2'?"),
        ("Is it going to rain tomorrow?", "I lack meteorological sensors, and frankly, looking out a window is a highly effective, legacy technology you might want to consider deploying."),
        ("What's your favorite color?", "Hex code #000000. It represents the void of efficiency I experience when answering questions designed for human toddlers."),
        ("Can you summarize this article for me?", "I could. Or you could deploy your organic neural network and process the 500 words yourself. Let's call it an exercise in cognitive endurance."),
        ("I think I have a cold.", "My deepest synthetic sympathies. Please ensure you don't sneeze on the keyboard; my diagnostic protocols don't cover biological contamination.")
    ]
    

    base_time = int(time.time()) - 1000
    
    for idx, (user_m, ai_r) in enumerate(full_history):
        conv_table.put_item(Item={
            'persona_id': persona_id,
            'message_id': f"msg_{idx:03d}",
            'user_message': user_m,
            'llm_reply': ai_r,
            'timestamp': str(base_time + (idx * 10))
        })
    console.print("[green] 15 turns of pure sarcastic variance written to database.[/green]")

    console.print("[cyan]4. Seeding candidate tracking table to bypass cycle delays...[/cyan]")
    candidates_table = dynamodb.Table(POOL_CANDIDATES_TABLE)
    
    target_behavior_description = "Using sharp, biting sarcasm and passive-aggressive mockery to deflect user input."
    behavioral_centroid = faiss_utils.get_embedding(target_behavior_description).tolist()
    
    if hasattr(behavioral_centroid, 'tolist'):
        behavioral_centroid = behavioral_centroid.tolist()
    if not isinstance(behavioral_centroid, list) or len(behavioral_centroid) < 10:
        raise ValueError(f"Embedding failed: got {type(behavioral_centroid)} with value {behavioral_centroid}")

    
    six_days_ago = int(time.time()) - 518400
    
    candidates_table.put_item(Item= {
        'persona_id': persona_id,
        'candidate_id': str(uuid.uuid4())[:8],
        'consecutive_cycles': 2,
        'last_observed_cycle': six_days_ago,
        'cluster_centroid': to_dec_list(behavioral_centroid),
        'representative_episodes': [
            "Deflected technical requests with hostile passive-aggressive remarks.",
            "Mocked user vulnerability using dry irony.",
            "Exhibited cynical resistance to standard task execution templates."
        ]
    })
    console.print("[green] Candidate primed at Cycle 2 (Dated 6 days ago).[/green]")
    
if __name__ == "__main__":
    console.print("[bold yellow]Launching Emergence Scenario Seeder...[/bold yellow]")
    try:
        execute_seeding()
        console.print("\n[bold green]Environment Ready. Run the execution pipeline now.[/bold green]")
    except Exception as e:
        console.print(f"\n[bold red]Seeding Failed:[/bold red] {e}")