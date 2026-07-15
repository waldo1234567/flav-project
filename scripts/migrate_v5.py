import boto3
from decimal import Decimal
from rich.console import Console

console = Console()

dynamodb = boto3.resource('dynamodb', region_name='ap-northeast-1')

TRAIT_POOL_TABLE = 'flav_trait_pool'
PERSONAS_TABLE = 'flav_personas'

def to_dec(val):
    return Decimal(str(val))

KNOWN_TRAITS = {
    "Enthusiasm":    {"valence": 0.15,  "arousal": 0.20,  "dominance": 0.05},
    "Defensiveness": {"valence": -0.20, "arousal": 0.10,  "dominance": -0.15},
    "Curiosity":     {"valence": 0.10,  "arousal": 0.15,  "dominance": 0.00},
    "Empathy":       {"valence": 0.15,  "arousal": -0.05, "dominance": -0.10},
    "Assertiveness": {"valence": 0.00,  "arousal": 0.10,  "dominance": 0.20},
    "Cynicism":      {"valence": -0.15, "arousal": -0.10, "dominance": 0.05},
    "Hostility":     {"valence": -0.25, "arousal": 0.25,  "dominance": 0.15},
    "Passivity":     {"valence": 0.00,  "arousal": -0.20, "dominance": -0.25},
    "Warmth":        {"valence": 0.20,  "arousal": 0.05,  "dominance": -0.05},
    "Stoicism":      {"valence": 0.00,  "arousal": -0.25, "dominance": 0.10}
}

def migrate_traits():
    table = dynamodb.Table(TRAIT_POOL_TABLE)
    console.print(f"[cyan]Scanning {TRAIT_POOL_TABLE}...[/cyan]")
    
    response = table.scan()
    traits = response.get('Items', [])
    
    for trait in traits:
        name = str(trait['trait_name'])
        if 'vad_shift_vector' in trait:
            console.print(f"[dim]Skipping {name} (Already migrated)[/dim]")
            continue
            
        shift = KNOWN_TRAITS.get(name, {"valence": 0.0, "arousal": 0.0, "dominance": 0.0})
        dec_shift = {k: to_dec(v) for k, v in shift.items()}
        
        table.update_item(
            Key={'trait_name': name},
            UpdateExpression="SET vad_shift_vector = :v",
            ExpressionAttributeValues={':v': dec_shift}
        )
        
        console.print(f"[green]Migrated Trait:[/green] {name} -> {shift}")

def migrate_personas():
    table = dynamodb.Table(PERSONAS_TABLE)
    console.print(f"\n[cyan]Scanning {PERSONAS_TABLE}...[/cyan]")
    
    response = table.scan()
    personas = response.get('Items', [])
    
    for p in personas:
        pid = p['persona_id']
        if 'vad_baseline' in p:
            console.print(f"[dim]Skipping {pid} (Already has baseline)[/dim]")
            continue
        
        current_vad = p.get('vad_params', {"valence": to_dec(0.5), "arousal": to_dec(0.5), "dominance": to_dec(0.5)})
        
        table.update_item(
            Key={'persona_id': pid},
            UpdateExpression="SET vad_baseline = :b",
            ExpressionAttributeValues={':b': current_vad}
        )
        console.print(f"[green]Anchored Baseline for Persona:[/green] {pid} -> {current_vad}")
        

if __name__ == "__main__":
    console.print("[bold yellow]Initializing FLAV V5 Data Migration...[/bold yellow]")
    try:
        migrate_traits()
        migrate_personas()
        console.print("\n[bold green]Migration Complete. Database schema is now V5 compliant.[/bold green]")
    except Exception as e:
        console.print(f"\n[bold red]Migration Failed:[/bold red] {e}")