"""
CAPTCHA Generation and Stateless HMAC Verification Utilities.
"""

import base64
import hashlib
import hmac
import secrets
import time
from typing import Dict, Optional

from captcha.image import ImageCaptcha

from .config import settings

# Exclude visually ambiguous characters (0, O, 1, I, l)
CAPTCHA_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


def generate_captcha_code(length: Optional[int] = None) -> str:
    """Generate a random uppercase alphanumeric CAPTCHA string."""
    code_length = length or settings.CAPTCHA_LENGTH
    return "".join(secrets.choice(CAPTCHA_ALPHABET) for _ in range(code_length))


def create_captcha_token(code: str, expires_in: Optional[int] = None) -> str:
    """Sign a CAPTCHA code and expiration timestamp using HMAC-SHA256."""
    ttl = expires_in or settings.CAPTCHA_EXPIRE_SECONDS
    expires_at = int(time.time()) + ttl
    nonce = secrets.token_hex(8)
    normalized_code = code.strip().upper()

    payload = f"{expires_at}:{nonce}:{normalized_code}"
    signature = hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    return f"{expires_at}.{nonce}.{signature}"


def generate_captcha() -> Dict[str, object]:
    """Generate a PNG CAPTCHA image (Base64 data URI) and its signed challenge token."""
    ttl = settings.CAPTCHA_EXPIRE_SECONDS
    code = generate_captcha_code()
    token = create_captcha_token(code, expires_in=ttl)

    image_generator = ImageCaptcha(width=160, height=56)
    image_bytes = image_generator.generate(code).getvalue()
    encoded_image = base64.b64encode(image_bytes).decode("ascii")

    return {
        "captcha_token": token,
        "image_base64": f"data:image/png;base64,{encoded_image}",
        "expires_in": ttl,
        "enabled": settings.CAPTCHA_ENABLED,
    }


def verify_captcha(captcha_token: Optional[str], captcha_code: Optional[str]) -> bool:
    """Verify user-submitted CAPTCHA answer against its signed challenge token."""
    if not settings.CAPTCHA_ENABLED:
        return True

    if not captcha_token or not captcha_code:
        return False

    parts = captcha_token.strip().split(".")
    if len(parts) != 3:
        return False

    expires_str, nonce, provided_sig = parts
    try:
        expires_at = int(expires_str)
    except ValueError:
        return False

    if int(time.time()) > expires_at:
        return False

    normalized_code = captcha_code.strip().upper()
    if not normalized_code:
        return False

    payload = f"{expires_at}:{nonce}:{normalized_code}"
    expected_sig = hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(provided_sig, expected_sig)