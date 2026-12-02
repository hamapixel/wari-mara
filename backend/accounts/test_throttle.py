from unittest.mock import patch
from redis.exceptions import RedisError
from accounts.throttle import allow_attempt

class CounterRedis:
    def __init__(self):
        self.counts={}
    def __enter__(self):
        return self
    def __exit__(self,*args):
        pass
    def eval(self,script,numkeys,key,ttl):
        assert ttl==300
        self.counts[key]=self.counts.get(key,0)+1
        return self.counts[key]

def test_professional_actions_are_independent_from_authentication():
    with patch("accounts.throttle.Redis.from_url",return_value=CounterRedis()):
        for _ in range(8):
            assert allow_attempt("login","proxy","founder") is True
        assert allow_attempt("login","proxy","founder") is False
        for _ in range(120):
            assert allow_attempt("org-write","proxy","founder") is True
        assert allow_attempt("org-write","proxy","founder") is False
        assert allow_attempt("org-write","proxy","other-founder") is True
        for _ in range(30):
            assert allow_attempt("org-employee-create","proxy","founder") is True
        assert allow_attempt("org-employee-create","proxy","founder") is False
        for _ in range(10):
            assert allow_attempt("org-employee-reset","proxy","founder") is True
        assert allow_attempt("org-employee-reset","proxy","founder") is False
        assert allow_attempt("phone-confirm","proxy","founder") is True

def test_professional_peer_limit_remains_bounded():
    with patch("accounts.throttle.Redis.from_url",return_value=CounterRedis()):
        for i in range(150):
            assert allow_attempt("org-employee-create","proxy",str(i)) is True
        assert allow_attempt("org-employee-create","proxy","new-founder") is False

def test_professional_rate_limit_fails_closed_when_redis_unavailable():
    with patch("accounts.throttle.Redis.from_url",side_effect=RedisError("unavailable")):
        assert allow_attempt("org-write","proxy","founder") is None
        assert allow_attempt("org-employee-create","proxy","founder") is None
