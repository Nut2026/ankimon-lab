# NOTE: the original Ankimon Trade Terminal was deployed during Ankimon Experimental version 1.62E
# it has undergone refactoring to be compatible with Ankimon's trade version 02, which includes:
# refactors include: migration from JSON to db, and inclusion of legacy mode
# status is compatible so far as of v2.3-E

# ===
# Ankimon Trade Terminal is designed as a tool to help Ankimon developers and contributors to experiment and improve Ankimon's trade mechanism directly in their local terminal.
# It aims to provide a smooth and streamlined experience as it avoids potential lags while experimenting using Anki UI!
# Developers/Contributors are free to deploy their newly designed trade mechanism to the actual Ankimon script for real testing inside Anki. 
# It's also highly encouraged to modify/improve mymon_trader.py to suit your/other developers' needs as Ankimon (or your coding) evolves! This's the point of Ankimon Trade Terminal :)
# There's an in-built to-do list in mymon_trader.py to assist you in solving bugs and implementing new ideas.
# Hope this helps you and our fellow Ankimon devs. Enjoy!
# ===

TRADE_VERSION = "02"

# === Importing Modules ===

import json
import hashlib
import uuid
from pathlib import Path
import os
import sqlite3

# --- Modules for UnexpectedError ---
import traceback
from time import sleep
from datetime import datetime
import random
import textwrap

# ===============================
# Initialisations
# ===============================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
addon_dir = Path(__file__).parent
addon_root = addon_dir.parent if addon_dir.name == "user_files" else addon_dir

pokedex_path = addon_root / "data_files" / "pokedex.json"
moves_file_path = addon_root / "data_files" / "moves.json"
pokeapi_db_path = addon_root / "data_files" / "pokeapi_db.json"

trade_memory_path = addon_dir / "mymon_trades.json"

# ===============================
# Database Discovery
# ===============================

def find_database():
    """Find the ankimon.db file by searching common locations"""
    
    search_locations = []
    
    search_locations.append(addon_dir / "ankimon.db")
    search_locations.append(addon_dir / "user_files" / "ankimon.db")
    
    cwd = Path(os.getcwd())
    search_locations.append(cwd / "ankimon.db")
    search_locations.append(cwd / "user_files" / "ankimon.db")
    
    home = Path(os.path.expanduser("~"))
    search_locations.append(home / "Ankimon" / "user_files" / "ankimon.db")
    search_locations.append(home / "Ankimon" / "ankimon.db")
    search_locations.append(home / "Documents" / "Ankimon" / "user_files" / "ankimon.db")
    search_locations.append(home / "Desktop" / "Ankimon" / "user_files" / "ankimon.db")
    
    anki_base_dirs = [
        home / "AppData" / "Roaming" / "Anki2" / "addons21",
        home / ".local" / "share" / "Anki2" / "addons21",
        home / "Library" / "Application Support" / "Anki2" / "addons21",
    ]
    
    for base_dir in anki_base_dirs:
        if base_dir.exists():
            for addon_folder in base_dir.iterdir():
                if addon_folder.is_dir():
                    search_locations.append(addon_folder / "ankimon.db")
                    search_locations.append(addon_folder / "user_files" / "ankimon.db")
    
    seen = set()
    unique_locations = []
    for loc in search_locations:
        if loc is not None and loc not in seen:
            seen.add(loc)
            unique_locations.append(loc)
    
    found_path = None
    for path in unique_locations:
        if path.exists() and path.suffix == '.db':
            try:
                conn = sqlite3.connect(str(path))
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='captured_pokemon'")
                if cursor.fetchone():
                    conn.close()
                    found_path = path
                    break
                conn.close()
            except:
                continue
    
    if found_path is None:
        print("\n❌ Could not find ankimon.db automatically!")
        print("\nPlease enter the full path to your ankimon.db file.")
        print("Common locations:")
        print("  - Windows: C:/Users/YourName/AppData/Roaming/Anki2/addons21/[addon_id_or_name]/user_files/ankimon.db")
        print("  - Linux: /home/username/.local/share/Anki2/addons21/[addon_id_or_name]/user_files/ankimon.db")
        print("  - Mac: /Users/username/Library/Application Support/Anki2/addons21/[addon_id_or_name]/user_files/ankimon.db")
        
        while True:
            user_path = input("\nPath to ankimon.db (or 'quit' to exit): ").strip()
            if user_path.lower() == 'quit':
                print("Exiting...")
                sys.exit(0)
            
            if not user_path:
                print("Please enter a valid path.")
                continue
            
            path = Path(user_path)
            if path.exists():
                try:
                    conn = sqlite3.connect(str(path))
                    cursor = conn.cursor()
                    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='captured_pokemon'")
                    if cursor.fetchone():
                        conn.close()
                        found_path = path
                        break
                    else:
                        print(f"❌ No 'captured_pokemon' table found in {path}")
                except Exception as e:
                    print(f"❌ Error reading database: {e}")
            else:
                print(f"❌ File not found: {path}")
    
    return found_path

DB_PATH = find_database()

if DB_PATH is None:
    print("\n❌ No valid database found. Creating new one...")
    DB_PATH = addon_dir / "user_files" / "ankimon.db"
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
else:
    print(f"\n✔ Using database: {DB_PATH}")
    print(f"   File size: {DB_PATH.stat().st_size:,} bytes")

# ===============================
# Database Helpers
# ===============================

def get_db_connection():
    """Get a connection to the SQLite database"""
    try:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(DB_PATH))
        conn.row_factory = sqlite3.Row
        return conn
    except Exception as e:
        print(f"❌ Failed to connect to database: {e}")
        raise

