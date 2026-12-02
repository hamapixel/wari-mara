from django.db import migrations,models
class Migration(migrations.Migration):
    dependencies=[("accounts","0004_session_generation")]
    operations=[
        migrations.AlterField(model_name="accountprofile",name="kind",field=models.CharField(choices=[("independent","Agent indépendant"),("owner","Propriétaire"),("employee","Employé")],max_length=20)),
        migrations.AddField(model_name="accountprofile",name="contact_phone",field=models.CharField(blank=True,max_length=16)),
        migrations.AddField(model_name="accountprofile",name="temporary_until",field=models.DateTimeField(blank=True,null=True)),
    ]
