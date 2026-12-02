from django.db import migrations, models
from django.utils import timezone
from zoneinfo import ZoneInfo

def backfill(apps, schema_editor):
    Receipt = apps.get_model("subscriptions", "CashReceipt")
    Sequence = apps.get_model("subscriptions", "ReceiptSequence")
    db = schema_editor.connection.alias
    counters = {}
    batch = []
    for receipt in Receipt.objects.using(db).order_by("received_at", "id").iterator(chunk_size=500):
        year = receipt.received_at.astimezone(ZoneInfo("Africa/Bamako")).year
        counters[year] = counters.get(year, 0) + 1
        receipt.reference = f"WM-{year}-{counters[year]:06d}"
        batch.append(receipt)
        if len(batch) == 500:
            Receipt.objects.using(db).bulk_update(batch, ["reference"])
            batch = []
    if batch:
        Receipt.objects.using(db).bulk_update(batch, ["reference"])
    Sequence.objects.using(db).bulk_create([Sequence(year=year,last_number=n) for year,n in counters.items()])

class Migration(migrations.Migration):
    dependencies=[("subscriptions","0002_finalization")]
    operations=[
        migrations.CreateModel(name="ReceiptSequence",fields=[
            ("year",models.PositiveSmallIntegerField(primary_key=True,serialize=False)),
            ("last_number",models.PositiveBigIntegerField(default=0)),
        ]),
        migrations.AddField(model_name="cashreceipt",name="reference",field=models.CharField(editable=False,max_length=32,null=True)),
        migrations.RunPython(backfill,migrations.RunPython.noop),
        migrations.AlterField(model_name="cashreceipt",name="reference",field=models.CharField(editable=False,max_length=32,unique=True)),
        migrations.AlterField(model_name="cashreceipt",name="received_at",field=models.DateTimeField(db_index=True,default=timezone.now,editable=False)),
    ]
