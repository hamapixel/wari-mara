from django.conf import settings
from django.db import migrations,models
import django.db.models.deletion

def backfill(apps,schema_editor):
    Account=apps.get_model("organizations","MobileMoneyAccount")
    db=schema_editor.connection.alias
    counters={}
    for row in Account.objects.using(db).order_by("kiosk_id","created_at","id").iterator():
        counters[row.kiosk_id]=counters.get(row.kiosk_id,0)+1
        Account.objects.using(db).filter(pk=row.pk).update(number=counters[row.kiosk_id],original_balance=row.initial_balance)

class Migration(migrations.Migration):
    dependencies=[("organizations","0005_mobile_money"),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[
        migrations.RemoveConstraint(model_name="mobilemoneyaccount",name="unique_kiosk_mobile_operator"),
        migrations.AddField(model_name="mobilemoneyaccount",name="number",field=models.PositiveIntegerField(default=1,editable=False),preserve_default=False),
        migrations.AddField(model_name="mobilemoneyaccount",name="original_balance",field=models.PositiveBigIntegerField(default=0),preserve_default=False),
        migrations.AddField(model_name="mobilemoneyaccount",name="active",field=models.BooleanField(default=True)),
        migrations.AddField(model_name="mobilemoneyaccount",name="version",field=models.PositiveIntegerField(default=0)),
        migrations.RunPython(backfill,migrations.RunPython.noop),
        migrations.AlterModelOptions(name="mobilemoneyaccount",options={"ordering":["kiosk__number","number"]}),
        migrations.AddConstraint(model_name="mobilemoneyaccount",constraint=models.UniqueConstraint(fields=("kiosk","number"),name="unique_kiosk_mobile_number")),
        migrations.AddConstraint(model_name="mobilemoneyaccount",constraint=models.UniqueConstraint(fields=("kiosk","operator","phone"),name="unique_kiosk_mobile_phone")),
        migrations.AddConstraint(model_name="mobilemoneyaccount",constraint=models.CheckConstraint(condition=models.Q(number__gt=0),name="mobile_positive_number")),
        migrations.AddConstraint(model_name="mobilemoneyaccount",constraint=models.CheckConstraint(condition=models.Q(original_balance__gte=0,original_balance__lte=999999999999),name="mobile_original_balance_range")),
        migrations.CreateModel(name="MobileMoneyChange",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("action",models.CharField(max_length=12,choices=[("correction","Correction"),("disable","Désactivation"),("enable","Réactivation")])),
            ("before_balance",models.PositiveBigIntegerField()),("after_balance",models.PositiveBigIntegerField()),
            ("before_active",models.BooleanField()),("after_active",models.BooleanField()),("reason",models.CharField(max_length=300)),("created_at",models.DateTimeField(auto_now_add=True)),
            ("account",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="changes",to="organizations.mobilemoneyaccount")),
            ("actor",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
        ],options={"ordering":["-created_at","-id"]}),
    ]
