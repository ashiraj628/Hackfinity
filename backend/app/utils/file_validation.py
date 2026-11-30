from pathlib import Path
import uuid
from fastapi import HTTPException, status

ALLOWED_EXTENSIONS: dict[str, set[str]] = {
    ".pdf": {"application/pdf"},
    ".png": {"image/png"},
    ".jpg": {"image/jpeg"},
    ".jpeg": {"image/jpeg"},
}


def detect_mime_from_magic(content: bytes) -> str | None:
    """Detect actual file type from leading magic bytes."""
    if len(content) < 4:
        return None
    if content.startswith(b"%PDF-"):
        return "application/pdf"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    return None


def validate_upload_file(
    filename: str | None,
    declared_mime: str | None,
    content: bytes,
    max_size_bytes: int,
) -> tuple[str, str, str]:
    """Validate extension, size, and magic bytes; return (safe_original_name, detected_mime, storage_key)."""
    if not filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename is required",
        )

    safe_original_name = Path(filename).name
    ext = Path(safe_original_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type. Allowed formats: PDF, PNG, JPG, JPEG.",
        )

    size = len(content)
    if size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if size > max_size_bytes:
        max_mb = max_size_bytes / (1024 * 1024)
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {max_mb:.1f} MB.",
        )

    detected_mime = detect_mime_from_magic(content)
    if detected_mime is None or detected_mime not in ALLOWED_EXTENSIONS[ext]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Malformed file or file signature does not match its extension.",
        )

    if declared_mime and declared_mime not in {"application/octet-stream", *ALLOWED_EXTENSIONS[ext]}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Declared content type does not match allowed file format.",
        )

    storage_key = f"{uuid.uuid4().hex}{ext}"
    return safe_original_name, detected_mime, storage_key
