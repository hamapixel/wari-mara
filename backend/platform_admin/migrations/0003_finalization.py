import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies=[("platform_admin","0002_event_target"),("accounts","0004_session_generation")]
    operations=[
        migrations.CreateModel(name="CustomerReview",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("status",models.CharField(choices=[("pending","En attente"),("approved","Approuvé"),("rejected","À corriger")],default="pending",max_length=20)),
            ("reason",models.CharField(max_length=240)),
            ("updated_at",models.DateTimeField(auto_now=True)),
            ("customer",models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,related_name="platform_review",to=settings.AUTH_USER_MODEL)),
            ("reviewer",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="+",to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.CreateModel(name="NotificationRead",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("administrator",models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,to=settings.AUTH_USER_MODEL)),
            ("event",models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,to="platform_admin.platformevent")),
        ],options={"constraints":[models.UniqueConstraint(fields=("administrator","event"),name="platform_notification_read_unique")]}),
        migrations.CreateModel(name="AdminPreference",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("theme",models.CharField(choices=[("light","Clair"),("dark","Sombre"),("system","Système")],default="system",max_length=10)),
            ("administrator",models.OneToOneField(on_delete=django.db.models.deletion.CASCADE,to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.CreateModel(name="PlatformSettings",fields=[
            ("id",models.PositiveSmallIntegerField(default=1,editable=False,primary_key=True,serialize=False)),
            ("support_email",models.EmailField(blank=True,max_length=254)),
            ("support_phone",models.CharField(blank=True,max_length=16)),
        ],options={"constraints":[models.CheckConstraint(condition=models.Q(id=1),name="platform_settings_singleton")]}),
    ]
