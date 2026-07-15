from typing import Optional
import typer
import requests
import json
from pathlib import Path
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table
from datetime import datetime
import boto3
from boto3.dynamodb.conditions import Key
import os


app = typer.Typer(help = "FLAV: Flexible LLM Agentic Virtual Platform")
persona_app = typer.Typer(help="Manage personas in FLAV")
app.add_typer(persona_app, name="persona")

research_app = typer.Typer(help="Manage research data and exports")
app.add_typer(research_app, name="research")

pool_app = typer.Typer(help="Manage the emergent trait pool")
app.add_typer(pool_app, name="pool")

console = Console()
CONFIG_FILE = Path.home() / ".flav_config.json"

PERSONAS_TABLE = os.environ.get('PERSONAS_TABLE', 'flav_personas')
PERSONA_TRAITS_TABLE = os.environ.get('PERSONA_TRAITS_TABLE', 'flav_persona_traits')
TRAIT_POOL_TABLE = os.environ.get('TRAIT_POOL_TABLE', 'flav_trait_pool')

def get_url():
    if not CONFIG_FILE.exists():
        console.print("[red]Error: API URL not configured.[/red]")
        console.print("Run: [bold]python src/cli/main.py init https://v4982z54oj.execute-api.ap-northeast-1.amazonaws.com[/bold]")
        raise typer.Exit(1)
    return json.loads(CONFIG_FILE.read_text()).get("url")

@app.command()
def init(url: str):
    clean_url = url.rstrip("/")
    CONFIG_FILE.write_text(json.dumps({"url": clean_url}))
    console.print(f"[green]Successfully linked CLI to {clean_url}[/green]")

@app.command()
def chat(persona_id: str, user_id: str = "cli_user", message: str = typer.Argument(None)):
    base_url = get_url()
    
    console.print(f"[bold green]Connected to Persona: {persona_id}[/bold green]. Type 'exit' or 'quit' to end.")
    console.print("─" * 50)
    
    while True:
        if not message:
            message = typer.prompt("You")
        
        if message.lower() in ["exit", "quit"]:
            console.print("[bold red]Exiting chat...[/bold red]")
            break
            
        try:
            with console.status("[bold cyan]Thinking...", spinner="dots"):
                response = requests.post(
                    f"{base_url}/chat",
                    json = {
                        "persona_id": persona_id,
                        "user_id": user_id,
                        "message": message
                    }
                )
                
                response.raise_for_status()
                data = response.json()
            console.print(f"[bold cyan]AI:[/bold cyan] {data['reply']}")
            console.print(f"[dim]Latency: {data['metrics']['latency_ms']}ms | Tokens: {data['metrics']['tokens']}[/dim]")
            console.print("─" * 50)
        except requests.exceptions.HTTPError as e:
            try:
                error_data = e.response.json() 
                error_msg = error_data.get("error", "Unknown API Error")
            except ValueError:
                error_msg = e.response.text
                
            console.print(f"[bold red]API Error ({e.response.status_code}):[/bold red] {error_msg}") 
        
            if e.response.status_code == 404: 
                break
            
        except requests.exceptions.RequestException as e:
            console.print(f"[bold red]Connection Failed:[/bold red] {e}")
            break
        message = None   # type: ignore
        
@persona_app.command("create")
def create_persona(
        persona_id: str, 
        system_prompt: str,
        traits: Optional[str] = typer.Option(None, help="Comma-separated list of seed traits (e.g., 'Warmth,Curiosity')"),
        auto_init: bool = typer.Option(False, "--auto-init", help="Use Gemini to automatically infer seed traits from the prompt")
    ):
    
    if traits and auto_init:
        console.print("[bold red]Error:[/bold red] You cannot use both --traits and --auto-init. Choose one.")
        raise typer.Exit(1)
        
    base_url = get_url()
    
    payload = {
        "persona_id": persona_id, 
        "system_prompt": system_prompt,
        "auto_init": auto_init
    }
    
    if traits:
        payload["traits"] = [t.strip() for t in traits.split(",")]
    try:
        msg = f"[bold cyan]Creating {persona_id} (Auto-Inferring Traits)..." if auto_init else f"[bold cyan]Creating {persona_id}..."
        
        with console.status(msg, spinner="dots"):
            res = requests.post(f"{base_url}/personas", json=payload)
            res.raise_for_status()
            data = res.json()
            
        console.print(f"[green]Success:[/green] {data.get('message')}")
    except requests.exceptions.RequestException as e:
        console.print(f"[red]Failed to create persona:[/red] {e}")
        if e.response is not None:
            console.print(e.response.text)


