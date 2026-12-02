import uuid
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.crypto import salted_hmac

class User(AbstractUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session_generation = models.CharField(max_length=64, blank=True, default="", editable=False)

    def _get_session_auth_hash(self, secret=None):
        if not self.session_generation:
            return super()._get_session_auth_hash(secret=secret)
        return salted_hmac("django.contrib.auth.models.AbstractBaseUser.get_session_auth_hash", self.password + ":" + self.session_generation, secret=secret, algorithm="sha256").hexdigest()

class AccountProfile(models.Model):
    class Kind(models.TextChoices):
        INDEPENDENT = "independent", "Agent indépendant"
        OWNER = "owner", "Propriétaire"
        EMPLOYEE = "employee", "Employé"

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="account_profile")
    activity_name = models.CharField(max_length=120)
    kind = models.CharField(max_length=20, choices=Kind.choices)
    contact_phone = models.CharField(max_length=16,blank=True)
    temporary_until = models.DateTimeField(null=True,blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    # Self-declared account kind is not a permission or a verified identity.
    # Organizations, verification, roles and subscriptions are separate later phases.

class AccountSecurity(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="security")
    verified_phone = models.CharField(max_length=16, blank=True)
    verified_email = models.EmailField(blank=True)
    totp_nonce = models.CharField(max_length=64, blank=True)
    enrollment_nonce = models.CharField(max_length=64, blank=True)
    enrollment_expires = models.DateTimeField(null=True, blank=True)
    last_totp_step = models.BigIntegerField(default=-1)

class AccountChallenge(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    purpose = models.CharField(max_length=16)
    destination = models.CharField(max_length=254)
    digest = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    used = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "purpose"], name="unique_account_challenge")]
