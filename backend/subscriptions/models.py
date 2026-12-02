import uuid
from django.conf import settings
from django.db import models, transaction
from django.utils import timezone
from zoneinfo import ZoneInfo

class Plan(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=80, unique=True)
    max_employees = models.PositiveIntegerField(null=True, blank=True)
    max_kiosks = models.PositiveIntegerField(null=True, blank=True)
    max_roles = models.PositiveIntegerField(null=True, blank=True)
    trial_only = models.BooleanField(default=False)
    monthly_price = models.PositiveIntegerField()
    annual_price = models.PositiveIntegerField()
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(trial_only=False,monthly_price__gt=0,annual_price__gt=0)|models.Q(trial_only=True,monthly_price=0,annual_price=0),name="plan_prices_by_type")
        ]

class ReceiptSequence(models.Model):
    year = models.PositiveSmallIntegerField(primary_key=True)
    last_number = models.PositiveBigIntegerField(default=0)

class CashReceipt(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    request_id = models.UUIDField(unique=True, editable=False)
    reference = models.CharField(max_length=32, unique=True, editable=False)
    organization = models.ForeignKey("organizations.Organization",on_delete=models.PROTECT,related_name="cash_receipts")
    plan = models.ForeignKey(Plan,on_delete=models.PROTECT)
    plan_name = models.CharField(max_length=80)
    months = models.PositiveSmallIntegerField()
    amount = models.PositiveIntegerField()
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name="+")
    received_at = models.DateTimeField(default=timezone.now,editable=False,db_index=True)

    def save(self, *args, **kwargs):
        if self._state.adding and not self.reference:
            from django.db import router
            db = kwargs.get("using") or router.db_for_write(type(self), instance=self)
            year = self.received_at.astimezone(ZoneInfo("Africa/Bamako")).year
            with transaction.atomic(using=db):
                counter, _ = ReceiptSequence.objects.using(db).select_for_update().get_or_create(year=year)
                counter.last_number += 1
                counter.save(using=db, update_fields=["last_number"])
                self.reference = f"WM-{year}-{counter.last_number:06d}"
                return super().save(*args, **kwargs)
        return super().save(*args, **kwargs)

    class Meta:
        ordering = ["-received_at","-id"]
        constraints = [
            models.CheckConstraint(condition=models.Q(months__in=[1,12],amount__gt=0),name="cash_receipt_valid")
        ]

class SubscriptionPeriod(models.Model):
    id = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    organization = models.ForeignKey("organizations.Organization",on_delete=models.PROTECT,related_name="subscription_periods")
    receipt = models.OneToOneField(CashReceipt,on_delete=models.PROTECT,related_name="period")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(db_index=True)
    activated_by = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name="+")
    activated_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-ends_at","-id"]
        constraints = [models.CheckConstraint(condition=models.Q(ends_at__gt=models.F("starts_at")),name="subscription_positive_period")]

class BillingPolicy(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True,default=1,editable=False)
    trial_days = models.PositiveSmallIntegerField(default=0)
    trial_plan = models.ForeignKey(Plan,null=True,blank=True,on_delete=models.PROTECT)

class Trial(models.Model):
    organization = models.OneToOneField("organizations.Organization",on_delete=models.PROTECT,related_name="trial")
    plan = models.ForeignKey(Plan,on_delete=models.PROTECT)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(db_index=True)
    granted_by = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    converted_at = models.DateTimeField(null=True,blank=True)

class CashRefund(models.Model):
    receipt = models.OneToOneField(CashReceipt,on_delete=models.PROTECT,related_name="refund")
    reason = models.CharField(max_length=240)
    amount = models.PositiveIntegerField()
    refunded_at = models.DateTimeField(auto_now_add=True,db_index=True)
    refunded_by = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)

class ExpiryReminder(models.Model):
    organization = models.ForeignKey("organizations.Organization",on_delete=models.PROTECT,related_name="expiry_reminders")
    ends_at = models.DateTimeField()
    kind = models.CharField(max_length=12)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["organization","ends_at","kind"],name="unique_expiry_reminder")]
