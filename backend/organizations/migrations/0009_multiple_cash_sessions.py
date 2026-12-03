from django.db import migrations,models

class Migration(migrations.Migration):
    dependencies=[("organizations","0008_mobile_operations")]
    operations=[
        migrations.AddField(model_name="cashsession",name="session_number",field=models.PositiveIntegerField(default=1)),
        migrations.AddConstraint(model_name="cashsession",constraint=models.UniqueConstraint(fields=["kiosk","business_date","session_number"],name="cash_session_daily_number")),
        migrations.AddConstraint(model_name="cashsession",constraint=models.CheckConstraint(condition=models.Q(session_number__gt=0),name="cash_session_number_positive")),
        migrations.RemoveConstraint(model_name="cashsession",name="cash_one_session_per_day"),
        migrations.AlterModelOptions(name="cashsession",options={"ordering":["-business_date","-session_number","-opened_at"]}),
    ]
