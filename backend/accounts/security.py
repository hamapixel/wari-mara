"""Challenge and RFC 6238 TOTP primitives; never persist a plaintext OTP or seed."""
import base64
import hashlib
import hmac
import secrets
import struct
import time
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from .models import AccountChallenge, AccountSecurity, User

def keyed(label):
    return hmac.new(settings.AUTH_FACTOR_KEY.encode(), label.encode(), hashlib.sha256).digest()

def challenge_digest(user_id, purpose, destination, code):
    return keyed(f"challenge:{user_id}:{purpose}:{destination}:{code}").hex()

@transaction.atomic
def issue_code(user, purpose, destination):
    # Serialize issuance and consumption on the user row.
    User.objects.select_for_update().get(pk=user.pk)
    code = f"{secrets.randbelow(100_000_000):08d}"
    AccountChallenge.objects.update_or_create(user=user, purpose=purpose, defaults={
        "destination": destination, "digest": challenge_digest(user.pk, purpose, destination, code),
        "expires_at": timezone.now()+timedelta(minutes=10), "attempts": 0, "used": False,
    })
    return code

def consume_code(user, purpose, destination, code):
    # Caller must hold user row lock inside an atomic transaction.
    entry = AccountChallenge.objects.select_for_update().filter(user=user, purpose=purpose).first()
    if not entry or entry.used or entry.attempts >= 5 or entry.expires_at <= timezone.now() or entry.destination != destination:
        return False
    entry.attempts += 1
    ok = hmac.compare_digest(entry.digest, challenge_digest(user.pk, purpose, destination, code))
    entry.used = ok or entry.attempts >= 5
    entry.save(update_fields=["attempts", "used"])
    return ok

def seed(user_id, nonce):
    return keyed(f"totp:v1:{user_id}:{nonce}")[:20]

def enrollment_key(user_id, nonce):
    return base64.b32encode(seed(user_id, nonce)).decode("ascii")

def totp_at(user_id, nonce, step):
    digest = hmac.new(seed(user_id, nonce), struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 15
    return f"{(struct.unpack('>I', digest[offset:offset+4])[0] & 0x7fffffff) % 1000000:06d}"

def match_step(user_id, nonce, code, last_step=-1):
    if len(code) != 6 or not code.isascii() or not code.isdigit():
        return None
    now_step = int(time.time()) // 30
    for step in (now_step, now_step-1, now_step+1):
        if step > last_step and hmac.compare_digest(totp_at(user_id, nonce, step), code):
            return step
    return None

def check_totp_locked(user, state, code):
    if not state or not state.totp_nonce:
        return True
    step = match_step(user.pk, state.totp_nonce, code, state.last_totp_step)
    if step is None:
        return False
    state.last_totp_step = step
    state.save(update_fields=["last_totp_step"])
    return True

def security_state(user):
    return AccountSecurity.objects.filter(user=user).first()

def has_mfa_session(request, state):
    return bool(state and state.totp_nonce and request.session.get("mfa_nonce") == state.totp_nonce)
