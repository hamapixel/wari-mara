from django.conf import settings
from django.db import models

class PlatformEvent(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT)
    action = models.CharField(max_length=40)
    target = models.UUIDField(null=True, blank=True)
    reason = models.CharField(max_length=240, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]

class CustomerReview(models.Model):
    customer = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="platform_review")
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    status = models.CharField(max_length=20, choices=[("pending","En attente"),("approved","Approuvé"),("rejected","À corriger")], default="pending")
    reason = models.CharField(max_length=240)
    updated_at = models.DateTimeField(auto_now=True)

class NotificationRead(models.Model):
    administrator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    event = models.ForeignKey(PlatformEvent, on_delete=models.CASCADE)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["administrator","event"],name="platform_notification_read_unique")]

class AdminPreference(models.Model):
    administrator = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    theme = models.CharField(max_length=10, choices=[("light","Clair"),("dark","Sombre"),("system","Système")], default="system")

class PlatformSettings(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    support_email = models.EmailField(blank=True)
    support_phone = models.CharField(max_length=16, blank=True)
    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(id=1),name="platform_settings_singleton")]
