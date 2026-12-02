from django.db import migrations

def backfill(apps, schema_editor):
    Profile = apps.get_model("accounts", "AccountProfile")
    Organization = apps.get_model("organizations", "Organization")
    Membership = apps.get_model("organizations", "Membership")
    for profile in Profile.objects.select_related("user").iterator():
        if profile.user.is_staff or profile.user.is_superuser:
            continue
        org, _ = Organization.objects.get_or_create(founder_id=profile.user_id, defaults={"name":profile.activity_name,"kind":profile.kind})
        Membership.objects.get_or_create(organization_id=org.pk, user_id=profile.user_id)

class Migration(migrations.Migration):
    dependencies = [("organizations", "0001_initial")]
    operations = [migrations.RunPython(backfill, migrations.RunPython.noop)]
