import uuid
from django.conf import settings
from django.db import migrations,models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("organizations","0007_cash_register"),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[
        migrations.CreateModel(name="MobileOperation",fields=[
            ("id",models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False,serialize=False)),
            ("number",models.PositiveIntegerField()),
            ("request_id",models.UUIDField()),
            ("kind",models.CharField(max_length=12,choices=[("deposit","Dépôt"),("withdrawal","Retrait"),("commission","Commission créditée"),("reversal","Contrepassation")])),
            ("amount",models.PositiveBigIntegerField()),
            ("cash_delta",models.BigIntegerField()),
            ("electronic_delta",models.BigIntegerField()),
            ("cash_before",models.PositiveBigIntegerField()),
            ("cash_after",models.PositiveBigIntegerField()),
            ("electronic_before",models.PositiveBigIntegerField()),
            ("electronic_after",models.PositiveBigIntegerField()),
            ("operator_reference",models.CharField(max_length=100,blank=True)),
            ("reason",models.CharField(max_length=300,blank=True)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("session",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="mobile_operations",to="organizations.cashsession")),
            ("account",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="operations",to="organizations.mobilemoneyaccount")),
            ("actor",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("cash_entry",models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,related_name="mobile_operation",to="organizations.cashentry",null=True,blank=True)),
            ("reverses",models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,related_name="reversal",to="organizations.mobileoperation",null=True,blank=True)),
        ],options={"ordering":["-created_at","-id"],"constraints":[
            models.UniqueConstraint(fields=["session","number"],name="mobile_tx_session_number"),
            models.UniqueConstraint(fields=["session","request_id"],name="mobile_tx_request_id"),
            models.UniqueConstraint(fields=["account","operator_reference"],condition=~models.Q(operator_reference=""),name="mobile_tx_operator_reference"),
            models.CheckConstraint(condition=models.Q(number__gt=0,amount__gt=0,amount__lte=999999999999),name="mobile_tx_amount_number"),
            models.CheckConstraint(condition=models.Q(kind="reversal",reverses__isnull=False,operator_reference="")|(models.Q(kind__in=["deposit","withdrawal","commission"],reverses__isnull=True)&~models.Q(operator_reference="")),name="mobile_tx_kind_reference"),
            models.CheckConstraint(condition=models.Q(cash_delta=0,cash_entry__isnull=True)|(~models.Q(cash_delta=0)&models.Q(cash_entry__isnull=False)),name="mobile_tx_cash_link"),
            models.CheckConstraint(condition=models.Q(cash_after=models.F("cash_before")+models.F("cash_delta"),electronic_after=models.F("electronic_before")+models.F("electronic_delta")),name="mobile_tx_balance_math"),
        ]}),
    ]
