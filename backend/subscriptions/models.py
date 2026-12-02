import uuid
from django.conf import settings
from django.db import models

class Plan(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=80, unique=True)
    monthly_price = models.PositiveIntegerField()
    annual_price = models.PositiveIntegerField()
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(monthly_price__gt=0, annual_price__gt=0),name="plan_positive_prices")
        ]

class CashReceipt(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    request_id = models.UUIDField(unique=True, editable=False)
    organization = models.ForeignKey("organizations.Organization",on_delete=models.PROTECT,related_name="cash_receipts")
    plan = models.ForeignKey(Plan,on_delete=models.PROTECT)
    plan_name = models.CharField(max_length=80)
    months = models.PositiveSmallIntegerField()
    amount = models.PositiveIntegerField()
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name="+")
    received_at = models.DateTimeField(auto_now_add=True,db_index=True)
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