def init_database():
    """Initialize database tables if they don't exist"""
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='captured_pokemon'")
    if cursor.fetchone():
        cursor.execute("SELECT COUNT(*) FROM captured_pokemon")
        count = cursor.fetchone()[0]
        print(f"   captured_pokemon table found with {count} rows")
        conn.close()
        return True
    else:
        print("   ⚠️  captured_pokemon table not found, creating...")
        
        cursor.execute('''
            CREATE TABLE captured_pokemon (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                individual_id TEXT UNIQUE,
                is_main INTEGER DEFAULT 0,
                data TEXT,
                name TEXT GENERATED ALWAYS AS (json_extract(data, '$.name')) STORED,
                pokedex_id INTEGER GENERATED ALWAYS AS (json_extract(data, '$.id')) STORED,
                shiny INTEGER GENERATED ALWAYS AS (json_extract(data, '$.shiny')) STORED,
                level INTEGER GENERATED ALWAYS AS (json_extract(data, '$.level')) STORED
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS dev_pokemon (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                individual_id TEXT UNIQUE,
                is_main INTEGER DEFAULT 0,
                data TEXT,
                name TEXT GENERATED ALWAYS AS (json_extract(data, '$.name')) STORED,
                pokedex_id INTEGER GENERATED ALWAYS AS (json_extract(data, '$.id')) STORED,
                shiny INTEGER GENERATED ALWAYS AS (json_extract(data, '$.shiny')) STORED,
                level INTEGER GENERATED ALWAYS AS (json_extract(data, '$.level')) STORED
            )
        ''')
        
        conn.commit()
        conn.close()
        print("   ✔ Tables created")
        return True

# ===============================
# File Helpers (for JSON data files)
# ===============================

def load_json(path, default):
    if not path.exists():
        return default
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)

def save_json(path, data):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)

# ===============================
# Mon Data Helpers (SQLite)
# ===============================

def load_mypokemon(silent=False):
    """Load all captured Mon from the database"""
    if not silent:
        print("\n🗁  Loading Mon from database...")
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='captured_pokemon'")
        if not cursor.fetchone():
            if not silent:
                print("   ❌ captured_pokemon table not found!")
            conn.close()
            return []
        
        cursor.execute("SELECT COUNT(*) FROM captured_pokemon")
        count = cursor.fetchone()[0]
        if not silent:
            print(f"   Found {count} rows in captured_pokemon")
        
        if count == 0:
            conn.close()
            return []
        
        cursor.execute("SELECT data FROM captured_pokemon")
        rows = cursor.fetchall()
        conn.close()
        
        pokemon_list = []
        success_count = 0
        fail_count = 0
        
        for row in rows:
            row_dict = dict(row)
            if 'data' in row_dict and row_dict['data']:
                try:
                    pokemon = json.loads(row_dict['data'])
                    pokemon_list.append(pokemon)
                    success_count += 1
                except json.JSONDecodeError:
                    fail_count += 1
            else:
                fail_count += 1
        
        if not silent:
            print(f"   Loaded {success_count} Mon ({fail_count} failed)")
        return pokemon_list
        
    except Exception as e:
        if not silent:
            print(f"   ❌ Error loading Mon: {e}")
        return []

def save_mypokemon(data):
    """Save Mon data to the database - handles generated columns correctly"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("DELETE FROM captured_pokemon")
        
        for pokemon in data:
            individual_id = pokemon.get('individual_id', str(uuid.uuid4()))
            is_main = 1 if pokemon.get('is_main', False) else 0
            
            pokemon_json = json.dumps(pokemon)
            
            query = """
                INSERT INTO captured_pokemon (individual_id, is_main, data)
                VALUES (?, ?, ?)
            """
            cursor.execute(query, (individual_id, is_main, pokemon_json))
        
        conn.commit()
        conn.close()
        
    except Exception as e:
        print(f"   ❌ Error saving Mon: {e}")
        raise

def load_mydevmon(silent=False):
    """Load dev Mon from the database"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT data FROM dev_pokemon ORDER BY name, level")
        rows = cursor.fetchall()
        conn.close()
        
        pokemon_list = []
        for row in rows:
            row_dict = dict(row)
            if 'data' in row_dict and row_dict['data']:
                try:
                    pokemon = json.loads(row_dict['data'])
                    pokemon_list.append(pokemon)
                except json.JSONDecodeError:
                    continue
        
        return pokemon_list
        
    except Exception as e:
        if not silent:
            print(f"   ❌ Error loading dev Mon: {e}")
        return []

def save_mydevmon(data):
    """Save dev Mon to the database - handles generated columns correctly"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("DELETE FROM dev_pokemon")
        
        for pokemon in data:
            individual_id = pokemon.get('individual_id', str(uuid.uuid4()))
            is_main = 1 if pokemon.get('is_main', False) else 0
            
            pokemon_json = json.dumps(pokemon)
            
            query = """
                INSERT INTO dev_pokemon (individual_id, is_main, data)
                VALUES (?, ?, ?)
            """
            cursor.execute(query, (individual_id, is_main, pokemon_json))
        
        conn.commit()
        conn.close()
        
    except Exception as e:
        print(f"   ❌ Error saving dev Mon: {e}")
        raise

def replace_pokemon_in_db(old_individual_id, new_pokemon, table_name="captured_pokemon"):
    """Replace a pokemon in the database - handles generated columns correctly"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # First, delete the old pokemon
        cursor.execute(
            f"DELETE FROM {table_name} WHERE individual_id = ?",
            (old_individual_id,)
        )
        
        # Then insert the new pokemon - only into non-generated columns
        individual_id = new_pokemon.get('individual_id', str(uuid.uuid4()))
        is_main = 1 if new_pokemon.get('is_main', False) else 0
        pokemon_json = json.dumps(new_pokemon)
        
        query = f"""
            INSERT INTO {table_name} (individual_id, is_main, data)
            VALUES (?, ?, ?)
        """
        cursor.execute(query, (individual_id, is_main, pokemon_json))
        
        conn.commit()
        conn.close()
        
    except Exception as e:
        print(f"   ❌ Error replacing Mon: {e}")
        raise

# ===============================
# Trade Memory Helpers (JSON - same as original)
# ===============================

def load_trade_memory():
    """Load trade memory from JSON file"""
    data = load_json(trade_memory_path, {"trades": [], "todos": []})
    if isinstance(data, list):
        data = {"trades": data, "todos": []}
    return data

def save_trade_memory(data):
    """Save trade memory to JSON file"""
    save_json(trade_memory_path, data)

# ===============================
# Confirm Loop
# ===============================

def confirm_loop(prompt):
    while True:
        c = input(prompt).strip().lower()
        if c == "y":
            return True
        elif c == "n":
            return False
        else:
            print("Invalid input! Do enter 'y' to continue the trade or 'n' to cancel.")

