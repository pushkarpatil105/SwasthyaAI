"""Validation and sanitization helpers for health record attachments (max 10 MB)."""

from pathlib import Path

from django.core.exceptions import ValidationError

MAX_ATTACHMENT_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB

ALLOWED_SIGNATURES = {
    "application/pdf": (b"%PDF-", {".pdf"}),
    "image/png": (b"\x89PNG\r\n\x1a\n", {".png"}),
    "image/jpeg": (b"\xff\xd8\xff", {".jpg", ".jpeg"}),
}


def sanitize_filename(raw_name: str) -> str:
    """Strip directory components to prevent path traversal."""
    base = Path(raw_name or "attachment").name
    return base[:255] or "attachment"


def inspect_attachment_file(uploaded_file) -> tuple[str, str]:
    """
    Validate file size (<= 10 MB), extension, and magic-byte signature.

    Returns:
        (detected_content_type, sanitized_original_filename)
    """
    if uploaded_file.size > MAX_ATTACHMENT_SIZE_BYTES:
        raise ValidationError("Attachment exceeds the maximum allowed size of 10 MB.")
    if uploaded_file.size == 0:
        raise ValidationError("Uploaded file is empty.")

    pos = uploaded_file.tell() if hasattr(uploaded_file, "tell") else 0
    header = uploaded_file.read(16)
    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(pos)

    clean_name = sanitize_filename(getattr(uploaded_file, "name", "attachment"))
    ext = "." + clean_name.rsplit(".", 1)[-1].lower() if "." in clean_name else ""

    for mime_type, (magic, valid_exts) in ALLOWED_SIGNATURES.items():
        if header.startswith(magic) and ext in valid_exts:
            return mime_type, clean_name

    raise ValidationError(
        "Unsupported or invalid file format. Only valid PDF, JPG, JPEG, and PNG files are allowed."
    )
