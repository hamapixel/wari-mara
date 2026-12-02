from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("subscriptions","0001_initial")]
    operations=[
        *[migrations.AddField(model_name="plan",name=name,field=models.PositiveIntegerField(blank=True,null=True)) for name in ("max_employees","max_kiosks","max_roles")],
        migrations.CreateModel(name="BillingPolicy",fields=[
            ("id",models.PositiveSmallIntegerField(default=1,editable=False,primary_key=True,serialize=False)),
            ("trial_days",models.PositiveSmallIntegerField(default=0)),
            ("trial_plan",models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.PROTECT,to="subscriptions.plan")),
        ]),
        migrations.CreateModel(name="Trial",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("starts_at",models.DateTimeField()),("ends_at",models.DateTimeField(db_index=True)),("converted_at",models.DateTimeField(blank=True,null=True)),
            ("organization",models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,related_name="trial",to="organizations.organization")),
            ("plan",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="subscriptions.plan")),
            ("granted_by",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.CreateModel(name="CashRefund",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("reason",models.CharField(max_length=240)),("amount",models.PositiveIntegerField()),("refunded_at",models.DateTimeField(auto_now_add=True,db_index=True)),
            ("receipt",models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,related_name="refund",to="subscriptions.cashreceipt")),
            ("refunded_by",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.CreateModel(name="ExpiryReminder",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("ends_at",models.DateTimeField()),("kind",models.CharField(max_length=12)),("created_at",models.DateTimeField(auto_now_add=True)),
            ("organization",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="expiry_reminders",to="organizations.organization")),
        ],options={"constraints":[models.UniqueConstraint(fields=("organization","ends_at","kind"),name="unique_expiry_reminder")]}),
    ]