# ===============================
# Mon Helpers
# ===============================

def find_pokemon_by_name(name, environment="mypokemon.json"):
    if environment == "mydevmon.json":
        pokemon_list = load_mydevmon(silent=True)
    else:
        pokemon_list = load_mypokemon(silent=True)
    return [p for p in pokemon_list if p.get('name', '').lower() == name.lower()]

def get_pokemon_display_name(pokemon):
    """Get display name with Shiny prefix if applicable"""
    if pokemon.get('shiny', False):
        return f"Shiny {pokemon.get('name', 'Unknown').title()}"
    return pokemon.get('name', 'Unknown').title()

def get_pokemon_name_by_id(pid):
    """Get Pokémon name by ID using comprehensive lookup"""
    try:
        pokedex = load_json(pokedex_path, {})
        for details in pokedex.values():
            if details.get('actual_id') == pid:
                return details.get('name', str(pid))
        for details in pokedex.values():
            if details.get('species_id') == pid:
                return details.get('name', str(pid))
        for details in pokedex.values():
            if details.get('num') == pid:
                return details.get('name', str(pid))
        if str(pid) in pokedex:
            return pokedex[str(pid)].get('name', str(pid))
    except Exception:
        pass
    return str(pid)

def find_move_by_name(move_name):
    moves = load_json(moves_file_path, {})
    for m in moves.values():
        if m.get("name", "").lower() == move_name.lower():
            return m.get("num", 33)
    return 33

def find_move_by_num(move_num):
    """Find move by number"""
    moves = load_json(moves_file_path, {})
    for m in moves.values():
        if m.get("num") == move_num:
            return m
    return {"name": "Unknown Move"}

def find_pokemon_by_id(pokemon_id):
    """Find Pokémon details by ID using comprehensive lookup"""
    try:
        pokedex = load_json(pokedex_path, {})
        for details in pokedex.values():
            if details.get('actual_id') == pokemon_id:
                return details
        for details in pokedex.values():
            if details.get('species_id') == pokemon_id:
                return details
        for details in pokedex.values():
            if details.get('num') == pokemon_id:
                return details
        if str(pokemon_id) in pokedex:
            return pokedex[str(pokemon_id)]
    except Exception:
        pass
    return None

def gender_from_id(gender_id):
    return {0: "M", 1: "F", 2: "N"}.get(gender_id, "N")

def nature_from_id(nature_id):
    natures = [
        "hardy", "lonely", "brave", "adamant", "naughty",
        "bold", "docile", "relaxed", "impish", "lax",
        "timid", "hasty", "serious", "jolly", "naive",
        "modest", "mild", "quiet", "bashful", "rash",
        "calm", "gentle", "sassy", "careful", "quirky"
    ]
    if 0 <= nature_id < len(natures):
        return natures[nature_id]
    return "serious"

def nature_to_id(nature_name):
    natures = [
        "hardy", "lonely", "brave", "adamant", "naughty",
        "bold", "docile", "relaxed", "impish", "lax",
        "timid", "hasty", "serious", "jolly", "naive",
        "modest", "mild", "quiet", "bashful", "rash",
        "calm", "gentle", "sassy", "careful", "quirky"
    ]
    try:
        return natures.index(nature_name.lower())
    except ValueError:
        return 12  # "serious"

# ===============================
# Trade Code Parsing (updated for v02 with legacy support)
# ===============================

def parse_to_canonical(code_str):
    """Parse a trade code to canonical format.
    
    Supports both legacy format (no -200 prefix) and new format (-200 prefix).
    This is more permissive than the strict parser - it will accept codes
    with missing attacks (filling with Tackle) and handle various formats.
    Returns canonical string or None if invalid.
    """
    if not code_str:
        return None
    parts = [p.strip() for p in code_str.strip().split(',') if p.strip()]
    if not parts:
        return None
    try:
        if parts[0] == "-200":
            if len(parts) < 18:
                return None
            species_id = int(parts[1])
            level = int(parts[2])
            gender = int(parts[3])
            shiny = int(parts[4])
            evs = [int(x) for x in parts[5:11]]
            ivs = [int(x) for x in parts[11:17]]
            nature = int(parts[17])
            attacks = [int(x) for x in parts[18:]]
        else:
            if len(parts) < 16:
                return None
            species_id = int(parts[0])
            level = int(parts[1])
            gender = int(parts[2])
            shiny = int(parts[3])
            evs = [int(x) for x in parts[4:10]]
            ivs = [int(x) for x in parts[10:16]]
            nature = 12  # Default to Serious
            attacks = [int(x) for x in parts[16:]]
            
        while len(attacks) < 4:
            attacks.append(33)
        attacks = attacks[:4]
        
        canonical = [species_id, level, gender, shiny] + evs + ivs + [nature] + attacks
        return ",".join(map(str, canonical))
    except (ValueError, IndexError):
        return None

