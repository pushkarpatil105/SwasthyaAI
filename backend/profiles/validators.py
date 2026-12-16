"""Validation helpers for profile fields and verification document uploads."""

import re
from datetime import date

from django.core.exceptions import ValidationError

MAX_DOCUMENT_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB

PHONE_REGEX = re.compile(r"^\+?[0-9\-\s()]{7,20}$")

# Magic-byte signatures for supported document types
ALLOWED_SIGNATURES = {
    "application/pdf": (b"%PDF-", {".pdf"}),
    "image/png": (b"\x89PNG\r\n\x1a\n", {".png"}),
    "image/jpeg": (b"\xff\xd8\xff", {".jpg", ".jpeg"}),
}


def validate_phone_number(value: str) -> str:
    cleaned = value.strip()
    if not PHONE_REGEX.match(cleaned):
        raise ValidationError("Enter a valid phone number (7 to 20 digits/characters).")
    return cleaned


def validate_date_of_birth(value: date) -> date:
    today = date.today()
    if value >= today:
        raise ValidationError("Date of birth must be in the past.")
    age = today.year - value.year - ((today.month, today.day) < (value.month, value.day))
    if age > 120:
        raise ValidationError("Date of birth is outside a valid human age range.")
    return value


def inspect_uploaded_document(uploaded_file) -> tuple[str, str]:
    """
    Validate file size and inspect magic bytes (not just filename extension).

    Returns:
        (detected_content_type, original_filename)
    """
    if uploaded_file.size > MAX_DOCUMENT_SIZE_BYTES:
        raise ValidationError("Document exceeds the maximum allowed size of 5 MB.")
    if uploaded_file.size == 0:
        raise ValidationError("Uploaded file is empty.")

    pos = uploaded_file.tell() if hasattr(uploaded_file, "tell") else 0
    header = uploaded_file.read(16)
    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(pos)

    original_name = getattr(uploaded_file, "name", "document")
    ext = "." + original_name.rsplit(".", 1)[-1].lower() if "." in original_name else ""

    for mime_type, (magic, valid_exts) in ALLOWED_SIGNATURES.items():
        if header.startswith(magic) and ext in valid_exts:
            return mime_type, original_name

    raise ValidationError(
        "Unsupported or mismatched file type. Only valid PDF, JPG, and PNG files are allowed."
    )
