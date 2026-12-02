import uuid
from django.contrib.auth.models import AbstractUser
from django.db import models

class User(AbstractUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

class AccountProfile(models.Model):
    class Kind(models.TextChoices):
        INDEPENDENT = "independent", "Agent indépendant"
        OWNER = "owner", "Propriétaire"

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="account_profile")
    activity_name = models.CharField(max_length=120)
    kind = models.CharField(max_length=20, choices=Kind.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    # Self-declared account kind is not a permission or a verified identity.
    # Organizations, verification, roles and subscriptions are separate later phases.
