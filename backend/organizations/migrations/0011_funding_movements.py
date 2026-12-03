import uuid
from django.conf import settings
from django.db import migrations,models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("organizations","0010_simplify_operations"),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[migrations.CreateModel(name="FundingMovement",fields=[
        ("id",models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False,serialize=False)),
        ("request_id",models.UUIDField()),
        ("kind",models.CharField(max_length=24,choices=[("cash_supply","Apport d’espèces"),("electronic_supply","Achat de solde électronique"),("cash_exchange","Conversion en espèces"),("cash_transfer","Transfert d’espèces"),("electronic_transfer","Transfert électronique")])),
        ("amount",models.PositiveBigIntegerField()),
        ("reason",models.CharField(max_length=300)),
        ("external_reference",models.CharField(max_length=100,blank=True)),
        ("balances",models.JSONField(default=dict)),
        ("created_at",models.DateTimeField(auto_now_add=True)),
        ("organization",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="funding_movements",to="organizations.organization")),
        ("source_kiosk",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="funding_sent",to="organizations.kiosk")),
        ("destination_kiosk",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="funding_received",to="organizations.kiosk")),
        ("actor",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
        ("source_account",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="funding_debits",null=True,blank=True,to="organizations.mobilemoneyaccount")),
        ("destination_account",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="funding_credits",null=True,blank=True,to="organizations.mobilemoneyaccount")),
        ("source_entry",models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,related_name="funding_debit",null=True,blank=True,to="organizations.cashentry")),
        ("destination_entry",models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,related_name="funding_credit",null=True,blank=True,to="organizations.cashentry")),
    ],options={"ordering":["-created_at","-id"],"constraints":[
            models.UniqueConstraint(fields=["organization","request_id"],name="funding_unique_request"),
            models.CheckConstraint(condition=models.Q(amount__gt=0,amount__lte=999999999999),name="funding_amount_range"),
            models.CheckConstraint(condition=(
                models.Q(kind="cash_supply",source_account__isnull=True,destination_account__isnull=True,source_entry__isnull=True,destination_entry__isnull=False)|
                models.Q(kind="electronic_supply",source_account__isnull=True,destination_account__isnull=False,source_entry__isnull=False,destination_entry__isnull=True)|
                models.Q(kind="cash_exchange",source_account__isnull=False,destination_account__isnull=True,source_entry__isnull=True,destination_entry__isnull=False)|
                models.Q(kind="cash_transfer",source_account__isnull=True,destination_account__isnull=True,source_entry__isnull=False,destination_entry__isnull=False)|
                models.Q(kind="electronic_transfer",source_account__isnull=False,destination_account__isnull=False,source_entry__isnull=True,destination_entry__isnull=True)
            ),name="funding_kind_legs"),
        ]})]
