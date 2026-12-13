"""Shared helpers for public links and QR codes."""

from io import BytesIO
import re
from uuid6 import uuid7

import qrcode


def public_slug(value: str, *, suffix: bool = True) -> str:
    normalized = re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")
    normalized = normalized or "public"
    if suffix:
        return f"{normalized[:96]}-{uuid7().hex[:8]}"
    return normalized[:120]


def qr_png(content: str, *, box_size: int = 10, border: int = 4) -> bytes:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=box_size,
        border=border,
    )
    qr.add_data(content)
    qr.make(fit=True)
    image = qr.make_image(fill_color="#0f172a", back_color="white")
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()
