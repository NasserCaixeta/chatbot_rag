import hashlib
import os
import zipfile
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile

from chatbot_rag.config import get_settings


class UnsupportedDocument(Exception):
    pass


class DocumentTooLarge(Exception):
    pass


@dataclass(frozen=True)
class ValidatedDocument:
    media_type: str
    extension: str


@dataclass(frozen=True)
class StoredUpload:
    temporary_path: Path
    original_name: str
    media_type: str
    extension: str
    size_bytes: int
    sha256: str


def validate_document(*, filename: str, content: bytes) -> ValidatedDocument:
    extension = Path(filename).suffix.casefold()
    if extension == ".pdf" and content.startswith(b"%PDF-"):
        return ValidatedDocument("application/pdf", extension)
    if extension == ".docx" and _is_docx(content):
        return ValidatedDocument(
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            extension,
        )
    if extension in {".txt", ".md", ".markdown", ".html", ".htm"}:
        try:
            content.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise UnsupportedDocument("text files must use UTF-8") from error
        if extension in {".md", ".markdown"}:
            media_type = "text/markdown"
        elif extension in {".html", ".htm"}:
            media_type = "text/html"
        else:
            media_type = "text/plain"
        return ValidatedDocument(media_type, extension)
    raise UnsupportedDocument("supported formats are PDF, DOCX, TXT, Markdown, and HTML")


def _is_docx(content: bytes) -> bool:
    try:
        with zipfile.ZipFile(BytesIO(content)) as archive:
            names = set(archive.namelist())
        return "[Content_Types].xml" in names and "word/document.xml" in names
    except (zipfile.BadZipFile, OSError):
        return False


async def store_temporary(upload: UploadFile) -> StoredUpload:
    settings = get_settings()
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    temporary_path = upload_dir / f".{uuid4()}.upload"
    digest = hashlib.sha256()
    size = 0
    sample = bytearray()
    try:
        with temporary_path.open("xb") as destination:
            while chunk := await upload.read(1024 * 1024):
                size += len(chunk)
                if size > settings.upload_max_bytes:
                    raise DocumentTooLarge
                digest.update(chunk)
                if len(sample) < settings.upload_max_bytes:
                    sample.extend(chunk)
                destination.write(chunk)
        validated = validate_document(filename=upload.filename or "", content=bytes(sample))
        return StoredUpload(
            temporary_path=temporary_path,
            original_name=Path(upload.filename or "document").name,
            media_type=validated.media_type,
            extension=validated.extension,
            size_bytes=size,
            sha256=digest.hexdigest(),
        )
    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise
    finally:
        await upload.close()


def finalize_upload(upload: StoredUpload) -> Path:
    final_path = upload.temporary_path.parent / f"{uuid4()}{upload.extension}"
    os.replace(upload.temporary_path, final_path)
    return final_path
