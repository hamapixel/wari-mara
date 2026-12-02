"""Generate enrollment QR locally; never send a TOTP seed to an external service."""
from urllib.parse import quote, urlencode
import qrcode
from qrcode.constants import ERROR_CORRECT_M
from .security import enrollment_key

ISSUER = "WariMara Admin"

def enrollment_uri(phone, key):
    label = quote(ISSUER, safe="") + ":" + quote(phone, safe="")
    params = urlencode({"secret": key, "issuer": ISSUER, "algorithm": "SHA1", "digits": 6, "period": 30})
    return f"otpauth://totp/{label}?{params}"

def terminal_qr(uri):
    qr = qrcode.QRCode(error_correction=ERROR_CORRECT_M, border=4)
    qr.add_data(uri)
    qr.make(fit=True)
    matrix = qr.get_matrix()
    # Explicit black/white ANSI colors work on both light and dark terminal themes.
    # Two modules per character height, keeping the QR compact and square.
    if len(matrix) % 2:
        matrix.append([False] * len(matrix[0]))
    lines = []
    for top, bottom in zip(matrix[::2], matrix[1::2]):
        line = []
        last = None
        for a, b in zip(top, bottom):
            colors = (30 if a else 97, 40 if b else 107)
            if colors != last:
                line.append(f"\x1b[{colors[0]};{colors[1]}m")
                last = colors
            line.append("▀")
        lines.append("".join(line) + "\x1b[0m")
    return "\n".join(lines)

def show_enrollment(stdout, user, nonce, manual=False):
    key = enrollment_key(user.pk, nonce)
    if manual:
        stdout.write("Saisie manuelle : WariMara Admin, clé basée sur le temps (6 chiffres, 30 secondes).")
        stdout.write(key)
    else:
        stdout.write("Google Authenticator : + puis Scanner un code QR. Scannez ce QR privé depuis votre téléphone.")
        stdout.write(terminal_qr(enrollment_uri(user.username, key)))
        stdout.write("Si le scan ne fonctionne pas, annulez et relancez avec --manual.")
    stdout.write("Ne partagez jamais le QR, la clé ni une capture de cet écran.")
