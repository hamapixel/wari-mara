"""P09: internal records only; no operator API calls."""
from django.db.models import Sum,OuterRef,Subquery,Value,BigIntegerField,F,Exists
from django.db.models.functions import Coalesce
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
    credits=account.funding_credits.aggregate(total=Sum("amount"))["total"] or 0
    debits=account.funding_debits.aggregate(total=Sum("amount"))["total"] or 0
    return int(account.initial_balance+movement+credits-debits)


def with_balances(qs):
    from .models import MobileOperation,FundingMovement
    def total(query,key,amount):
        grouped=query.order_by().values(key).annotate(total=Sum(amount)).values("total")
        return Coalesce(Subquery(grouped,output_field=BigIntegerField()),Value(0),output_field=BigIntegerField())
    operations=MobileOperation.objects.filter(account_id=OuterRef("pk"))
    credits=FundingMovement.objects.filter(destination_account_id=OuterRef("pk"))
    debits=FundingMovement.objects.filter(source_account_id=OuterRef("pk"))
    return qs.annotate(
        ledger_balance=F("initial_balance")+total(operations,"account_id","electronic_delta")+total(credits,"destination_account_id","amount")-total(debits,"source_account_id","amount"),
        ledger_locked=Exists(operations)|Exists(credits)|Exists(debits))

def initial_locked(account):
    return account.operations.exists() or account.funding_credits.exists() or account.funding_debits.exists()
