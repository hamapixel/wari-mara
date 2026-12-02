import uuid
from django.conf import settings
from django.db import models, transaction, router
from django.db.models import Max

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
    number = models.PositiveIntegerField(null=True,blank=True,editable=False)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["organization", "user"], name="org_unique_member"),
            models.UniqueConstraint(fields=["organization","number"],name="org_unique_employee_number"),
            models.CheckConstraint(condition=models.Q(number__isnull=True)|models.Q(number__gt=0),name="employee_positive_number")]

    @property
    def reference(self):
        return f"EMP-{self.number:04d}" if self.number is not None else None

    def save(self,*args,**kwargs):
        if self._state.adding and self.number is None:
            db=kwargs.get("using") or router.db_for_write(type(self),instance=self)
            with transaction.atomic(using=db):
                org=Organization.objects.using(db).select_for_update().get(pk=self.organization_id)
                if self.user_id!=org.founder_id:
                    self.number=(Membership.objects.using(db).filter(organization=org).aggregate(n=Max("number"))["n"] or 0)+1
                return super().save(*args,**kwargs)
        return super().save(*args,**kwargs)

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

class MobileMoneyAccount(models.Model):
    class Operator(models.TextChoices):
        ORANGE = "orange", "Orange Money"
        MOOV = "moov", "Moov Money"
        WAVE = "wave", "Wave"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kiosk = models.ForeignKey(Kiosk,on_delete=models.PROTECT,related_name="mobile_accounts")
    operator = models.CharField(max_length=12,choices=Operator.choices)
    phone = models.CharField(max_length=16)
    initial_balance = models.PositiveBigIntegerField()
    original_balance = models.PositiveBigIntegerField()
    number = models.PositiveIntegerField(editable=False)
    active = models.BooleanField(default=True)
    version = models.PositiveIntegerField(default=0)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["kiosk__number","number"]
        constraints = [
            models.UniqueConstraint(fields=["kiosk","number"],name="unique_kiosk_mobile_number"),
            models.UniqueConstraint(fields=["kiosk","operator","phone"],name="unique_kiosk_mobile_phone"),
            models.CheckConstraint(condition=models.Q(number__gt=0),name="mobile_positive_number"),
            models.CheckConstraint(condition=models.Q(original_balance__gte=0,original_balance__lte=999999999999),name="mobile_original_balance_range"),
            models.CheckConstraint(condition=models.Q(operator__in=["orange","moov","wave"]),name="mobile_valid_operator"),
            models.CheckConstraint(condition=models.Q(initial_balance__gte=0,initial_balance__lte=999999999999),name="mobile_initial_balance_range"),
        ]


    @property
    def reference(self):
        return f"MM-{self.kiosk.reference}-{self.number:04d}"

class MobileMoneyChange(models.Model):
    account = models.ForeignKey(MobileMoneyAccount,on_delete=models.PROTECT,related_name="changes")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    action = models.CharField(max_length=12,choices=[("correction","Correction"),("disable","Désactivation"),("enable","Réactivation")])
    before_balance = models.PositiveBigIntegerField()
    after_balance = models.PositiveBigIntegerField()
    before_active = models.BooleanField()
    after_active = models.BooleanField()
    reason = models.CharField(max_length=300)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at","-id"]
