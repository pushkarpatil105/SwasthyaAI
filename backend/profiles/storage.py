"""
Private local storage adapter for development.

Files are stored under `settings.PRIVATE_STORAGE_ROOT` with `base_url=None`
so Django never generates or exposes public URLs. In production, configure
private persistent object storage (such as a private Supabase Storage bucket).
"""

import uuid
from pathlib import Path

from django.conf import settings
from django.core.files.storage import FileSystemStorage

private_document_storage = FileSystemStorage(
    location=settings.PRIVATE_STORAGE_ROOT,
    base_url=None,
)


def doctor_document_upload_path(instance, filename: str) -> str:
    """Store each document under an unguessable UUID filename per doctor."""
    ext = Path(filename).suffix.lower()
    if ext not in {".pdf", ".jpg", ".jpeg", ".png"}:
        ext = ".bin"
    return f"doctor_documents/doctor_{instance.doctor_profile_id}/{uuid.uuid4().hex}{ext}"
