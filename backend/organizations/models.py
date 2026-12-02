import uuid
from django.conf import settings
from django.db import models

class Organization(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    founder = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="founded_organization")
    name = models.CharField(max_length=120)
    kind = models.CharField(max_length=20, choices=[("independent", "Agent indépendant"), ("owner", "Propriétaire")])
    created_at = models.DateTimeField(auto_now_add=True)

class Role(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name="roles")
    name = models.CharField(max_length=80)
    permissions = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["organization", "name"], name="org_unique_role_name")]

class Membership(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="memberships")
    role = models.ForeignKey(Role, null=True, blank=True, on_delete=models.PROTECT)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["organization", "user"], name="org_unique_member")]

class Invitation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name="invitations")
    role = models.ForeignKey(Role, on_delete=models.PROTECT)
    phone = models.CharField(max_length=16)
    digest = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    consumed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

class OrganizationEvent(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=40)
    target = models.UUIDField()
    kiosk_context = models.UUIDField(null=True,blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

class Kiosk(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(Organization,on_delete=models.PROTECT,related_name="kiosks")
    number = models.PositiveIntegerField(editable=False)
    name = models.CharField(max_length=120)
    location = models.CharField(max_length=180,blank=True)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["organization","number"],name="org_unique_kiosk_number"),
            models.UniqueConstraint(fields=["organization","name"],name="org_unique_kiosk_name"),
            models.CheckConstraint(condition=models.Q(number__gt=0),name="kiosk_positive_number"),
        ]
        ordering = ["number"]

    @property
    def reference(self):
        return f"K-{self.number:04d}"

class KioskAssignment(models.Model):
    kiosk = models.ForeignKey(Kiosk,on_delete=models.PROTECT,related_name="assignments")
    member = models.ForeignKey(Membership,on_delete=models.PROTECT,related_name="kiosk_assignments")
    assigned_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["kiosk","member"],name="unique_kiosk_assignment")]