def validate_trade_code(code_str):
    """Validate a trade code without raising exceptions.
    
    Returns (is_valid, error_message, parsed_parts)
    """
    if not code_str:
        return False, "Trade code cannot be empty", None
    
    parts = [p.strip() for p in code_str.strip().split(',') if p.strip()]
    if not parts:
        return False, "Invalid format - no values found", None
    
    try:
        if parts[0] == "-200":
            if len(parts) < 6:
                return False, f"Code has {len(parts)} parts, need at least 6 (species_id, level, gender, shiny, evs, ivs)", None
            species_id = int(parts[1])
            level = int(parts[2])
            gender = int(parts[3])
            shiny = int(parts[4])
            ev_parts = parts[5:11] if len(parts) > 5 else []
            iv_parts = parts[11:17] if len(parts) > 11 else []
            nature = int(parts[17]) if len(parts) > 17 else 12
            attacks = [int(x) for x in parts[18:]] if len(parts) > 18 else []
        else:
            if len(parts) < 4:
                return False, f"Code has {len(parts)} parts, need at least 4 (species_id, level, gender, shiny)", None
            species_id = int(parts[0])
            level = int(parts[1])
            gender = int(parts[2])
            shiny = int(parts[3])
            ev_parts = parts[4:10] if len(parts) > 4 else []
            iv_parts = parts[10:16] if len(parts) > 10 else []
            nature = 12
            attacks = [int(x) for x in parts[16:]] if len(parts) > 16 else []
        
        details = find_pokemon_by_id(species_id)
        if not details:
            return False, f"Pokemon with ID {species_id} not found in Pokedex", None
        
        if level < 1 or level > 100:
            return False, f"Level {level} is invalid (must be 1-100)", None
        
        if gender not in [0, 1, 2]:
            return False, f"Gender {gender} is invalid (must be 0, 1, or 2)", None
        
        if shiny not in [0, 1]:
            return False, f"Shiny {shiny} is invalid (must be 0 or 1)", None
        
        for ev in ev_parts:
            try:
                if int(ev) < 0 or int(ev) > 252:
                    return False, f"EV value {ev} is invalid (must be 0-252)", None
            except ValueError:
                return False, f"EV value '{ev}' is not a number", None
        
        for iv in iv_parts:
            try:
                if int(iv) < 0 or int(iv) > 31:
                    return False, f"IV value {iv} is invalid (must be 0-31)", None
            except ValueError:
                return False, f"IV value '{iv}' is not a number", None
        
        if nature < 0 or nature > 24:
            return False, f"Nature ID {nature} is invalid (must be 0-24)", None
        
        for attack in attacks:
            try:
                if int(attack) < 0:
                    return False, f"Attack ID {attack} is invalid (must be positive)", None
            except ValueError:
                return False, f"Attack ID '{attack}' is not a number", None
        
        return True, "Valid", {
            'species_id': species_id,
            'level': level,
            'gender': gender,
            'shiny': shiny,
            'evs': ev_parts,
            'ivs': iv_parts,
            'nature': nature,
            'attacks': attacks,
            'details': details
        }
        
    except ValueError as e:
        return False, f"Invalid number format: {str(e)}", None
    except Exception as e:
        return False, f"Error validating code: {str(e)}", None

def is_legacy_code(code_str):
    """Check if a trade code is in legacy format (no -200 prefix)"""
    if not code_str:
        return False
    parts = [p.strip() for p in code_str.strip().split(',') if p.strip()]
    if not parts:
        return False
    return parts[0] != "-200"

# ===============================
# Trade Code Generation (updated for v02)
# ===============================

def generate_trade_code(pokemon, legacy=False):
    """Generate a trade code for a Pokémon.
    
    Args:
        pokemon: Pokémon dictionary
        legacy: If True, generate legacy format (no -200 prefix)
    
    Returns:
        Trade code string
    """
    gender = {"M": 0, "F": 1, "N": 2}.get(pokemon.get('gender', 'N'), 3)
    shiny = 1 if pokemon.get("shiny") else 0
    evs = ",".join(str(pokemon.get("ev", {}).get(s, 0)) for s in ['hp','atk','def','spa','spd','spe'])
    ivs = ",".join(str(pokemon.get("iv", {}).get(s, 31)) for s in ['hp','atk','def','spa','spd','spe'])
    attacks = ",".join(str(find_move_by_name(a)) for a in pokemon.get("attacks", ["Tackle"]))
    
    if legacy:
        return f"{pokemon.get('id', 0)},{pokemon.get('level', 1)},{gender},{shiny},{evs},{ivs},{attacks}"
    else:
        nature_id = nature_to_id(pokemon.get('nature', 'serious'))
        return f"-200,{pokemon.get('id', 0)},{pokemon.get('level', 1)},{gender},{shiny},{evs},{ivs},{nature_id},{attacks}"

# ===============================
# Parse/Decode Trade Code (updated for v02)
# ===============================

def parse_trade_code(code):
    """Parse a trade code into its components.
    
    Supports both legacy and new formats.
    Returns tuple of (pid, level, gender_id, shiny, ev, iv, nature, attacks)
    """
    canonical = parse_to_canonical(code)
    if canonical is None:
        raise ValueError("Invalid trade code format")
    
    parts = canonical.split(",")
    nums = [int(x) for x in parts]
    
    pid = nums[0]
    level = nums[1]
    gender_id = nums[2]
    shiny = bool(nums[3])
    ev = dict(zip(['hp','atk','def','spa','spd','spe'], nums[4:10]))
    iv = dict(zip(['hp','atk','def','spa','spd','spe'], nums[10:16]))
    nature_id = nums[16]
    attacks = nums[17:]
    
    return pid, level, gender_id, shiny, ev, iv, nature_id, attacks

# ===============================
# Password Generation (updated for v02)
# ===============================

def generate_passwords(my_code, partner_code):
    """Generate trade passwords for both parties.
    
    Uses canonical format for hashing when both codes are v02+.
    Falls back to legacy hashing when either code is legacy.
    """
    my_legacy = is_legacy_code(my_code)
    partner_legacy = is_legacy_code(partner_code)
    
    if my_legacy or partner_legacy:
        codes = sorted([my_code, partner_code])
        combo = codes[0] + "|" + codes[1]
        h = hashlib.sha256(combo.encode()).hexdigest()
        half = len(h)//2
        if my_code < partner_code:
            return h[:half] + TRADE_VERSION, h[half:] + TRADE_VERSION
        else:
            return h[half:] + TRADE_VERSION, h[:half] + TRADE_VERSION
    else:
        my_canonical = parse_to_canonical(my_code)
        partner_canonical = parse_to_canonical(partner_code)
        codes = sorted([my_canonical, partner_canonical])
        combo = codes[0] + "|" + codes[1]
        h = hashlib.sha256(combo.encode()).hexdigest()
        half = len(h)//2
        if my_canonical < partner_canonical:
            return h[:half] + TRADE_VERSION, h[half:] + TRADE_VERSION
        else:
            return h[half:] + TRADE_VERSION, h[:half] + TRADE_VERSION

# ===============================
# Create Mon (updated for v02)
# ===============================

