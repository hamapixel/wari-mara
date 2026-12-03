import uuid
from django.conf import settings
from django.db import migrations,models
import django.db.models.deletion as deletion

class Migration(migrations.Migration):
    dependencies=[("organizations","0012_client_credit_owner_supply"),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[
        migrations.AddField(model_name="ownersupply",name="cancelled_at",field=models.DateTimeField(null=True,blank=True)),
        migrations.AddField(model_name="ownersupply",name="cancelled_by",field=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=deletion.PROTECT,null=True,blank=True,related_name="owner_supplies_cancelled")),
        migrations.AddField(model_name="ownersupply",name="cancellation_reason",field=models.CharField(max_length=300,blank=True,default=""),preserve_default=False),
        migrations.AddConstraint(model_name="ownersupply",constraint=models.CheckConstraint(condition=models.Q(cancelled_at__isnull=True,cancelled_by__isnull=True,cancellation_reason="")|(models.Q(cancelled_at__isnull=False,cancelled_by__isnull=False,received_at__isnull=True)&~models.Q(cancellation_reason="")),name="owner_supply_cancel")),
        migrations.CreateModel(name="DebtPaymentCorrection",fields=[
            ("id",models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False,serialize=False)),
            ("reason",models.CharField(max_length=300)),("created_at",models.DateTimeField(auto_now_add=True)),
            ("payment",models.OneToOneField(on_delete=deletion.PROTECT,related_name="correction",to="organizations.debtpayment")),
            ("entry",models.OneToOneField(on_delete=deletion.PROTECT,related_name="debt_correction",to="organizations.cashentry")),
        ]),
    ]
