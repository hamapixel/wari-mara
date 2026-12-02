import io
from urllib.parse import urlsplit, parse_qs, unquote
from types import SimpleNamespace
from unittest.mock import patch
from platform_admin.qr import enrollment_uri, terminal_qr, show_enrollment

def test_uri_compatible_with_authenticator():
    parsed=urlsplit(enrollment_uri("+22370000000","TESTKEY123"))
    assert parsed.scheme=="otpauth" and parsed.netloc=="totp"
    assert unquote(parsed.path)=="/WariMara Admin:+22370000000"
    assert parse_qs(parsed.query)=={"secret":["TESTKEY123"],"issuer":["WariMara Admin"],"algorithm":["SHA1"],"digits":["6"],"period":["30"]}

def test_terminal_qr_has_explicit_colors_and_no_cleartext():
    uri=enrollment_uri("+22370000000","TESTKEY123")
    qr=terminal_qr(uri)
    assert "▀" in qr and "\x1b[0m" in qr
    assert "TESTKEY123" not in qr and "otpauth:" not in qr
    assert len(qr.splitlines())>10

def test_enrollment_default_qr_and_manual_fallback():
    user=SimpleNamespace(pk="dummy",username="+22370000000")
    with patch("platform_admin.qr.enrollment_key",return_value="TESTKEY123"):
        out=io.StringIO()
        show_enrollment(out,user,"nonce")
        assert "Scanner un code QR" in out.getvalue() and "TESTKEY123" not in out.getvalue()
        out=io.StringIO()
        show_enrollment(out,user,"nonce",manual=True)
        assert "TESTKEY123" in out.getvalue()