def create_pokemon_from_code(code):
    """Create a Pokémon dictionary from a trade code.
    
    Supports both legacy and new formats.
    """
    pid, level, gender_id, shiny, ev, iv, nature_id, attacks = parse_trade_code(code)
    
    pokedex = load_json(pokedex_path, {})
    pokeapi = load_json(pokeapi_db_path, [])
    moves = load_json(moves_file_path, {})
    
    details = find_pokemon_by_id(pid)
    if not details:
        raise ValueError(f"Pokemon with ID {pid} not found in Pokedex")
    
    ability_pool = [v for k,v in details.get("abilities",{}).items() if k.isdigit()]
    ability = random.choice(ability_pool) if ability_pool else "No Ability"
    
    attack_names = []
    for aid in attacks:
        move = find_move_by_num(aid)
        if move:
            attack_names.append(move["name"])
        else:
            attack_names.append("Tackle")
    if not attack_names:
        attack_names = ["Tackle"]
    
    base_hp = details.get("baseStats", {}).get("hp", 50)
    current_hp = int((((2*base_hp+iv["hp"]+ev["hp"]/4)*level)/100)+level+10)
    growth = next((p.get("growth_rate", "medium") for p in pokeapi if p.get("id") == pid), "medium")
    base_exp = next((p.get("base_experience", 64) for p in pokeapi if p.get("id") == pid), 64)
    gender = gender_from_id(gender_id)
    nature = nature_from_id(nature_id)
    
    return {
        "name": details["name"],
        "nickname": "",
        "ability": ability,
        "id": pid,
        "gender": gender,
        "level": level,
        "type": details.get("types", ["Normal"]),
        "stats": details.get("baseStats", {"hp": 50, "atk": 50, "def": 50, "spa": 50, "spd": 50, "spe": 50}),
        "ev": ev,
        "iv": iv,
        "attacks": attack_names,
        "growth_rate": growth,
        "current_hp": current_hp,
        "base_experience": base_exp,
        "friendship": 0,
        "pokemon_defeated": 0,
        "everstone": False,
        "shiny": shiny,
        "nature": nature,
        "mega": False,
        "special_form": None,
        "captured_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "individual_id": str(uuid.uuid4()),
        "xp": 0,
        "cp": 0,
        "is_favorite": False,
        "held_item": None
    }

# ===============================
# Details / Tutorial
# ===============================

def details():
    print("\n-------------------------------------")
    print("About Ankimon Trade Terminal")
    print("-------------------------------------\n")
    print("?\nAnkimon Trade Terminal was originally programmed as a tool")
    print("to maximise the efficiency of developers/contributors")
    print("seeking to improve Ankimon's trade mechanism, by testing trades and code")
    print("directly in one's local terminal.\n")
    print("1. Trade Mon")
    print("- Trade Mon with your partner (as of trading via Anki UI).")
    print("- Unfinished trades are saved automatically.")
    print("- Resume unfinished trades anytime.\n")
    print("2. Trade Mon (for Dev)")
    print("- Create a dev pool of up to 6 Mon from your collection.")
    print("- Useful for testing, experimenting, or development.")
    print("- Trades performed here do NOT affect real collection.")
    print("- Unfinished trades are saved automatically.")
    print("- Resume unfinished trades anytime.\n")
    print("3. Clean Memory")
    print("- Review/Delete unfinished trades\n")
    print("4. To-Do List")
    print("- An in-built task tracker ")
    print("General Flow:")
    print("Species Name → Choose Level → Confirmation → Trade Code → Password\n")
    print("-------------------------------------\n")

# ===============================
# Clean Memory
# ===============================

def clean_memory():
    data = load_trade_memory()
    trades = data["trades"]
    if not trades:
        print("\nⓘ  No 'hanging' trades found.")
        return
    
    i = 0
    while i < len(trades):
        t = trades[i]
        print(f"\n(Half-Trade {i+1}/{len(trades)})")
        print(f"Trade away (you): {get_pokemon_name_by_id(t['usermon_id'])}, level {t['usermon_level']}")
        print(f"Trade for (partner): {get_pokemon_name_by_id(t['partnermon_id'])}, level {t['partnermon_level']}")
        print(f"Last Visit: {t['timestamp']}")
        print(f"Environment: {t.get('environment','mypokemon.json')}")
        choice = input("\nKeep / Delete / Cancel (k/d/c): ").lower()
        if choice == "k":
            i += 1
        elif choice == "d":
            trades.pop(i)
            data["trades"] = trades
            save_trade_memory(data)
        elif choice == "c":
            return
        else:
            print("Invalid input! Do enter 'k' to keep, 'd' to delete, or 'c' to cancel.")
    print("\n✓ Memory reviewed/cleaned.")

# ===============================
# To-Do List
# ===============================

def todo_menu():
    data = load_trade_memory()
    todos = data["todos"]
    incomplete = [t for t in todos if not t["completed"]]
    if incomplete:
        print("\n=== Incomplete Tasks ===")
        for i, t in enumerate(incomplete, 1):
            print(f"\n--Task {i}--\n{textwrap.fill(t['title'], width=50)}")
            print(f"Date: {t['date_added']}")
            if t['notes']:
                print(f"Notes:\n{textwrap.fill(t['notes'], width=50)}")
            print(f"Status: {'Completed' if t['completed'] else 'Incomplete'}")
    else:
        print("\nNo incomplete tasks.")
    
    while True:
        print("\nTo-Do Options:")
        print("1. Add a task")
        print("2. View tasks")
        print("3. Mark task as completed")
        print("4. Delete a task")
        print("5. Back to main menu")
        choice = input("Please select one option (1-5): ").strip()
        if choice == "1":
            add_task(todos)
        elif choice == "2":
            view_tasks(todos)
        elif choice == "3":
            mark_complete(todos)
        elif choice == "4":
            delete_task(todos)
        elif choice == "5":
            break
        else:
            print("Invalid choice. Please input a digit between 1 and 5 inclusive.")
        data["todos"] = todos
        save_trade_memory(data)

def add_task(todos):
    title = input("\nEnter task title: ").strip()
    notes = input("Enter notes (optional): ").strip()
    if not title:
        print("Title required.")
        return
    task = {
        "id": str(uuid.uuid4()),
        "title": title,
        "notes": notes,
        "completed": False,
        "date_added": datetime.now().strftime("%Y-%m-%d")
    }
    todos.append(task)
    print("Task added.")

