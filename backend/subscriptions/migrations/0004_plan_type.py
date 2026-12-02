from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies=[("subscriptions","0003_receipt_reference")]
    operations=[
        migrations.AddField(model_name="plan",name="trial_only",field=models.BooleanField(default=False)),
        migrations.RemoveConstraint(model_name="plan",name="plan_positive_prices"),
        migrations.AddConstraint(model_name="plan",constraint=models.CheckConstraint(condition=models.Q(trial_only=False,monthly_price__gt=0,annual_price__gt=0)|models.Q(trial_only=True,monthly_price=0,annual_price=0),name="plan_prices_by_type")),
    ]
