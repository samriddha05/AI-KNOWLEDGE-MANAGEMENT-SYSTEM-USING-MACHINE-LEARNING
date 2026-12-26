import io
import os
import re
import zipfile
import logging
import xml.etree.ElementTree as ET
from typing import Dict, Any, Tuple, List

logger = logging.getLogger(__name__)


def _clean_extracted_text(text: str) -> str:
    """Normalizes whitespace and strips non-printable control characters."""
    if not text:
        return ""
    # Keep tab, newline, and printable characters
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    return cleaned.strip()


def _extract_pdf_bytes(file_bytes: bytes, filename: str, metadata: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    errors: List[str] = []

    # 1. Try pypdf if available
    try:
        import pypdf
        reader = pypdf.PdfReader(io.BytesIO(file_bytes))
        page_texts = []
        for i, page in enumerate(reader.pages):
            text = _clean_extracted_text(page.extract_text() or "")
            if text:
                page_texts.append(f"--- Page {i + 1} ---\n{text}")
        metadata["page_count"] = len(reader.pages)
        metadata["title"] = reader.metadata.title if reader.metadata and reader.metadata.title else filename
        metadata["extractor"] = "pypdf"
        if page_texts:
            return "\n\n".join(page_texts), metadata
    except ImportError:
        errors.append("pypdf not installed")
    except Exception as exc:
        errors.append(f"pypdf: {exc}")

    # 2. Try pdfplumber (also handles complex tables/layouts cleanly)
    try:
        import pdfplumber
        page_texts = []
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            metadata["page_count"] = len(pdf.pages)
            for i, page in enumerate(pdf.pages):
                text = _clean_extracted_text(page.extract_text() or "")
                if text:
                    page_texts.append(f"--- Page {i + 1} ---\n{text}")
        metadata["extractor"] = "pdfplumber"
        if page_texts:
            return "\n\n".join(page_texts), metadata
    except ImportError:
        errors.append("pdfplumber not installed")
    except Exception as exc:
        errors.append(f"pdfplumber: {exc}")

    # 3. Try pypdfium2
    try:
        import pypdfium2 as pdfium
        pdf_doc = pdfium.PdfDocument(file_bytes)
        metadata["page_count"] = len(pdf_doc)
        page_texts = []
        for i in range(len(pdf_doc)):
            page = pdf_doc[i]
            textpage = page.get_textpage()
            text = _clean_extracted_text(textpage.get_text_range() or "")
            if text:
                page_texts.append(f"--- Page {i + 1} ---\n{text}")
        metadata["extractor"] = "pypdfium2"
        if page_texts:
            return "\n\n".join(page_texts), metadata
    except ImportError:
        errors.append("pypdfium2 not installed")
    except Exception as exc:
        errors.append(f"pypdfium2: {exc}")

    if errors:
        logger.warning(f"PDF extraction attempts for {filename}: {'; '.join(errors)}")
    raise ValueError(
        f"Could not extract readable text from PDF '{filename}'. "
        "It may be scanned/image-only or require a PDF parser library."
    )


def _extract_docx_bytes(file_bytes: bytes, filename: str, metadata: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    try:
        import docx
        doc = docx.Document(io.BytesIO(file_bytes))
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells if c.text and c.text.strip()]
                if cells:
                    paragraphs.append(" | ".join(cells))
        metadata["paragraph_count"] = len(paragraphs)
        metadata["extractor"] = "python-docx"
        return "\n\n".join(paragraphs), metadata
    except Exception as exc:
        logger.warning(f"python-docx extraction failed for {filename}: {exc}; trying XML fallback.")

    # Stdlib ZIP + XML fallback for .docx archives (never decode raw ZIP binary as UTF-8)
    try:
        with zipfile.ZipFile(io.BytesIO(file_bytes)) as zf:
            if "word/document.xml" in zf.namelist():
                xml_bytes = zf.read("word/document.xml")
                root = ET.fromstring(xml_bytes)
                texts = [elem.text for elem in root.iter() if elem.tag.endswith("}t") and elem.text]
                cleaned = _clean_extracted_text(" ".join(texts))
                if cleaned:
                    metadata["extractor"] = "docx-xml-fallback"
                    return cleaned, metadata
    except Exception as exc:
        logger.warning(f"DOCX XML fallback failed for {filename}: {exc}")

    raise ValueError(f"Could not extract readable text from Word document '{filename}'.")


class DocumentExtractor:
    """Extracts raw text and metadata from files of varying MIME types."""

    @staticmethod
    def extract(file_bytes: bytes, filename: str, mime_type: str = "") -> Tuple[str, Dict[str, Any]]:
        """
        Extracts plain text content and metadata from the given byte stream.
        Returns: (extracted_text, metadata_dict)
        """
        ext = os.path.splitext(filename)[1].lower()
        mime_l = (mime_type or "").lower()
        metadata: Dict[str, Any] = {
            "filename": filename,
            "extension": ext,
            "byte_size": len(file_bytes),
        }

        # 1. PDF Documents (check extension, MIME, or PDF magic bytes)
        if ext == ".pdf" or "pdf" in mime_l or file_bytes.startswith(b"%PDF"):
            return _extract_pdf_bytes(file_bytes, filename, metadata)

        # 2. DOCX Documents
        if ext in [".docx", ".doc"] or "wordprocessingml" in mime_l or "msword" in mime_l:
            return _extract_docx_bytes(file_bytes, filename, metadata)

        # 3. Markdown, TXT, HTML, JSON, and source code
        try:
            text = file_bytes.decode("utf-8")
        except UnicodeDecodeError:
            text = file_bytes.decode("latin-1", errors="ignore")

        text = _clean_extracted_text(text)
        metadata["line_count"] = text.count("\n") + 1
        return text, metadata


extractor = DocumentExtractor()
