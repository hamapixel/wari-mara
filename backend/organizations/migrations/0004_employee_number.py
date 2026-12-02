from django.db import migrations,models

def backfill(apps,schema_editor):
    Member=apps.get_model("organizations","Membership")
    db=schema_editor.connection.alias
    counters={}
    batch=[]
    for m in Member.objects.using(db).exclude(user_id=models.F("organization__founder_id")).order_by("organization_id","created_at","id").iterator(chunk_size=500):
        counters[m.organization_id]=counters.get(m.organization_id,0)+1
        m.number=counters[m.organization_id]
        batch.append(m)
        if len(batch)>=500:
            Member.objects.using(db).bulk_update(batch,["number"])
            batch=[]
    if batch:Member.objects.using(db).bulk_update(batch,["number"])

class Migration(migrations.Migration):
    dependencies=[("organizations","0003_kiosks")]
    operations=[
        migrations.AddField(model_name="membership",name="number",field=models.PositiveIntegerField(null=True,blank=True,editable=False)),
        migrations.RunPython(backfill,migrations.RunPython.noop),
        migrations.AddConstraint(model_name="membership",constraint=models.UniqueConstraint(fields=("organization","number"),name="org_unique_employee_number")),
        migrations.AddConstraint(model_name="membership",constraint=models.CheckConstraint(condition=models.Q(number__isnull=True)|models.Q(number__gt=0),name="employee_positive_number")),
    ]
