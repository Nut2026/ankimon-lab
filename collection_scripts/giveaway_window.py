"""
This was created as a solution to giveaways requiring users to trade away
one of their Mons.

User-side Giveaway window.

A giveaway is a one-sided trade. The user generates a 16-char code (their
"trade code"), the host runs their existing trade tool with:
    code1 = <Mon trade code>
    code2 = <user's giveaway code>
and sends the recipient the "Recipient Verification Password" that the tool
prints. The recipient pastes the Mon code + password here; if they match, the
Mon is added to the collection (nothing is traded away).

The password formula is identical to PokemonTrade: [redacted ;)]
The user is code2, so they receive the half corresponding
to code2's position in the sort.
"""

import hashlib
import hmac
import re
import secrets
import uuid
from datetime import datetime

from PyQt6.QtWidgets import (
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)
from aqt import mw
from aqt.utils import showInfo, showWarning

from ..functions.pokedex_functions import (
    get_all_pokemon_moves,
    get_base_experience,
    get_growth_rate,
    search_pokedex,
    _load_pokedex_cache,
)
from ..services import services
from ..utils import get_tier_by_id
from .pokemon_trade import parse_to_canonical, PokemonTrade


GIVEAWAY_CODE_KEY = "giveaway_code"
GIVEAWAY_CODE_LENGTH = 16
TRADE_VERSION = PokemonTrade.TRADE_VERSION


# password: identical formula to PokemonTrade.generate_and_show_passwords

def _split_trade_hash(code1, code2):
    """Return (part_for_code1, part_for_code2), matching the trade tool.

    Both parts include the TRADE_VERSION suffix.
    """
    codes = sorted([code1, code2])
    combo = codes[0] + "|" + codes[1]
    h = hashlib.sha256(combo.encode()).hexdigest()
    half = len(h) // 2
    part1 = h[:half] + TRADE_VERSION
    part2 = h[half:] + TRADE_VERSION
    if code1 < code2:
        return part1, part2
    else:
        return part2, part1


def generate_giveaway_password(user_code, mon_code):
    """Boss-side helper.

    The boss's existing tool already produces this. This function exists so
    the formula is testable in isolation and so the boss can verify their
    tool's output matches what the user's window expects.

    Convention: code1 = Mon code, code2 = user code.
    The user is code2, so we return the part for code2.
    """
    user_code = str(user_code).strip().upper()
    if not re.fullmatch(r"[0-9A-F]{16}", user_code):
        raise ValueError("Giveaway code must be 16 hexadecimal characters")
    canonical = parse_to_canonical(mon_code)
    if canonical is None:
        raise ValueError("Invalid Mon trade code")
    _, user_part = _split_trade_hash(canonical, user_code)
    return user_part


def verify_giveaway_password(user_code, mon_code, password_from_boss):
    """User-side check. The user is code2."""
    try:
        expected = generate_giveaway_password(user_code, mon_code)
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(password_from_boss.strip(), expected)


# Mon reconstruction: mirrors PokemonTrade.process_trade

def _pokemon_name_by_id(pokemon_id):
    pokedex = _load_pokedex_cache()
    for details in pokedex.values():
        if details.get("actual_id") == pokemon_id:
            return details["name"], details
    for details in pokedex.values():
        if details.get("species_id") == pokemon_id:
            return details["name"], details
    return None, None


def _gender_from_id(gender_id):
    return {0: "M", 1: "F", 2: "N"}.get(gender_id, "N/A")


def _nature_from_id(nature_id):
    natures = [
        "hardy", "lonely", "brave", "adamant", "naughty", "bold", "docile",
        "relaxed", "impish", "lax", "timid", "hasty", "serious", "jolly",
        "naive", "modest", "mild", "quiet", "bashful", "rash", "calm",
        "gentle", "sassy", "careful", "quirky",
    ]
    return natures[nature_id] if 0 <= nature_id < len(natures) else "serious"


def _pokemon_from_trade_code(code):
    """Build a Mon dict from a trade code, matching process_trade."""
    from ..resources import moves_file_path

    canonical = parse_to_canonical(code)
    if canonical is None:
        return None
    numbers = [int(v) for v in canonical.split(",")]
    pokemon_id, level, gender_id, shiny = numbers[:4]
    ev_values = numbers[4:10]
    iv_values = numbers[10:16]
    nature_id = numbers[16]
    attack_ids = numbers[17:]

    name, details = _pokemon_name_by_id(pokemon_id)
    if not details:
        return None

    trade_helper = object.__new__(PokemonTrade)
    trade_helper.moves_file_path = moves_file_path
    attacks = [trade_helper.find_move_by_num(mid)["name"] for mid in attack_ids]
    if not attacks or any(a == "Unknown Move" for a in attacks):
        attacks = get_all_pokemon_moves(name, level)[:4]

    ev = dict(zip(("hp", "atk", "def", "spa", "spd", "spe"), ev_values))
    iv = dict(zip(("hp", "atk", "def", "spa", "spd", "spe"), iv_values))
    base_stats = details["baseStats"]
    current_hp = int(
        ((2 * base_stats["hp"] + iv["hp"] + ev["hp"] / 4) * level) / 100
        + level + 10
    )
    ability_values = search_pokedex(name, "abilities") or {}
    abilities = [
        v for k, v in ability_values.items() if str(k).isdigit()
    ]
    import random
    ability = random.choice(abilities) if abilities else "No Ability"

    return {
        "name": name,
        "nickname": "",
        "ability": ability,
        "id": pokemon_id,
        "tier": get_tier_by_id(pokemon_id) or "Normal",
        "gender": _gender_from_id(gender_id),
        "level": level,
        "type": details["types"],
        "stats": base_stats,
        "ev": ev,
        "iv": iv,
        "attacks": attacks,
        "growth_rate": get_growth_rate(details["species_id"]),
        "current_hp": current_hp,
        "base_experience": get_base_experience(details["actual_id"]),
        "friendship": 0,
        "pokemon_defeated": 0,
        "everstone": False,
        "shiny": bool(shiny),
        "nature": _nature_from_id(nature_id),
        "mega": False,
        "special_form": None,
        "capture_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "individual_id": str(uuid.uuid4()),
        "xp": 0,
    }