@persona_app.command("list")
def list_personas():
    base_url = get_url()
    
    try:
        with console.status("[bold cyan]Fetching personas...", spinner="dots"):
            res = requests.get(f"{base_url}/personas")
            res.raise_for_status()
            data = res.json()
        
        personas = data.get("personas", [])
        
        if not personas:
            console.print("[yellow]No personas deployed yet.[/yellow]")
            return

        table = Table(title="Deployed Personas", border_style="cyan")
        table.add_column("Persona ID", style="bold green")
        table.add_column("System Prompt", style="dim")
        table.add_column("Created At")
        
        for p in personas:
            ts = datetime.fromtimestamp(int(p.get('created_at', 0))).strftime('%Y-%m-%d')
            prompt = p.get('system_prompt', '')
            prompt_display = prompt[:60] + "..." if len(prompt) > 60 else prompt
            table.add_row(p.get('persona_id'), prompt_display, ts)
        
        console.print(table)
    except requests.exceptions.RequestException as e:
        console.print(f"[bold red]API Request Failed:[/bold red] {e}")
        
@persona_app.command("get")
def get_persona(persona_id : str):
    base_url = get_url()
    
    try:
        res = requests.get(f"{base_url}/personas/{persona_id}")
        res.raise_for_status()
        data = res.json()
        
        created_ts = datetime.fromtimestamp(int(data.get('created_at', 0))).strftime('%Y-%m-%d %H:%M:%S')
        
        console.print(Panel(
            f"[bold]System Prompt:[/bold]\n{data.get('system_prompt')}\n\n"
            f"[dim]Created: {created_ts}[/dim]",
            title=f"Persona: {data.get('persona_id')}",
            border_style="green"
        ))
        
    except requests.exceptions.HTTPError as e:
        if e.response.status_code == 404:
            console.print(f"[yellow]Persona '{persona_id}' not found.[/yellow]")
        else:
            console.print(f"[bold red]API Error:[/bold red] {e}")
    except requests.exceptions.RequestException as e:
        console.print(f"[bold red]Request Failed:[/bold red] {e}")

@persona_app.command("delete")
def delete_persona(persona_id: str):
    base_url = get_url()

    confirm = typer.confirm(f"Are you sure you want to delete '{persona_id}'? This will trigger a background job to wipe all associated S3 memory and DynamoDB chat history.")
    if not confirm:
        console.print("[yellow]Deletion aborted.[/yellow]")
        return

    try:
        with console.status(f"[bold red]Deleting {persona_id}...", spinner="dots"):
            res = requests.delete(f"{base_url}/personas/{persona_id}")
            res.raise_for_status()
            data = res.json()
            
        console.print(f"[bold green]Success:[/bold green] {data.get('message')}")
    except requests.exceptions.RequestException as e:
        console.print(f"[bold red]API Request Failed:[/bold red] {e}")

@persona_app.command("fuse")
def fuse_personas(parent_a: str, parent_b: str, child_id: str):
    base_url = get_url()
    
    try:
        with console.status(f"[bold yellow]Fusing {parent_a} and {parent_b} into {child_id}...[/bold yellow]", spinner="bouncingBar"):
            res = requests.post(f"{base_url}/personas/fuse", json={
                "parent_a": parent_a, "parent_b": parent_b, "child_id": child_id
            })
            res.raise_for_status()
        console.print(f"[bold green] Synthesis Complete![/bold green] Welcome [cyan]{child_id}[/cyan] to the ecosystem.")
    except requests.exceptions.RequestException as e:
        console.print(f"[bold red]Fusion Failed:[/bold red] {e}")

