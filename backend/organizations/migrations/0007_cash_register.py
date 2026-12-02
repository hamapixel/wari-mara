import uuid
from django.conf import settings
from django.db import migrations,models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("organizations","0006_mobile_money_management"),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[
        migrations.CreateModel(name="CashSession",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("business_date",models.DateField()),
            ("opened_at",models.DateTimeField(auto_now_add=True)),
            ("opening_amount",models.PositiveBigIntegerField()),
            ("opening_note",models.CharField(max_length=300,blank=True)),
            ("version",models.PositiveIntegerField(default=0)),
            ("closed_at",models.DateTimeField(null=True,blank=True)),
            ("expected_close",models.PositiveBigIntegerField(null=True,blank=True)),
            ("counted_close",models.PositiveBigIntegerField(null=True,blank=True)),
            ("closing_counts",models.JSONField(default=dict)),
            ("closing_note",models.CharField(max_length=300,blank=True)),
            ("approved_at",models.DateTimeField(null=True,blank=True)),
            ("approval_note",models.CharField(max_length=300,blank=True)),
            ("kiosk",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="cash_sessions",to="organizations.kiosk")),
            ("opened_by",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="+",to=settings.AUTH_USER_MODEL)),
            ("closed_by",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="+",to=settings.AUTH_USER_MODEL,null=True,blank=True)),
            ("approved_by",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="+",to=settings.AUTH_USER_MODEL,null=True,blank=True)),
        ],options={"ordering":["-business_date","-opened_at"],"constraints":[
            models.UniqueConstraint(fields=["kiosk","business_date"],name="cash_one_session_per_day"),
            models.UniqueConstraint(fields=["kiosk"],condition=models.Q(closed_at__isnull=True),name="cash_one_open_per_kiosk"),
            models.CheckConstraint(condition=models.Q(opening_amount__lte=999999999999),name="cash_opening_range"),
            models.CheckConstraint(condition=models.Q(closed_at__isnull=True,closed_by__isnull=True,expected_close__isnull=True,counted_close__isnull=True)|models.Q(closed_at__isnull=False,closed_by__isnull=False,expected_close__isnull=False,counted_close__isnull=False),name="cash_close_complete"),
            models.CheckConstraint(condition=models.Q(approved_at__isnull=True,approved_by__isnull=True)|models.Q(approved_at__isnull=False,approved_by__isnull=False,closed_at__isnull=False),name="cash_approval_complete"),
        ]}),
        migrations.CreateModel(name="CashEntry",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("direction",models.CharField(max_length=3,choices=[("in","Entrée"),("out","Sortie")])),
            ("amount",models.PositiveBigIntegerField()),
            ("reason",models.CharField(max_length=300)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("session",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="entries",to="organizations.cashsession")),
            ("actor",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
        ],options={"ordering":["-created_at","-id"],"constraints":[
            models.CheckConstraint(condition=models.Q(direction__in=["in","out"]),name="cash_entry_direction"),
            models.CheckConstraint(condition=models.Q(amount__gt=0,amount__lte=999999999999),name="cash_entry_amount"),
        ]}),
    ]
