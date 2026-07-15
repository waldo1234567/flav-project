import os
import json
import requests
from pathlib import Path
from prompt_toolkit import PromptSession
from prompt_toolkit.completion import NestedCompleter
from prompt_toolkit.styles import Style
from prompt_toolkit.history import InMemoryHistory
from prompt_toolkit.auto_suggest import AutoSuggestFromHistory

CONFIG_FILE = Path.home() / ".flav_config.json"

def get_api_url():
    try:
        if CONFIG_FILE.exists():
            return json.loads(CONFIG_FILE.read_text()).get("url")
    except Exception:
        pass
    return None

def fetch_personas():
    api_url = get_api_url()
    if not api_url:
        return {}
    
    try:
        res = requests.get(f"{api_url}/personas", timeout=2)
        if res.status_code == 200:
            return {p.get('persona_id'): None for p in res.json().get('personas', [])}
    except Exception:
        pass
    
    return {}


def main():
    print("\nWelcome to the FLAV Interactive Shell.")
    print("Press [TAB] for intelligent autocomplete. Type 'exit' to destroy session.\n")
    
    personas = fetch_personas()
    
    fuse_completer = {p: personas for p in personas}
    
    completer = NestedCompleter.from_nested_dict({
        'init' : None,
        'chat' : personas,
        'persona' : {
            'create': None,
            'list' : None,
            'get' : personas,
            'delete' : personas,
            'fuse' : fuse_completer,
            'metrics' : personas
        },
        'pool' : {
            'list' : None
        },
        'research': {
            'export': personas,
        },
        'clear': None,
        'exit': None,
        'quit': None
    })
    
    style = Style.from_dict({
        'prompt': 'ansicyan bold',
    })
    
    session = PromptSession(
        history=InMemoryHistory(),
        auto_suggest=AutoSuggestFromHistory(),
        style=style
    )
    
    while True:
        try:
            text = session.prompt('flav> ', completer=completer).strip()
        except KeyboardInterrupt:
            continue
        except EOFError:
            break
            
        if not text:
            continue
            
        if text.lower() in ['exit', 'quit']:
            break
            
        elif text == 'clear':
            os.system('clear')
        else:
            os.system(f"flav {text}")

if __name__ == "__main__":
    main()