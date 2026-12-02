from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("platform_admin", "0001_initial")]
    operations = [
        migrations.AddField(model_name="platformevent",name="target",field=models.UUIDField(blank=True,null=True)),
        migrations.AddField(model_name="platformevent",name="reason",field=models.CharField(blank=True,default="",max_length=240)),
    ]
