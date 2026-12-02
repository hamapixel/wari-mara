"""P09: internal records only; no operator API calls."""
from django.db.models import Sum
from .cash_count import validate_amount

def deltas(kind,amount):
    amount=validate_amount(amount)
    if not amount:raise ValueError("Montant strictement positif requis.")
    if kind=="deposit":return amount,-amount
    if kind=="withdrawal":return -amount,amount
    if kind=="commission":return 0,amount
    raise ValueError("Opération inconnue.")

def next_balances(cash,electronic,cash_delta,electronic_delta):
    validate_amount(cash)
    validate_amount(electronic)
    return validate_amount(cash+cash_delta),validate_amount(electronic+electronic_delta)

def electronic_balance(account):
    movement=account.operations.aggregate(total=Sum("electronic_delta"))["total"] or 0
    return account.initial_balance+movement