def view_tasks(todos):
    print("\nView Options:\n1. Completed\n2. Incomplete\n3. All")
    vchoice = input("Please choose an option (1-3): ").strip()
    if vchoice == "1":
        tasks = [t for t in todos if t["completed"]]
    elif vchoice == "2":
        tasks = [t for t in todos if not t["completed"]]
    elif vchoice == "3":
        tasks = todos
    else:
        print("Invalid input! Please input a number between 1 and 3 inclusive.")
        return
    
    if not tasks:
        print("\nNo tasks to view!")
        return
    
    for i, t in enumerate(tasks, 1):
        print(f"\n--Task {i}--\n{textwrap.fill(t['title'], width=50)}")
        print(f"Date: {t['date_added']}")
        if t['notes']:
            print(f"Notes:\n{textwrap.fill(t['notes'], width=50)}")
        print(f"Status: {'Completed' if t['completed'] else 'Incomplete'}")

def mark_complete(todos):
    incomplete = [t for t in todos if not t["completed"]]
    if not incomplete:
        print("No incomplete tasks.")
        return
    
    for i, t in enumerate(incomplete, 1):
        print(f"\n--Task {i}--\n{textwrap.fill(t['title'], width=50)}")
        print(f"Date: {t['date_added']}")
        if t['notes']:
            print(f"Notes:\n{textwrap.fill(t['notes'], width=50)}")
        print(f"Status: {'Completed' if t['completed'] else 'Incomplete'}")
    
    try:
        num = int(input("Enter number to mark complete: ")) - 1
        if 0 <= num < len(incomplete):
            incomplete[num]["completed"] = True
            print("Marked task as complete.")
        else:
            print(f"Invalid number! Please enter a number between 1 and {len(incomplete)}.")
    except ValueError:
        print(f"Invalid input! Please enter a number between 1 and {len(incomplete)}.")

def delete_task(todos):
    if not todos:
        print("No tasks available.")
        return
    
    for i, t in enumerate(todos, 1):
        print(f"\n--Task {i}--\n{textwrap.fill(t['title'], width=50)}")
        print(f"Date: {t['date_added']}")
        if t['notes']:
            print(f"Notes:\n{textwrap.fill(t['notes'], width=50)}")
        print(f"Status: {'Completed' if t['completed'] else 'Incomplete'}")
    
    try:
        num = int(input("Enter number to delete: ")) - 1
        if 0 <= num < len(todos):
            todos.pop(num)
            print("Task deleted successfully!")
        else:
            print(f"Invalid number! Please enter a number between 1 and {len(todos)}.")
    except ValueError:
        print(f"Invalid input! Please enter a number between 1 and {len(todos)}.")

# ===============================
# Dev Pool Selection Helpers
# ===============================

def choose_pokemon(environment="mypokemon.json"):
    while True:
        species = input(
            "\nPlease enter the SPECIES NAME of the Mon you're trading away: "
        ).strip().lower()
        matches = find_pokemon_by_name(species, environment)
        if matches:
            break
        print(f"No Mon with species '{species}' found in your collection. Do try again!")
    
    matches = sorted(matches, key=lambda x: x.get("level", 1))
    
    if len(matches) > 1:
        print(f"\nMultiple Mon of the species '{species.title()}' found:")
        for i, p in enumerate(matches):
            shiny_prefix = "Shiny " if p.get('shiny', False) else ""
            print(f"{i+1}. {shiny_prefix}Level {p.get('level', 1)}")
        while True:
            try:
                c = int(
                    input(
                        f"\nPlease choose one labelled number representing the level of {species.title()} to trade away: "
                    )
                ) - 1
                if 0 <= c < len(matches):
                    selected = matches[c]
                    break
            except ValueError:
                pass
            print(
                f"Invalid input! Please enter a number between 1 and {len(matches)} inclusive."
            )
    else:
        selected = matches[0]
        display_name = get_pokemon_display_name(selected)
        print(f"Found one {display_name}: Level {selected.get('level', 1)}")
    
    display_name = get_pokemon_display_name(selected)
    if not confirm_loop(
        f"\nSelect {display_name} (Level {selected.get('level', 1)})? (y/n): "
    ):
        return choose_pokemon(environment)
    return selected

def choose_devmon():
    while True:
        species = input(
            "\nPlease enter the SPECIES NAME of the Dev Mon you're trading away: "
        ).strip().lower()
        matches = find_pokemon_by_name(species, "mydevmon.json")
        if matches:
            break
        print(f"No Dev Mon with species '{species}' found in your collection. Do try again!")
    
    matches = sorted(matches, key=lambda x: x.get("level", 1))
    trades = load_trade_memory()
    unfinished = {t['usermon_uuid'] for t in trades if t.get('environment') == 'mydevmon.json'}
    
    if len(matches) > 1:
        print(f"\nMultiple Dev Mon of the species '{species.title()}' found:")
        for i, p in enumerate(matches):
            star = '*' if p.get('individual_id', '') in unfinished else ''
            shiny_prefix = "Shiny " if p.get('shiny', False) else ""
            print(f"{i+1}. {shiny_prefix}Level {p.get('level', 1)}{star}")
        while True:
            try:
                c = int(
                    input(
                        f"\nPlease choose one labelled number representing the level of {species.title()} to trade away: "
                    )
                ) - 1
                if 0 <= c < len(matches):
                    selected = matches[c]
                    break
            except ValueError:
                pass
            print(
                f"Invalid input! Please enter a number between 1 and {len(matches)} inclusive."
            )
    else:
        selected = matches[0]
        star = '*' if selected.get('individual_id', '') in unfinished else ''
        display_name = get_pokemon_display_name(selected)
        print(f"Found one {display_name}: Level {selected.get('level', 1)}{star}")
    
    display_name = get_pokemon_display_name(selected)
    if not confirm_loop(
        f"\nSelect {display_name} (Level {selected.get('level', 1)})? (y/n): "
    ):
        print("\n=== Dev Trade Begins ===")
        return choose_devmon()
    return selected

