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


class CashSession(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kiosk = models.ForeignKey(Kiosk,on_delete=models.PROTECT,related_name="cash_sessions")
    business_date = models.DateField()
    session_number = models.PositiveIntegerField(default=1)
    opened_by = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name="+")
    opened_at = models.DateTimeField(auto_now_add=True)
    opening_amount = models.PositiveBigIntegerField()
    opening_note = models.CharField(max_length=300,blank=True)
    version = models.PositiveIntegerField(default=0)
    closed_by = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name="+",null=True,blank=True)
    closed_at = models.DateTimeField(null=True,blank=True)
    expected_close = models.PositiveBigIntegerField(null=True,blank=True)
    counted_close = models.PositiveBigIntegerField(null=True,blank=True)
    closing_counts = models.JSONField(default=dict)
    closing_note = models.CharField(max_length=300,blank=True)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name="+",null=True,blank=True)
    approved_at = models.DateTimeField(null=True,blank=True)
    approval_note = models.CharField(max_length=300,blank=True)
    self_acknowledged = models.BooleanField(default=False)

    class Meta:
        ordering = ["-business_date","-session_number","-opened_at"]
        constraints = [
            models.UniqueConstraint(fields=["kiosk","business_date","session_number"],name="cash_session_daily_number"),
            models.CheckConstraint(condition=models.Q(session_number__gt=0),name="cash_session_number_positive"),
            models.UniqueConstraint(fields=["kiosk"],condition=models.Q(closed_at__isnull=True),name="cash_one_open_per_kiosk"),
            models.CheckConstraint(condition=models.Q(opening_amount__lte=999999999999),name="cash_opening_range"),
            models.CheckConstraint(condition=models.Q(closed_at__isnull=True,closed_by__isnull=True,expected_close__isnull=True,counted_close__isnull=True)|models.Q(closed_at__isnull=False,closed_by__isnull=False,expected_close__isnull=False,counted_close__isnull=False),name="cash_close_complete"),
            models.CheckConstraint(condition=models.Q(approved_at__isnull=True,approved_by__isnull=True)|models.Q(approved_at__isnull=False,approved_by__isnull=False,closed_at__isnull=False),name="cash_approval_complete"),
        ]

    @property
    def reference(self):
        return f"CA-{self.kiosk.reference}-{self.business_date:%Y%m%d}"+self.reference_suffix

    @property
    def reference_suffix(self):
        return "" if self.session_number==1 else f"-S{self.session_number:04d}"

