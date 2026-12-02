"""Separate platform factor secret; never change customer TOTP keys."""
import base64
import hashlib
import hmac
import struct
import time
from django.conf import settings
from accounts.security import security_state

def configured():
    key = settings.PLATFORM_FACTOR_KEY
    return len(key) >= 43 and key not in {settings.SECRET_KEY, settings.AUTH_FACTOR_KEY}

def seed(user_id, nonce):
    if not configured():
        raise ValueError("Platform factor key not configured.")
    return hmac.new(settings.PLATFORM_FACTOR_KEY.encode(), f"platform:totp:v1:{user_id}:{nonce}".encode(), hashlib.sha256).digest()[:20]

def enrollment_key(user_id, nonce):
    return base64.b32encode(seed(user_id, nonce)).decode("ascii")

def code_at(user_id, nonce, step):
    digest = hmac.new(seed(user_id, nonce), struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 15
    return f"{(struct.unpack('>I',digest[offset:offset+4])[0] & 0x7fffffff)%1000000:06d}"

def match_step(user_id, nonce, code, last=-1):
    if not isinstance(code,str) or len(code)!=6 or not code.isascii() or not code.isdigit():
        return None
    now = int(time.time())//30
    for step in (now,now-1,now+1):
        if step>last and hmac.compare_digest(code_at(user_id,nonce,step),code):
            return step
    return None

def allowed_user(user):
    return bool(user.is_authenticated and user.is_active and user.is_staff and user.is_superuser)

def admin_session(request):
    if not configured() or not allowed_user(request.user):
        return False
    state = security_state(request.user)
    issued = request.session.get("platform_issued")
    return bool(request.session.get("portal_realm")=="platform" and state and state.totp_nonce and request.session.get("platform_nonce")==state.totp_nonce
                and type(issued) is int and 0<=int(time.time())-issued<1800)