def add_devmon():
    while True:
        species = input(
            "\nPlease enter the SPECIES NAME of the Mon to add to Dev Pool: "
        ).strip().lower()
        matches = find_pokemon_by_name(species, "mypokemon.json")
        if matches:
            break
        print(f"No Mon with species '{species}' found in your collection. Do try again!")
    
    matches = sorted(matches, key=lambda x: x.get("level", 1))
    
    if len(matches) > 1:
        print(f"\nMultiple Mon of the species '{species.title()}' found:")
        for i, p in enumerate(matches):
            shiny_prefix = "Shiny " if p.get('shiny', False) else ""
            print(f"{i+1}. {shiny_prefix}Level {p.get('level', 1)}")
        while True:
            try:
                c = int(
                    input(
                        f"\nPlease choose one labelled number representing the level of {species.title()} to add: "
                    )
                ) - 1
                if 0 <= c < len(matches):
                    selected = matches[c]
                    break
            except ValueError:
                pass
            print(
                f"Invalid input! Please enter a number between 1 and {len(matches)} inclusive."
            )
    else:
        selected = matches[0]
        display_name = get_pokemon_display_name(selected)
        print(f"Found one {display_name}: Level {selected.get('level', 1)}")
    
    display_name = get_pokemon_display_name(selected)
    if not confirm_loop(
        f"\nAdd {display_name} (Level {selected.get('level', 1)}) to Dev Pool? (y/n): "
    ):
        return add_devmon()
    return selected

# ===============================
# Dev Pool Builder
# ===============================

def list_devmons():
    devmons = load_mydevmon()
    trades = load_trade_memory()
    unfinished = {t['usermon_uuid'] for t in trades if t.get('environment') == 'mydevmon.json'}
    from collections import defaultdict
    grouped = defaultdict(list)
    for m in devmons:
        grouped[m.get('name', 'Unknown')].append(m)
    for species in sorted(grouped):
        grouped[species].sort(key=lambda x: x.get('level', 1))
        for m in grouped[species]:
            star = '*' if m.get('individual_id', '') in unfinished else ''
            display_name = get_pokemon_display_name(m)
            print(f"{display_name}: Level {m.get('level', 1)}{star}")

def setup_dev_pool():
    devmons = load_mydevmon()
    mymons = load_mypokemon()
    
    if len(mymons) < 2:
        print("You must have at least 2 Mon in your collection to use Dev Trade.")
        return None
    
    trades = load_trade_memory()
    unfinished = {t['usermon_uuid'] for t in trades if t.get('environment') == 'mydevmon.json'}
    
    if not devmons:
        print("\nNo dev Mon found. Creating dev pool...")
        devmons = []
        while len(devmons) < 2:
            print(f"\nSelect Dev Mon {len(devmons)+1}/2")
            mon = add_devmon()
            devmons.append(mon)
        save_mydevmon(devmons)
    else:
        print("\nCurrent Dev Mon Pool:")
        list_devmons()
        
        if confirm_loop("\nAdd Mon from your collection? (y/n): "):
            while True:
                if len(devmons) < 6:
                    mon = add_devmon()
                    devmons.append(mon)
                    save_mydevmon(devmons)
                    if not confirm_loop("\nAdd more Mon? (y/n): "):
                        print("\nCurrent Dev Mon Pool:")
                        list_devmons()
                        if confirm_loop("\nTrade away a Dev Mon? (y/n): "):
                            selected = choose_devmon()
                            devmons.remove(selected)
                            save_mydevmon(devmons)
                        break
                else:
                    print("\nMaximum of 6 Dev Mon reached.")
                    devmons = sorted(devmons, key=lambda x: (x.get('name', ''), x.get('level', 1)))
                    for i, m in enumerate(devmons):
                        star = '*' if m.get('individual_id', '') in unfinished else ''
                        display_name = get_pokemon_display_name(m)
                        print(f"{i+1}. {display_name} Level {m.get('level', 1)}{star}")
                    while True:
                        try:
                            r = int(
                                input(
                                    "\nChoose which Mon to replace: "
                                )
                            ) - 1
                            if 0 <= r < 6:
                                break
                        except ValueError:
                            pass
                        print("Invalid input! Please enter a number between 1 and 6.")
                    new_mon = add_devmon()
                    display_name = get_pokemon_display_name(devmons[r])
                    if confirm_loop(
                        f"Replace {display_name} Level {devmons[r].get('level', 1)}? (y/n): "
                    ):
                        devmons[r] = new_mon
                        save_mydevmon(devmons)
                    if not confirm_loop("\nReplace more Mon? (y/n): "):
                        break
    
    return load_mydevmon()

# ===============================
# Trade Engine (updated for v02 with legacy support)
# ===============================