class CashEntry(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(CashSession,on_delete=models.PROTECT,related_name="entries")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    direction = models.CharField(max_length=3,choices=[("in","Entrée"),("out","Sortie")])
    amount = models.PositiveBigIntegerField()
    reason = models.CharField(max_length=300)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at","-id"]
        constraints = [
            models.CheckConstraint(condition=models.Q(direction__in=["in","out"]),name="cash_entry_direction"),
            models.CheckConstraint(condition=models.Q(amount__gt=0,amount__lte=999999999999),name="cash_entry_amount"),
        ]


class MobileOperation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(CashSession,on_delete=models.PROTECT,related_name="mobile_operations")
    account = models.ForeignKey(MobileMoneyAccount,on_delete=models.PROTECT,related_name="operations")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    number = models.PositiveIntegerField()
    request_id = models.UUIDField()
    kind = models.CharField(max_length=12,choices=[("deposit","Dépôt"),("withdrawal","Retrait"),("commission","Commission créditée"),("reversal","Contrepassation")])
    amount = models.PositiveBigIntegerField()
    cash_delta = models.BigIntegerField()
    electronic_delta = models.BigIntegerField()
    cash_before = models.PositiveBigIntegerField()
    cash_after = models.PositiveBigIntegerField()
    electronic_before = models.PositiveBigIntegerField()
    electronic_after = models.PositiveBigIntegerField()
    client_name = models.CharField(max_length=120,blank=True)
    client_phone = models.CharField(max_length=20,blank=True)
    operator_reference = models.CharField(max_length=100,blank=True)
    reason = models.CharField(max_length=300,blank=True)
    cash_entry = models.OneToOneField(CashEntry,on_delete=models.PROTECT,related_name="mobile_operation",null=True,blank=True)
    reverses = models.OneToOneField("self",on_delete=models.PROTECT,related_name="reversal",null=True,blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at","-id"]
        constraints = [
            models.UniqueConstraint(fields=["session","number"],name="mobile_tx_session_number"),
            models.UniqueConstraint(fields=["session","request_id"],name="mobile_tx_request_id"),
            models.UniqueConstraint(fields=["account","operator_reference"],condition=~models.Q(operator_reference=""),name="mobile_tx_operator_reference"),
            models.CheckConstraint(condition=models.Q(number__gt=0,amount__gt=0,amount__lte=999999999999),name="mobile_tx_amount_number"),
            models.CheckConstraint(condition=models.Q(kind="reversal",reverses__isnull=False,operator_reference="")|models.Q(kind__in=["deposit","withdrawal","commission"],reverses__isnull=True),name="mobile_tx_kind_reference"),
            models.CheckConstraint(condition=models.Q(cash_delta=0,cash_entry__isnull=True)|(~models.Q(cash_delta=0)&models.Q(cash_entry__isnull=False)),name="mobile_tx_cash_link"),
            models.CheckConstraint(condition=models.Q(cash_after=models.F("cash_before")+models.F("cash_delta"),electronic_after=models.F("electronic_before")+models.F("electronic_delta")),name="mobile_tx_balance_math"),
        ]

    @property
    def reference(self):
        return self.format_reference(self.session,self.number)

    @staticmethod
    def format_reference(session,number):
        return f"TX-{session.kiosk.reference}-{session.business_date:%Y%m%d}{session.reference_suffix}-{number:04d}"


class FundingMovement(models.Model):
    id = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    organization = models.ForeignKey(Organization,on_delete=models.PROTECT,related_name="funding_movements")
    source_kiosk = models.ForeignKey(Kiosk,on_delete=models.PROTECT,related_name="funding_sent")
    destination_kiosk = models.ForeignKey(Kiosk,on_delete=models.PROTECT,related_name="funding_received")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    request_id = models.UUIDField()
    kind = models.CharField(max_length=24,choices=[("cash_supply","Apport d’espèces"),("electronic_supply","Achat de solde électronique"),("electronic_grant","Alimentation électronique du patron"),("cash_exchange","Conversion en espèces"),("cash_transfer","Transfert d’espèces"),("electronic_transfer","Transfert électronique")])
    amount = models.PositiveBigIntegerField()
    reason = models.CharField(max_length=300)
    external_reference = models.CharField(max_length=100,blank=True)
    source_account = models.ForeignKey(MobileMoneyAccount,on_delete=models.PROTECT,related_name="funding_debits",null=True,blank=True)
    destination_account = models.ForeignKey(MobileMoneyAccount,on_delete=models.PROTECT,related_name="funding_credits",null=True,blank=True)
    source_entry = models.OneToOneField(CashEntry,on_delete=models.PROTECT,related_name="funding_debit",null=True,blank=True)
    destination_entry = models.OneToOneField(CashEntry,on_delete=models.PROTECT,related_name="funding_credit",null=True,blank=True)
    balances = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at","-id"]
        constraints = [
            models.UniqueConstraint(fields=["organization","request_id"],name="funding_unique_request"),
            models.CheckConstraint(condition=models.Q(amount__gt=0,amount__lte=999999999999),name="funding_amount_range"),
            models.CheckConstraint(condition=(
                models.Q(kind="electronic_grant",source_account__isnull=True,destination_account__isnull=False,source_entry__isnull=True,destination_entry__isnull=True)|
                models.Q(kind="cash_supply",source_account__isnull=True,destination_account__isnull=True,source_entry__isnull=True,destination_entry__isnull=False)|
                models.Q(kind="electronic_supply",source_account__isnull=True,destination_account__isnull=False,source_entry__isnull=False,destination_entry__isnull=True)|
                models.Q(kind="cash_exchange",source_account__isnull=False,destination_account__isnull=True,source_entry__isnull=True,destination_entry__isnull=False)|
                models.Q(kind="cash_transfer",source_account__isnull=True,destination_account__isnull=True,source_entry__isnull=False,destination_entry__isnull=False)|
                models.Q(kind="electronic_transfer",source_account__isnull=False,destination_account__isnull=False,source_entry__isnull=True,destination_entry__isnull=True)
            ),name="funding_kind_legs"),
        ]

    @property
    def reference(self):
        return "RF-"+self.pk.hex.upper()


class DebtPayment(models.Model):
    id = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    operation = models.ForeignKey(MobileOperation,on_delete=models.PROTECT,related_name="debt_payments")
    entry = models.OneToOneField(CashEntry,on_delete=models.PROTECT,related_name="debt_payment")
    request_id = models.UUIDField(unique=True)
    amount = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at","-id"]
        constraints = [models.CheckConstraint(condition=models.Q(amount__gt=0,amount__lte=999999999999),name="debt_payment_amount")]


class OwnerSupply(models.Model):
    id = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    kiosk = models.ForeignKey(Kiosk,on_delete=models.PROTECT,related_name="owner_supplies")
    account = models.ForeignKey(MobileMoneyAccount,on_delete=models.PROTECT,null=True,blank=True)
    sender = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name="owner_supplies_sent")
    receiver = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,null=True,blank=True,related_name="owner_supplies_received")
    request_id = models.UUIDField(unique=True)
    amount = models.PositiveBigIntegerField()
    reason = models.CharField(max_length=300,blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    received_at = models.DateTimeField(null=True,blank=True)
    movement = models.OneToOneField(FundingMovement,on_delete=models.PROTECT,null=True,blank=True)
    cancelled_at = models.DateTimeField(null=True,blank=True)
    cancelled_by = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,null=True,blank=True,related_name="owner_supplies_cancelled")
    cancellation_reason = models.CharField(max_length=300,blank=True)

    class Meta:
        ordering = ["-created_at","-id"]
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0,amount__lte=999999999999),name="owner_supply_amount"),
            models.CheckConstraint(condition=models.Q(receiver__isnull=True,received_at__isnull=True,movement__isnull=True)|models.Q(receiver__isnull=False,received_at__isnull=False,movement__isnull=False),name="owner_supply_receipt"),
            models.CheckConstraint(condition=models.Q(cancelled_at__isnull=True,cancelled_by__isnull=True,cancellation_reason="")|(models.Q(cancelled_at__isnull=False,cancelled_by__isnull=False,received_at__isnull=True)&~models.Q(cancellation_reason="")),name="owner_supply_cancel"),
        ]

    @property
    def reference(self):
        return "AP-"+self.pk.hex.upper()


class DebtPaymentCorrection(models.Model):
    id = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    payment = models.OneToOneField(DebtPayment,on_delete=models.PROTECT,related_name="correction")
    entry = models.OneToOneField(CashEntry,on_delete=models.PROTECT,related_name="debt_correction")
    reason = models.CharField(max_length=300)
    created_at = models.DateTimeField(auto_now_add=True)