@persona_app.command("metrics")
def persona_metrics(persona_id: str):
    base_url = get_url()
    
    try:
        with console.status(f"[cyan]Fetching mathematical state for {persona_id}...[/cyan]"):
            response = requests.get(f"{base_url}/personas/{persona_id}/metrics")
            
        if response.status_code == 404:
            console.print(f"[bold red]Persona '{persona_id}' not found.[/bold red]")
            return
        
        response.raise_for_status()
        data = response.json()
        vad = data.get('vad', {})
        traits = data.get('traits', [])
        
        v_table = Table(title=f"Dimensional State: {persona_id}", border_style="magenta")
        v_table.add_column("Dimension", style="cyan")
        v_table.add_column("Value", style="magenta", justify="right")
        v_table.add_row("Valence (Hostility ➔ Warmth)", str(vad.get('valence', 'N/A')))
        v_table.add_row("Arousal (Passivity ➔ Energy)", str(vad.get('arousal', 'N/A')))
        v_table.add_row("Dominance (Submission ➔ Control)", str(vad.get('dominance', 'N/A')))
        
        console.print(v_table)
        
        if traits:
            t_table = Table(title="Active Trait Profile", border_style="green")
            t_table.add_column("Trait", style="yellow")
            t_table.add_column("Strength", style="green", justify="right")
            
            for item in sorted(traits, key=lambda x: float(x.get('strength', 0)), reverse=True):
                t_table.add_row(item['trait_name'], str(item['strength']))
            console.print(t_table)
        else:
            console.print("[dim]No active traits discovered yet.[/dim]")
            
    except Exception as e:
        console.print(f"[bold red]Error retrieving metrics:[/bold red] {e}")
        
@pool_app.command("list")
def list_pool():
    base_url = get_url()
    
    try:
        with console.status("[cyan]Querying global trait pool via API...[/cyan]"):
            response = requests.get(f"{base_url}/pool")
            response.raise_for_status()
            items = response.json().get('items', [])    
        
        if not items:
            console.print("[yellow]The trait pool is empty.[/yellow]")
            return
            
        p_table = Table(title="Global Trait Pool (Emergent & Seeded)", border_style="cyan")
        p_table.add_column("Trait Name", style="bold green")
        p_table.add_column("Shift Vector [V, A, D]", style="magenta")
        p_table.add_column("Origin", style="yellow")
        
        for item in sorted(items, key=lambda x: x.get('origin', '')):
            vec = item.get('vad_shift_vector', {})
            v_str = f"[{vec.get('valence', 0)}, {vec.get('arousal', 0)}, {vec.get('dominance', 0)}]"
            origin = f"{item.get('origin')}" if item.get('origin') == 'emergent' else f" {item.get('origin')}"
            
            p_table.add_row(item.get('trait_name'), v_str, origin)
            
        console.print(p_table)
        
    except Exception as e:
        console.print(f"[bold red]Failed to fetch pool:[/bold red] {e}")

@research_app.command("export")
def export_research(persona_id: str):
    base_url = get_url()
    
    try:
        with console.status(f"[bold cyan]Compiling SFT JSONL for {persona_id}...", spinner="dots"):
            res = requests.post(f"{base_url}/research/export", json={"persona_id": persona_id})
            res.raise_for_status()
            data = res.json()
        
        console.print(f"[green]Success:[/green] {data.get('message')}")
        console.print(f"\n[bold yellow]Secure Download Link (Valid for 1 Hour):[/bold yellow]\n{data.get('download_url')}")
        
    except requests.exceptions.RequestException as e:
        console.print(f"[red]Export Failed:[/red] {e}")
        if e.response is not None:
            console.print(e.response.text)
            console.print(e.response)

if __name__ == "__main__":
    app()