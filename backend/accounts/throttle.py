import hashlib
from django.conf import settings
from redis import Redis
from redis.exceptions import RedisError

# Atomic fixed-window increment/expiry. Never trust client-supplied forwarding headers.
SCRIPT = """
local n = redis.call('INCR', KEYS[1])
if n == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
return n
"""

def allow_attempt(action, peer, identity=""):
    buckets = [(f"{action}:peer:{peer}", 60 if action == "login" else 15)]
    if identity:
        buckets.append((f"{action}:identity:{identity}", 8))
    try:
        with Redis.from_url(settings.REDIS_URL, socket_connect_timeout=2, socket_timeout=2) as client:
            for bucket, limit in buckets:
                digest = hashlib.sha256(bucket.encode()).hexdigest()
                if int(client.eval(SCRIPT, 1, "warimara:auth:" + digest, 300)) > limit:
                    return False
    except RedisError:
        # Fail closed rather than silently disabling brute-force protection.
        return None
    return True
