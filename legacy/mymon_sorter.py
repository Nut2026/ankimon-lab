"""
A file that sorts your mypokemon.json file. 
Last known status (1/12/2026): INCOMPATIBLE. JSON files have been deprecated and
moved to SQLite storage and I've yet to have the impulse to make this script
.db-compatible. Yet.
"""

# === Importing Modules ===
import json, sys, random
from pathlib import Path
from datetime import datetime

# --- Modules for UnexpectedError ---
import traceback, os
from time import sleep

# === Initialisations ===
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# === Functions ===
def parse_date(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(value)
        except Exception:
            return None
    if isinstance(value, str):
        text = value.strip()
        if text == "":
            return None
        formats = [
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d",
            "%d-%m-%Y",
            "%d/%m/%Y",
            "%m/%d/%Y",
            "%Y/%m/%d",
            "%d %b %Y",
            "%d %B %Y",
            "%Y.%m.%d",
        ]
        for fmt in formats:
            try:
                return datetime.strptime(text, fmt)
            except Exception:
                pass
        try:
            return datetime.fromisoformat(text)
        except Exception:
            pass
        return None
    return None


def safe_float(value, default=0.0):
    try:
        return float(value)
    except Exception:
        return default

def get_capture_value(item):
    if not isinstance(item, dict):
        return None
    for key in ["date_of_capture", "capture_date", "captured_at", "date_captured", "date", "capture"]:
        if key in item:
            return item[key]
    # fallback full item search for any string date field
    for key, val in item.items():
        if isinstance(val, str) and "date" in key.lower():
            return val
    return None


def get_species_value(item):
    if not isinstance(item, dict):
        return ""
    for key in ["species", "name", "mon", "pokemon", "species_name"]:
        if key in item:
            return str(item[key] or "")
    return ""


def get_level_value(item):
    if not isinstance(item, dict):
        return 0
    for key in ["level", "lvl", "Level"]:
        if key in item:
            return safe_float(item[key], 0)
    # auto-find numeric field that looks like level
    for key, val in item.items():
        if key.lower() in ["lvl", "level", "lv"]:
            return safe_float(val, 0)
    return 0


def normalize_mons(data):
    if not isinstance(data, list):
        raise ValueError("Expected a top-level JSON array of monsters.")
    normalized = []
    for item in data:
        if not isinstance(item, dict):
            continue
        normalized.append(item)
    return normalized


def get_id_value(item):
    if not isinstance(item, dict):
        return float("inf")
    for key in ["id", "pokedex_id", "pokedex", "dex", "poke_id", "pokeid", "number", "national_id"]:
        if key in item:
            val = item[key]
            if val is None:
                continue
            if isinstance(val, (int, float)):
                return val
            if isinstance(val, str):
                try:
                    return float(val)
                except Exception:
                    return val.lower().strip()
            return val
    return float("inf")


def get_tier_value(item):
    if not isinstance(item, dict):
        return ""
    tier = item.get("tier") or item.get("rank") or ""
    return str(tier).lower().strip()


def get_type_value(item):
    if not isinstance(item, dict):
        return ""
    type_field = item.get("type") or item.get("types") or item.get("element") or ""
    if isinstance(type_field, list):
        if len(type_field) > 0:
            return str(type_field[0]).lower().strip()
        return ""
    return str(type_field).lower().strip()


def sort_by_date(arr):
    def key_func(item):
        date_val = parse_date(get_capture_value(item))
        return date_val or datetime.max

    return sorted(arr, key=key_func)


def sort_by_level(arr):
    return sorted(arr, key=lambda item: get_level_value(item))


def sort_by_level_date(arr):
    return sorted(
        arr,
        key=lambda item: (
            get_level_value(item),
            parse_date(get_capture_value(item)) or datetime.max,
            get_species_value(item).lower(),
        ),
    )


def sort_by_species_and_level(arr):
    return sorted(arr, key=lambda item: (get_species_value(item).lower(), get_level_value(item)))


def sort_by_id_level(arr):
    return sorted(arr, key=lambda item: (get_id_value(item), get_level_value(item), get_species_value(item).lower()))


def sort_by_id_date(arr):
    return sorted(
        arr,
        key=lambda item: (
            get_id_value(item),
            parse_date(get_capture_value(item)) or datetime.max,
            get_species_value(item).lower(),
        ),
    )


def sort_by_tier_date(arr):
    return sorted(
        arr,
        key=lambda item: (
            get_tier_value(item),
            parse_date(get_capture_value(item)) or datetime.max,
            get_species_value(item).lower(),
        ),
    )


def sort_by_tier_level(arr):
    return sorted(
        arr,
        key=lambda item: (
            get_tier_value(item),
            get_level_value(item),
            get_species_value(item).lower(),
        ),
    )


def sort_by_type_date(arr):
    return sorted(
        arr,
        key=lambda item: (
            get_type_value(item),
            parse_date(get_capture_value(item)) or datetime.max,
            get_species_value(item).lower(),
        ),
    )


def sort_by_type_level(arr):
    return sorted(
        arr,
        key=lambda item: (
            get_type_value(item),
            get_level_value(item),
            get_species_value(item).lower(),
        ),
    )


def sort_by_date_level(arr):
    return sorted(
        arr,
        key=lambda item: (
            parse_date(get_capture_value(item)) or datetime.max,
            get_level_value(item),
            get_species_value(item).lower(),
        ),
    )


def sort_by_capture_species_level(arr):
    species_groups = {}
    for item in arr:
        species = get_species_value(item).strip().lower()
        if species == "":
            species = "<unknown>"
        species_groups.setdefault(species, []).append(item)
    group_order = []
    for species, items in species_groups.items():
        earliest = None
        for item in items:
            d = parse_date(get_capture_value(item))
            if d is None:
                continue
            if earliest is None or d < earliest:
                earliest = d
        group_order.append((species, earliest or datetime.max))
    group_order.sort(key=lambda x: (x[1], x[0]))
    sorted_result = []
    for species, _ in group_order:
        group_items = sorted(species_groups[species], key=lambda item: get_level_value(item))
        sorted_result.extend(group_items)
    return sorted_result


def get_duplicates_summary(arr):
    counts = {}
    grouped = {}
    for item in arr:
        species = get_species_value(item).strip()
        if species == "":
            continue
        key = species.lower()
        counts[key] = counts.get(key, 0) + 1
        grouped.setdefault(key, []).append(item)

    duplicates = []
    for key in sorted(grouped.keys()):
        items = grouped[key]
        if len(items) < 2:
            continue
        levels = sorted({safe_float(get_level_value(it), 0) for it in items})
        ids = sorted({it.get("id") for it in items if it.get("id") is not None})
        types = sorted({t for it in items for t in (it.get("type") if isinstance(it.get("type"), list) else [it.get("type")] ) if t})
        tiers = sorted({it.get("tier") for it in items if it.get("tier")})
        duplicates.append({
            "name": items[0].get("name", species),
            "number": len(items),
            "level": levels,
            "id": ids[0] if len(ids) == 1 else ids,
            "type": types,
            "tier": tiers[0] if len(tiers) == 1 else tiers,
        })
    return duplicates

def choose_method():
    method_tips = ["9's my favourite pick — informative yet nostalgic!", "Have a different method in mind? Feel free to let me know in GitHub,\n>> https://github.com/Nut2026/My-Ankimon-Contributions/issues!"]
    print("Choose sorting method (from top to bottom):")
    print(f"💡 Tip: {random.choice(method_tips)}")
    print("1. By capture date only (earliest to newest)")
    print("2. By level + capture date (lowest to highest, date ascending for each group)")
    print("3. By Pokédex ID + level (level ascending for each ID)")
    print("4. By Pokédex ID + capture date (date ascending for each ID)")
    print("5. By tier + capture date (species ordered by date, grouped by tier)")
    print("6. By tier + level (species ordered by level, grouped by tier)")
    print("7. By type + capture date (species ordered by date, grouped by type)")
    print("8. By type + level (species ordered by level, grouped by type)")
    print("9. By species + capture date + level (species groups ordered by earliest capture, level ascending for each group)")
    while True:
        choice = input("\nEnter 1 through 9: ").strip()
        if choice in {"1", "2", "3", "4", "5", "6", "7", "8", "9"}:
            print("\n")
            return int(choice)
        print("Invalid choice. Please enter a number from 1 to 9.")


def main():
    script_dir = Path(__file__).resolve().parent
    source_file = script_dir / "mypokemon.json"

    # --- Check for existence of mypokemon.json ---
    if not source_file.exists():
        print(f"Error: Could not find mypokemon.json in the same folder as this script: {script_dir}")
        sys.exit(1)
    if not source_file.is_file():
        print(f"Error: Found mypokemon.json path but it is not a file: {source_file}")
        sys.exit(1)

    # --- Load JSON safely ---
    try:
        raw = json.loads(source_file.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"Error: Could not read mypokemon.json as JSON: {exc}")
        sys.exit(1)

    # --- Normalize Mons list ---
    try:
        mons = normalize_mons(raw)
    except Exception as exc:
        print(f"Error: mypokemon.json top-level content must be a JSON array of objects: {exc}")
        sys.exit(1)

    # --- Ask user for sorting method ---
    choice = choose_method()
    if choice == 1:
        print("🔁 Sorting by capture date 🔁")
        sleep(1)
        sorted_mons = sort_by_date(mons)
    elif choice == 2:
        print("🔁 Sorting by level and capture date 🔁")
        sleep(1)
        sorted_mons = sort_by_level_date(mons)
    elif choice == 3:
        print("🔁 Sorting by Pokédex ID and level 🔁")
        sleep(1)
        sorted_mons = sort_by_id_level(mons)
    elif choice == 4:
        print("🔁 Sorting by Pokédex ID and capture date 🔁")
        sleep(1)
        sorted_mons = sort_by_id_date(mons)
    elif choice == 5:
        print("🔁 Sorting by tier and capture date 🔁")
        sleep(1)
        sorted_mons = sort_by_tier_date(mons)
    elif choice == 6:
        print("🔁 Sorting by tier and level 🔁")
        sleep(1)
        sorted_mons = sort_by_tier_level(mons)
    elif choice == 7:
        print("🔁 Sorting by type and capture date 🔁")
        sleep(1)
        sorted_mons = sort_by_type_date(mons)
    elif choice == 8:
        print("🔁 Sorting by type and level 🔁")
        sleep(1)
        sorted_mons = sort_by_type_level(mons)
    elif choice == 9:
        print("🔁 Sorting by species, capture date and level 🔁")
        sleep(1)
        sorted_mons = sort_by_capture_species_level(mons)
    else:
        print("🔁 Sorting by Preset 🔁")
        sleep(1)
        sorted_mons = mons

    # --- Save sorted JSON ---
    try:
        source_file.write_text(json.dumps(sorted_mons, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"✅ Success! Sorted {len(sorted_mons)} Pokémon, updated mypokemon.json, and your Pokémon PC!")
    except Exception as exc:
        print(f"Error: Could not write sorted mypokemon.json file: {exc}")
        sys.exit(1)

    # --- Generate duplicates summary ---
    duplicates = get_duplicates_summary(sorted_mons)
    # Sort duplicates alphabetically by name
    duplicates.sort(key=lambda d: d.get("name", "").lower())
    data_file = script_dir / "mymon_details.json"
    try:
        data_file.write_text(
            json.dumps(duplicates, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )
        print(f"✅ Success! Wrote a summary for your Collection to mymon_details.json!")
    except Exception as exc:
        print(f"Error: Could not write mymon_details.json file: {exc}")
        sys.exit(1)


def intro():
    print("\n" + "✨" * 20 + "\n")
    print("Hello and welcome!\n")
    sleep(0.5)
    print("This is an Ankimon-specific Python program designed to: ")
    print("⪼  sort your Pokémon in Ankimon's Pokémon PC,")
    print("⪼  provide you with a summary of your hard-grown Collection.\n")
    sleep(0.5)
    print("It is achieved by reordering and analysing the list of Pokémon dictionaries in mypokemon.json.")
    print("Not only that — sorting and summaries are done based on your preference!\n")
    sleep(0.5)
    print("Let's begin!")
    sleep(0.5)

def space():
    print("\n" + "🚥" * 5 + "\n")

def outro():
    sleep(0.5)
    print("\nThanks for joining me, and don't forget to enjoy Ankimon! 🎉")
    print("\n" + "✨" * 20 + "\n")

def sanitise_traceback(exc):
    tb_lines = traceback.extract_tb(exc.__traceback__)
    sanitised = []
    for frame in tb_lines:
        filename = frame.filename
        if filename.startswith(str(BASE_DIR)):
            filename = filename.replace(str(BASE_DIR), "<PROJECT_DIR>")
        else:
            filename = "<ABS_PATH>"
        sanitised.append(
            f'File "{filename}", line {frame.lineno}, in {frame.name}'
        )
    return "\n".join(sanitised)

def unexpected_error():
    """
    A message for contact details in case of bugs/errors.
    """
    print("\n❗" + "💬"*5)
    print("Message From Author:")
    sleep(1)
    print("Apologies for the error; it seems that there are bugs I have yet to handle.")
    sleep(0.5)
    print("Kindly report it at:")
    sleep(0.5)
    print(f"""
    - GitHub >> https://github.com/Nut2026/ankimon-lab/issues
    """)
    sleep(0.2)
    print("Do attach a complete copy of the traceback, thank you!")
    sleep(0.1)
    print("We will be in touch shortly; I appreciate your time and patience.")
    print("\n—Nut2026")
    print("💬"*5 + " ❗\n")

def run_program():
    try:
        intro()
        space()
        main()
        outro()
    except KeyboardInterrupt:
        print("\n🔐 Keyboard Interrupt detected. Exiting safely...")
        outro()
    except Exception as e:
        print("\n🚨🚨 A fatal error has occurred. 🚨🚨\n")
        print(sanitise_traceback(e))
        unexpected_error()

# === Runs the Program ===
if __name__ == "__main__":
    run_program()
