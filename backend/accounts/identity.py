import re

def normalize_phone(value):
    if not isinstance(value, str):
        raise ValueError("Numéro invalide.")
    compact = re.sub(r"[\s.-]", "", value)
    if compact.startswith("00223"):
        compact = "+" + compact[2:]
    if re.fullmatch(r"[0-9]{8}", compact):
        compact = "+223" + compact
    if not re.fullmatch(r"\+223[0-9]{8}", compact):
        raise ValueError("Saisissez un numéro malien de 8 chiffres.")
    return compact
