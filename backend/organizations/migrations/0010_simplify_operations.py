from django.db import migrations,models

class Migration(migrations.Migration):
    dependencies=[("organizations","0009_multiple_cash_sessions")]
    operations=[
        migrations.RemoveConstraint(model_name="mobileoperation",name="mobile_tx_kind_reference"),
        migrations.AddConstraint(model_name="mobileoperation",constraint=models.CheckConstraint(condition=models.Q(kind="reversal",reverses__isnull=False,operator_reference="")|models.Q(kind__in=["deposit","withdrawal","commission"],reverses__isnull=True),name="mobile_tx_kind_reference")),
        migrations.AddField(model_name="cashsession",name="self_acknowledged",field=models.BooleanField(default=False)),
    ]
