"""
i forgot what trade version this is for and what ankimon version it was last compatible with.
i also forgot what's this file for and how to use it.
i kindly ask you to use it with your hand over your heart.
"""

import hashlib

def parse_to_canonical(code_str):
    if not code_str:
        return None
    parts = [p.strip() for p in code_str.strip().split(",") if p.strip()]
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
            nature = 12
            attacks = [int(x) for x in parts[16:]]

        while len(attacks) < 4:
            attacks.append(33)
        attacks = attacks[:4]

        canonical = [species_id, level, gender, shiny] + evs + ivs + [nature] + attacks
        return ",".join(map(str, canonical))
    except Exception:
        return None

def interactive_trade_calculator():
    trade_version = "02"
    
    print("=== Ankimon Trade Password Generator ===")
    code1 = input("Enter your trade code: ").strip()
    code2 = input("Enter your partner's trade code: ").strip()
    
    if not code1 or not code2:
        print("Error: Both trade codes are required.")
        return

    canonical1 = parse_to_canonical(code1)
    canonical2 = parse_to_canonical(code2)

    if not canonical1 or not canonical2:
        print("Error: Invalid trade code format.")
        return

    is_legacy = (not code1.startswith("-200")) or (not code2.startswith("-200"))

    if is_legacy:
        codes = sorted([code1, code2])
        combo = codes[0] + "|" + codes[1]
        hash_digest = hashlib.sha256(combo.encode()).hexdigest()
        part1 = hash_digest[: len(hash_digest) // 2]
        part2 = hash_digest[len(hash_digest) // 2 :]

        if code1 < code2:
            my_part = part1
            their_part = part2
        else:
            my_part = part2
            their_part = part1
    else:
        codes = sorted([canonical1, canonical2])
        combo = codes[0] + "|" + codes[1]
        hash_digest = hashlib.sha256(combo.encode()).hexdigest()
        part1 = hash_digest[: len(hash_digest) // 2]
        part2 = hash_digest[len(hash_digest) // 2 :]

        if canonical1 < canonical2:
            my_part = part1
            their_part = part2
        else:
            my_part = part2
            their_part = part1

    my_part += trade_version
    their_part += trade_version

    print("\n--- Results ---")
    print(f"Your Password (to send to partner): {my_part}")
    print(f"Partner's Password (give them this): {their_part}")

if __name__ == "__main__":
    interactive_trade_calculator()