def trade_engine(environment="mypokemon.json"):
    if environment == "mydevmon.json":
        mons = load_mydevmon()
    else:
        mons = load_mypokemon()
    
    if not mons:
        print("No Mon available.")
        return
    
    if environment == "mydevmon.json":
        selected = choose_devmon()
    else:
        selected = choose_pokemon(environment)
    
    data = load_trade_memory()
    trades = data["trades"]
    
    for t in trades:
        if (
            t["usermon_uuid"] == selected.get("individual_id", "")
            and t.get("environment", "mypokemon.json") == environment
        ):
            partner_name = get_pokemon_name_by_id(t["partnermon_id"])
            if confirm_loop(
                f"\nContinue unfinished trade with {partner_name} level {t['partnermon_level']}? (y/n): "
            ):
                partner_code = t["partner_code"]
                my_trade_code = generate_trade_code(selected, legacy=is_legacy_code(partner_code))
                break
            else:
                trades.remove(t)
                data["trades"] = trades
                save_trade_memory(data)
    else:
        display_name = get_pokemon_display_name(selected)
        if not confirm_loop(
            f"Trade away {display_name} (Level {selected.get('level', 1)})? (y/n): "
        ):
            print("🗑 Trade cancelled.")
            return
        
        print("\n=== Trade Begins ===")
        
        use_legacy = confirm_loop("\nUse legacy trade format (compatible with older Ankimon versions)? (y/n): ")
        
        my_trade_code = generate_trade_code(selected, legacy=use_legacy)
        if use_legacy:
            print("")
            print(f"\n[Legacy format] Your Trade Code (send to your friend): {my_trade_code}")
        else:
            print(f"\n[v02 format] Your Trade Code (send to your friend): {my_trade_code}")
        
        while True:
            partner_code = input(
                "Enter your friend's Trade Code: "
            ).strip()
            
            is_valid, error_msg, parsed = validate_trade_code(partner_code)
            
            if not is_valid:
                print(f"✘ Error! {error_msg}")
                retry = input("\nWould you like to try again? (y/n): ").strip().lower()
                if retry != 'y':
                    print("🗑 Trade cancelled.")
                    return
                continue
            
            species_id = parsed['species_id']
            if species_id == selected.get("id", 0):
                print("✘ Error! You cannot trade Mon of the same species.")
                retry = input("\nWould you like to try again? (y/n): ").strip().lower()
                if retry != 'y':
                    print("🗑 Trade cancelled.")
                    return
                continue
            
            try:
                # Try to create partner pokemon
                partner = create_pokemon_from_code(partner_code)
                break
            except Exception as e:
                print(f"✘ Error! Could not create Pokémon from code: {str(e)}")
                retry = input("\nWould you like to try again? (y/n): ").strip().lower()
                if retry != 'y':
                    print("🗑 Trade cancelled.")
                    return
        
        selected_display = get_pokemon_display_name(selected)
        partner_display = get_pokemon_display_name(partner)
        print(
            f"\nOngoing trade between:\n"
            f"-{selected_display} of level {selected.get('level', 1)} (you)\n"
            f"-{partner_display} of level {partner.get('level', 1)} (your friend)"
        )
        
        if not confirm_loop("\nConfirm and continue trade? (y/n): "):
            print("🗑 Trade cancelled.")
            return
        
        trades.append(
            {
                "usermon_uuid": selected.get("individual_id", ""),
                "usermon_id": selected.get("id", 0),
                "usermon_level": selected.get("level", 1),
                "partnermon_id": partner.get("id", 0),
                "partnermon_level": partner.get("level", 1),
                "partner_code": partner_code,
                "environment": environment,
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
        data["trades"] = trades
        save_trade_memory(data)
    
    my_pass, expected = generate_passwords(my_trade_code, partner_code)
    print(f"\nYour Trade Password (send to your friend): {my_pass}")
    
    my_legacy = is_legacy_code(my_trade_code)
    partner_legacy = is_legacy_code(partner_code)
    if my_legacy != partner_legacy:
        print("\n⚠️  Warning: One code is legacy format and the other is v02 format.")
        print("   Password hashing will use legacy mode for compatibility.")
    
    while True:
        p = input("Enter your friend's Trade Password: ").strip()
        if p == expected:
            break
        # Check if it's a version mismatch
        if len(p) >= 2 and p[-2:] != TRADE_VERSION:
            print(f"✘ Error! Trade version mismatch. Expected version {TRADE_VERSION}, got {p[-2:]}.\n")
        else:
            print(
                "✘ Error! Incorrect partner's Trade Password. Please check with your partner.\n"
            )
    
    partner = create_pokemon_from_code(partner_code)
    
    selected_display = get_pokemon_display_name(selected)
    partner_display = get_pokemon_display_name(partner)
    if not confirm_loop(
        f"\n(Final Confirmation)\nTrade away {selected_display.title()} level {selected.get('level', 1)}, "
        f"for {partner_display} level {partner.get('level', 1)}? (y/n): "
    ):
        print("🗑 Trade cancelled.")
        return
    
    table_name = "dev_pokemon" if environment == "mydevmon.json" else "captured_pokemon"
    replace_pokemon_in_db(selected.get("individual_id", ""), partner, table_name)
    
    trades = [
        t
        for t in trades
        if not (
            t["usermon_uuid"] == selected.get("individual_id", "")
            and t.get("environment", "mypokemon.json") == environment
        )
    ]
    data["trades"] = trades
    save_trade_memory(data)
    
    print("\n✓ Cheers, trade completed successfully!")

# ===============================
# Main
# ===============================

def main():
    print("\n==================================")
    print("Ankimon Trade Terminal")
    print("(press Ctrl+C to quit/force quit)")
    print("==================================\n")
    
    print("\n1. Trade Mon")
    print("2. Trade Mon (for Dev)")
    print("3. Clean Memory")
    print("4. To-Do List")
    
    while True:
        start = input(
            "\nPlease select one option (input 1 or 2 or 3 or 4): "
        ).strip()
        if start == "1":
            print("⌕ Selected: Trade Mon")
            trade_engine("mypokemon.json")
            break
        elif start == "2":
            print("⌕ Selected: Trade Mon (for Dev)")
            setup_dev_pool()
            trade_engine("mydevmon.json")
            break
        elif start == "3":
            print("⌕ Selected: Clean Memory")
            clean_memory()
            main()
        elif start == "4":
            print("⌕ Selected: To-Do List")
            todo_menu()
            main()
        else:
            print("Invalid input! Do enter '1', '2', '3', or '4'.")

# ===============================
# Outro
# ===============================

def outro():
    print("\n==================================")
    print("Thank you for using")
    print("Ankimon Trade Terminal.")
    print("Have a nice day!")
    print("==================================\n")

# ===============================
# Error Handler
# ===============================

def sanitise_traceback(exc):
    tb = traceback.extract_tb(exc.__traceback__)
    lines = []
    for f in tb:
        filename = f.filename
        if filename.startswith(BASE_DIR):
            filename = filename.replace(BASE_DIR, "<PROJECT_DIR>")
        else:
            filename = "<ABS_PATH>"
        lines.append(
            f'File "{filename}", line {f.lineno}, in {f.name}'
        )
    return "\n".join(lines)

def run_program():
    try:
        init_database()
        main()
        outro()
    except KeyboardInterrupt:
        print("\n♺ Keyboard Interrupt detected. Exiting safely...")
        outro()
    except Exception as e:
        print("\n🚨🚨 A fatal error has occurred. 🚨🚨\n")
        print("Error Type:", type(e).__name__)
        print("Error Message:", str(e))
        print("\nSanitised Traceback (for debugging):")
        print(sanitise_traceback(e))
        print("\n🚨🚨 Ankimon Trade Terminal -- crashed. 🚨🚨\n")

# ===============================
# Start
# ===============================

if __name__ == "__main__":
    run_program()

# ===
# ===

# Big credit to the Ankimon developers and contributors for designing the trade logic!
# We're all part of this ♥

# ===
# ===
