import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

class Migration(migrations.Migration):
    initial = True
    dependencies = [("accounts", "0003_security")]
    operations = [
        migrations.CreateModel(name="Organization", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("name", models.CharField(max_length=120)),
            ("kind", models.CharField(choices=[("independent", "Agent indépendant"), ("owner", "Propriétaire")], max_length=20)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("founder", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="founded_organization", to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.CreateModel(name="Role", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("name", models.CharField(max_length=80)),
            ("permissions", models.JSONField(default=list)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("organization", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="roles", to="organizations.organization")),
        ], options={"constraints":[models.UniqueConstraint(fields=("organization","name"), name="org_unique_role_name")]}),
        migrations.CreateModel(name="Membership", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("active", models.BooleanField(default=True)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("organization", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="memberships", to="organizations.organization")),
            ("user", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="memberships", to=settings.AUTH_USER_MODEL)),
            ("role", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="organizations.role")),
        ], options={"constraints":[models.UniqueConstraint(fields=("organization","user"), name="org_unique_member")]}),
        migrations.CreateModel(name="Invitation", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("phone", models.CharField(max_length=16)),
            ("digest", models.CharField(max_length=64, unique=True)),
            ("expires_at", models.DateTimeField()),
            ("consumed", models.BooleanField(default=False)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("organization", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="invitations", to="organizations.organization")),
            ("role", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="organizations.role")),
        ]),
        migrations.CreateModel(name="OrganizationEvent", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("action", models.CharField(max_length=40)),
            ("target", models.UUIDField()),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("actor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
            ("organization", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="events", to="organizations.organization")),
        ]),
    ]
