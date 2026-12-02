import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("accounts", "0002_accountprofile")]
    operations = [
        migrations.CreateModel(
            name="AccountSecurity",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("verified_phone", models.CharField(blank=True, max_length=16)),
                ("verified_email", models.EmailField(blank=True, max_length=254)),
                ("totp_nonce", models.CharField(blank=True, max_length=64)),
                ("enrollment_nonce", models.CharField(blank=True, max_length=64)),
                ("enrollment_expires", models.DateTimeField(blank=True, null=True)),
                ("last_totp_step", models.BigIntegerField(default=-1)),
                ("user", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="security", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name="AccountChallenge",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("purpose", models.CharField(max_length=16)),
                ("destination", models.CharField(max_length=254)),
                ("digest", models.CharField(max_length=64)),
                ("expires_at", models.DateTimeField()),
                ("attempts", models.PositiveSmallIntegerField(default=0)),
                ("used", models.BooleanField(default=False)),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
            ],
            options={"constraints": [models.UniqueConstraint(fields=("user", "purpose"), name="unique_account_challenge")]},
        ),
    ]
