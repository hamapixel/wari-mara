import uuid
import django.db.models.deletion
from django.db import migrations,models

class Migration(migrations.Migration):
    dependencies=[("organizations","0002_existing_accounts")]
    operations=[
        migrations.AddField(model_name="organizationevent",name="kiosk_context",field=models.UUIDField(blank=True,null=True)),
        migrations.CreateModel(name="Kiosk",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("number",models.PositiveIntegerField(editable=False)),("name",models.CharField(max_length=120)),
            ("location",models.CharField(blank=True,max_length=180)),("active",models.BooleanField(default=True)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("organization",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="kiosks",to="organizations.organization")),
        ],options={"ordering":["number"],"constraints":[models.UniqueConstraint(fields=("organization","number"),name="org_unique_kiosk_number"),models.UniqueConstraint(fields=("organization","name"),name="org_unique_kiosk_name"),models.CheckConstraint(condition=models.Q(number__gt=0),name="kiosk_positive_number")]}),
        migrations.CreateModel(name="KioskAssignment",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("assigned_at",models.DateTimeField(auto_now_add=True)),
            ("kiosk",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="assignments",to="organizations.kiosk")),
            ("member",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="kiosk_assignments",to="organizations.membership")),
        ],options={"constraints":[models.UniqueConstraint(fields=("kiosk","member"),name="unique_kiosk_assignment")]}),
    ]