# the window
class GiveawayWindow(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent or mw)
        self.setWindowTitle("Giveaway")
        self.setMinimumWidth(460)
        self._build_ui()
        self._load_saved_code()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(
            "Generate a code, send it to the boss, and paste back the "
            "Mon code + password they give you."
        ))

        self.generate_button = QPushButton("Generate Giveaway Code")
        self.generate_button.clicked.connect(self.generate_code)
        layout.addWidget(self.generate_button)

        code_row = QHBoxLayout()
        self.code_display = QLineEdit()
        self.code_display.setReadOnly(True)
        self.code_display.setFont(self._mono())
        self.copy_button = QPushButton("Copy")
        self.copy_button.clicked.connect(self.copy_code)
        code_row.addWidget(self.code_display)
        code_row.addWidget(self.copy_button)
        layout.addLayout(code_row)

        form = QFormLayout()
        self.mon_code_input = QLineEdit()
        self.mon_code_input.setPlaceholderText("Paste the Mon trade code")
        self.mon_code_input.setFont(self._mono())
        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText("Paste the password")
        self.password_input.setFont(self._mono())
        self.mon_code_label = QLabel("Giveaway ID:")
        self.password_label = QLabel("Password:")
        form.addRow(self.mon_code_label, self.mon_code_input)
        form.addRow(self.password_label, self.password_input)
        layout.addLayout(form)

        self.redeem_button = QPushButton("Redeem")
        self.redeem_button.clicked.connect(self.redeem)
        layout.addWidget(self.redeem_button)

        self._set_active_controls(False)

    @staticmethod
    def _mono():
        from PyQt6.QtGui import QFont
        return QFont("Courier New", 10)

    def _set_active_controls(self, active):
        self.code_display.setVisible(active)
        self.copy_button.setVisible(active)
        self.mon_code_label.setVisible(active)
        self.password_label.setVisible(active)
        self.mon_code_input.setVisible(active)
        self.password_input.setVisible(active)
        self.redeem_button.setVisible(active)

    def _load_saved_code(self):
        code = services.db.get_user_data(GIVEAWAY_CODE_KEY)
        if code:
            self._show_code(str(code))

    def _show_code(self, code):
        self.code_display.setText(code)
        self._set_active_controls(True)
        self.generate_button.setText("Regenerate Giveaway Code")

    def generate_code(self):
        old_code = services.db.get_user_data(GIVEAWAY_CODE_KEY)
        if old_code:
            result = QMessageBox.question(
                self, "Regenerate Giveaway Code",
                "This will replace your active code. Any code already sent "
                "to the boss will no longer work.\n\nContinue?",
            )
            if result != QMessageBox.StandardButton.Yes:
                return
        code = secrets.token_hex(GIVEAWAY_CODE_LENGTH // 2).upper()
        services.db.set_user_data(GIVEAWAY_CODE_KEY, code)
        self._show_code(code)

    def copy_code(self):
        mw.app.clipboard().setText(self.code_display.text())
        showInfo("Giveaway code copied to clipboard!", parent=self)

    def redeem(self):
        user_code = services.db.get_user_data(GIVEAWAY_CODE_KEY)
        if not user_code:
            showWarning("Generate a giveaway code first.", parent=self)
            return

        mon_code = self.mon_code_input.text().strip()
        password = self.password_input.text().strip()
        if not mon_code or not password:
            showWarning(
                "Enter both the Giveaway ID and the Password.", parent=self,
            )
            return

        if not verify_giveaway_password(user_code, mon_code, password):
            showWarning(
                "Invalid Giveaway ID or password.\n\n"
                "If you regenerated your code after the boss sent the "
                "password, ask for a new one.",
                parent=self,
            )
            return

        pokemon = _pokemon_from_trade_code(mon_code)
        if not pokemon:
            showWarning(
                "The Giveaway ID is not a valid Mon trade code.", parent=self,
            )
            return

        display = pokemon["name"]
        if pokemon.get("shiny"):
            display = f"Shiny {display}"

        result = QMessageBox.question(
            self, "Confirm Giveaway",
            f"Receive {display} (Level {pokemon['level']})?",
        )
        if result != QMessageBox.StandardButton.Yes:
            return

        try:
            services.db.save_pokemon(pokemon)
        except Exception as e:
            from .error_handler import show_warning_with_traceback
            show_warning_with_traceback(
                parent=self, exception=e,
                message="The Pokémon could not be added to your collection.",
            )
            return

        services.db.delete_user_data(GIVEAWAY_CODE_KEY)
        self.code_display.clear()
        self.mon_code_input.clear()
        self.password_input.clear()
        self._set_active_controls(False)
        self.generate_button.setText("Generate Giveaway Code")
        showInfo(f"Received {display}!", parent=self)
