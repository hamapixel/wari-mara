import uuid
from django.conf import settings
from django.db import migrations,models
import django.db.models.deletion as deletion

class Migration(migrations.Migration):
    dependencies=[("organizations","0011_funding_movements"),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[
        migrations.AddField(model_name="mobileoperation",name="client_name",field=models.CharField(max_length=120,blank=True,default=""),preserve_default=False),
        migrations.AddField(model_name="mobileoperation",name="client_phone",field=models.CharField(max_length=20,blank=True,default=""),preserve_default=False),
        migrations.RemoveConstraint(model_name="fundingmovement",name="funding_kind_legs"),
        migrations.AlterField(model_name="fundingmovement",name="kind",field=models.CharField(max_length=24,choices=[("cash_supply","Apport d’espèces"),("electronic_supply","Achat de solde électronique"),("electronic_grant","Alimentation électronique du patron"),("cash_exchange","Conversion en espèces"),("cash_transfer","Transfert d’espèces"),("electronic_transfer","Transfert électronique")])),
        migrations.AddConstraint(model_name="fundingmovement",constraint=models.CheckConstraint(condition=(
                models.Q(kind="electronic_grant",source_account__isnull=True,destination_account__isnull=False,source_entry__isnull=True,destination_entry__isnull=True)|
                models.Q(kind="cash_supply",source_account__isnull=True,destination_account__isnull=True,source_entry__isnull=True,destination_entry__isnull=False)|
                models.Q(kind="electronic_supply",source_account__isnull=True,destination_account__isnull=False,source_entry__isnull=False,destination_entry__isnull=True)|
                models.Q(kind="cash_exchange",source_account__isnull=False,destination_account__isnull=True,source_entry__isnull=True,destination_entry__isnull=False)|
                models.Q(kind="cash_transfer",source_account__isnull=True,destination_account__isnull=True,source_entry__isnull=False,destination_entry__isnull=False)|
                models.Q(kind="electronic_transfer",source_account__isnull=False,destination_account__isnull=False,source_entry__isnull=True,destination_entry__isnull=True)
            ),name="funding_kind_legs")),
        migrations.CreateModel(name="DebtPayment",fields=[
            ("id",models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False,serialize=False)),
            ("request_id",models.UUIDField(unique=True)),("amount",models.PositiveBigIntegerField()),("created_at",models.DateTimeField(auto_now_add=True)),
            ("operation",models.ForeignKey(on_delete=deletion.PROTECT,related_name="debt_payments",to="organizations.mobileoperation")),
            ("entry",models.OneToOneField(on_delete=deletion.PROTECT,related_name="debt_payment",to="organizations.cashentry")),
        ],options={"ordering":["-created_at","-id"],"constraints":[models.CheckConstraint(condition=models.Q(amount__gt=0,amount__lte=999999999999),name="debt_payment_amount")]}),
        migrations.CreateModel(name="OwnerSupply",fields=[
            ("id",models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False,serialize=False)),
            ("request_id",models.UUIDField(unique=True)),("amount",models.PositiveBigIntegerField()),("reason",models.CharField(max_length=300,blank=True)),
            ("created_at",models.DateTimeField(auto_now_add=True)),("received_at",models.DateTimeField(null=True,blank=True)),
            ("kiosk",models.ForeignKey(on_delete=deletion.PROTECT,related_name="owner_supplies",to="organizations.kiosk")),
            ("account",models.ForeignKey(on_delete=deletion.PROTECT,null=True,blank=True,to="organizations.mobilemoneyaccount")),
            ("sender",models.ForeignKey(on_delete=deletion.PROTECT,related_name="owner_supplies_sent",to=settings.AUTH_USER_MODEL)),
            ("receiver",models.ForeignKey(on_delete=deletion.PROTECT,null=True,blank=True,related_name="owner_supplies_received",to=settings.AUTH_USER_MODEL)),
            ("movement",models.OneToOneField(on_delete=deletion.PROTECT,null=True,blank=True,to="organizations.fundingmovement")),
        ],options={"ordering":["-created_at","-id"],"constraints":[models.CheckConstraint(condition=models.Q(amount__gt=0,amount__lte=999999999999),name="owner_supply_amount"),models.CheckConstraint(condition=models.Q(receiver__isnull=True,received_at__isnull=True,movement__isnull=True)|models.Q(receiver__isnull=False,received_at__isnull=False,movement__isnull=False),name="owner_supply_receipt")]}),
    ]
