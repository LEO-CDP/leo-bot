"""Lightweight document validation/extraction helpers for ingestion workers."""

import io
import os
from pathlib import Path
from typing import BinaryIO

from openpyxl import load_workbook

from leoai.enterprise.errors import TenantKnowledgeValidationError

MAX_KNOWLEDGE_UPLOAD_BYTES = 50 * 1024 * 1024
MAX_KNOWLEDGE_DOCUMENT_CHARS = 50_000_000
KNOWLEDGE_UPLOAD_MIME_TYPES = {
    ".pdf": {"application/pdf"},
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    },
    ".xlsx": {
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    },
    ".pptx": {
        "application/vnd.openxmlformats-officedocument.presentationml.presentation"
    },
    ".md": {"text/markdown", "text/x-markdown"},
    ".txt": {"text/plain"},
}


def validate_uploaded_document_metadata(
    filename: str, content_type: str | None, byte_size: int
) -> tuple[str, str]:
    if byte_size <= 0:
        raise TenantKnowledgeValidationError("The uploaded file is empty.")
    if byte_size > MAX_KNOWLEDGE_UPLOAD_BYTES:
        raise TenantKnowledgeValidationError(
            f"The uploaded file exceeds {MAX_KNOWLEDGE_UPLOAD_BYTES} bytes."
        )
    raw_filename = filename.strip()
    clean_filename = os.path.basename(raw_filename).strip()
    if (
        not clean_filename
        or clean_filename in {".", ".."}
        or raw_filename != clean_filename
        or "/" in raw_filename
        or "\\" in raw_filename
        or "\x00" in clean_filename
    ):
        raise TenantKnowledgeValidationError("The uploaded file name is invalid.")
    extension = os.path.splitext(clean_filename.casefold())[1]
    allowed_mime_types = KNOWLEDGE_UPLOAD_MIME_TYPES.get(extension)
    normalized_mime = (content_type or "").split(";", 1)[0].strip().casefold()
    if allowed_mime_types is None:
        raise TenantKnowledgeValidationError(
            "Unsupported document type. Upload PDF, DOCX, XLSX, PPTX, MD, or TXT."
        )
    if normalized_mime not in allowed_mime_types:
        raise TenantKnowledgeValidationError(
            f"File MIME type '{content_type or ''}' does not match "
            f"the {extension} extension."
        )
    return clean_filename, normalized_mime


def extract_uploaded_text(filename: str, content: bytes) -> str:
    extension = os.path.splitext(filename.casefold())[1]
    try:
        if extension == ".pdf":
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(content))
            text = "\n\n".join(page.extract_text() or "" for page in reader.pages)
        elif extension == ".docx":
            from docx import Document

            document = Document(io.BytesIO(content))
            parts = [paragraph.text for paragraph in document.paragraphs]
            for table in document.tables:
                for row in table.rows:
                    parts.append("\t".join(cell.text for cell in row.cells))
            text = "\n".join(parts)
        elif extension == ".xlsx":
            workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
            parts: list[str] = []
            for worksheet in workbook.worksheets:
                parts.append(f"# {worksheet.title}")
                for row in worksheet.iter_rows(values_only=True):
                    parts.append(
                        "\t".join("" if value is None else str(value) for value in row)
                    )
            text = "\n".join(parts)
        elif extension == ".pptx":
            from pptx import Presentation

            presentation = Presentation(io.BytesIO(content))
            parts = []
            for slide_number, slide in enumerate(presentation.slides, start=1):
                parts.append(f"# Slide {slide_number}")
                parts.extend(
                    shape.text
                    for shape in slide.shapes
                    if getattr(shape, "has_text_frame", False)
                    and shape.text.strip()
                )
            text = "\n".join(parts)
        elif extension in {".md", ".txt"}:
            text = content.decode("utf-8-sig")
        else:
            raise TenantKnowledgeValidationError(
                "Unsupported document type. Upload PDF, DOCX, XLSX, PPTX, MD, or TXT."
            )
    except TenantKnowledgeValidationError:
        raise
    except Exception as exc:
        raise TenantKnowledgeValidationError(
            "The uploaded document could not be parsed."
        ) from exc
    normalized = text.replace("\x00", "").strip()
    if not normalized:
        raise TenantKnowledgeValidationError(
            "The uploaded document contains no extractable text."
        )
    if len(normalized) > MAX_KNOWLEDGE_DOCUMENT_CHARS:
        raise TenantKnowledgeValidationError(
            f"The extracted document exceeds {MAX_KNOWLEDGE_DOCUMENT_CHARS} characters."
        )
    return normalized


def knowledge_upload_root() -> Path:
    configured = os.getenv("KNOWLEDGE_UPLOAD_DIR", "data/knowledge-uploads")
    root = Path(configured).expanduser()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    return root.resolve()


def staged_upload_path(path_value: str) -> Path:
    """Resolve a staged path and reject traversal and symlinks outside the root."""
    root = knowledge_upload_root()
    path = Path(path_value)
    if not path.is_absolute():
        path = root / path
    resolved = path.resolve(strict=True)
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise TenantKnowledgeValidationError(
            "The staged upload path is outside the configured upload directory."
        ) from exc
    if not resolved.is_file() or resolved.is_symlink():
        raise TenantKnowledgeValidationError("The staged upload file is invalid.")
    return resolved


def read_staged_upload(path_value: str) -> bytes:
    path = staged_upload_path(path_value)
    size = path.stat().st_size
    if size <= 0 or size > MAX_KNOWLEDGE_UPLOAD_BYTES:
        raise TenantKnowledgeValidationError("The staged upload size is invalid.")
    with path.open("rb") as stream:
        content = stream.read(MAX_KNOWLEDGE_UPLOAD_BYTES + 1)
    if len(content) != size or len(content) > MAX_KNOWLEDGE_UPLOAD_BYTES:
        raise TenantKnowledgeValidationError("The staged upload size changed.")
    return content


def stage_upload(identifier: str, extension: str, content: bytes) -> Path:
    root = knowledge_upload_root()
    path = root / f"{identifier}{extension}"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    descriptor = os.open(path, flags, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            _write_all(stream, content)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return path


def remove_staged_upload(path_value: str) -> None:
    staged_upload_path(path_value).unlink()


def _write_all(stream: BinaryIO, content: bytes) -> None:
    view = memoryview(content)
    while view:
        written = stream.write(view)
        if not written:
            raise OSError("Unable to stage uploaded document.")
        view = view[written:]
