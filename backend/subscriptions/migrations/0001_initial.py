import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

class Migration(migrations.Migration):
    initial=True
    dependencies=[("organizations","0002_existing_accounts"),("platform_admin","0003_finalization")]
    operations=[
        migrations.CreateModel(name="Plan",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("name",models.CharField(max_length=80,unique=True)),
            ("monthly_price",models.PositiveIntegerField()),
            ("annual_price",models.PositiveIntegerField()),
            ("active",models.BooleanField(default=True)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
        ],options={"constraints":[models.CheckConstraint(condition=models.Q(monthly_price__gt=0,annual_price__gt=0),name="plan_positive_prices")]}),
        migrations.CreateModel(name="CashReceipt",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("request_id",models.UUIDField(editable=False,unique=True)),
            ("plan_name",models.CharField(max_length=80)),
            ("months",models.PositiveSmallIntegerField()),
            ("amount",models.PositiveIntegerField()),
            ("received_at",models.DateTimeField(auto_now_add=True,db_index=True)),
            ("organization",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="cash_receipts",to="organizations.organization")),
            ("plan",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="subscriptions.plan")),
            ("received_by",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="+",to=settings.AUTH_USER_MODEL)),
        ],options={"ordering":["-received_at","-id"],"constraints":[models.CheckConstraint(condition=models.Q(months__in=[1,12],amount__gt=0),name="cash_receipt_valid")]}),
        migrations.CreateModel(name="SubscriptionPeriod",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("starts_at",models.DateTimeField()),
            ("ends_at",models.DateTimeField(db_index=True)),
            ("activated_at",models.DateTimeField(auto_now_add=True)),
            ("organization",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="subscription_periods",to="organizations.organization")),
            ("receipt",models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,related_name="period",to="subscriptions.cashreceipt")),
            ("activated_by",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="+",to=settings.AUTH_USER_MODEL)),
        ],options={"ordering":["-ends_at","-id"],"constraints":[models.CheckConstraint(condition=models.Q(ends_at__gt=models.F("starts_at")),name="subscription_positive_period")]}),
    ]
