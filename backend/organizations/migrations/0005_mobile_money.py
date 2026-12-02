import uuid
from django.conf import settings
from django.db import migrations,models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("organizations","0004_employee_number"),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[
        migrations.CreateModel(name="MobileMoneyAccount",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("operator",models.CharField(choices=[("orange","Orange Money"),("moov","Moov Money"),("wave","Wave")],max_length=12)),
            ("phone",models.CharField(max_length=16)),
            ("initial_balance",models.PositiveBigIntegerField()),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("created_by",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="+",to=settings.AUTH_USER_MODEL)),
            ("kiosk",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="mobile_accounts",to="organizations.kiosk")),
        ],options={"ordering":["operator"],"constraints":[
            models.UniqueConstraint(fields=("kiosk","operator"),name="unique_kiosk_mobile_operator"),
            models.CheckConstraint(condition=models.Q(operator__in=["orange","moov","wave"]),name="mobile_valid_operator"),
            models.CheckConstraint(condition=models.Q(initial_balance__gte=0,initial_balance__lte=999999999999),name="mobile_initial_balance_range"),
        ]})
    ]
