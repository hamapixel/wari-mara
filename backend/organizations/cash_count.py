"""P08: pure FCFA count and reconciliation rules (no database writes)."""
MAX_CASH = 999_999_999_999
MAX_QUANTITY = 999_999_999
DENOMINATIONS = {
    **{f"note_{v}": v for v in (10000, 5000, 2000, 1000, 500)},
    **{f"coin_{v}": v for v in (500, 250, 200, 100, 50, 25, 10, 5, 1)},
}

def validate_amount(value):
    if type(value) is not int or not 0 <= value <= MAX_CASH:
        raise ValueError("Montant entier FCFA positif ou nul requis.")
    return value

def count_cash(counts):
    if type(counts) is not dict or set(counts) - DENOMINATIONS.keys():
        raise ValueError("Coupure inconnue.")
    normalized = {key: 0 for key in DENOMINATIONS}
    for key, quantity in counts.items():
        if type(quantity) is not int or not 0 <= quantity <= MAX_QUANTITY:
            raise ValueError("Quantité entière positive ou nulle requise.")
        normalized[key] = quantity
    total = validate_amount(sum(DENOMINATIONS[key] * quantity for key, quantity in normalized.items()))
    return normalized, total

def reconcile(expected, counts):
    """Expected cash must be computed by the server from the cash ledger."""
    expected = validate_amount(expected)
    normalized, actual = count_cash(counts)
    difference = actual - expected
    return {"counts": normalized, "expected": expected, "actual": actual,
            "difference": difference,
            "status": "balanced" if difference == 0 else "shortage" if difference < 0 else "surplus"}
