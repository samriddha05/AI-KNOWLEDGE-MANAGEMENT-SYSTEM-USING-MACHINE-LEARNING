import pytest
from app.ingestion.extractor import DocumentExtractor
from app.ingestion.deduplicator import Deduplicator

def test_extractor_plaintext():
    sample_text = "# System Overview\nThis is a sample markdown file explaining RAG."
    file_bytes = sample_text.encode("utf-8")
    extracted, metadata = DocumentExtractor.extract(file_bytes, "overview.md", "text/markdown")
    assert extracted == sample_text
    assert metadata["filename"] == "overview.md"
    assert metadata["extension"] == ".md"

def test_extractor_rejects_corrupt_binary_pdf_instead_of_utf8_garbage():
    fake_pdf = b"%PDF-1.4\n\x80\x81\x82\xff\xfeBinaryStreamGarbage"
    with pytest.raises(ValueError, match="Could not extract readable text from PDF"):
        DocumentExtractor.extract(fake_pdf, "broken.pdf", "application/pdf")

def test_deduplicator_checksum():
    data1 = b"Hello, Knowledge System!"
    data2 = b"Hello, Knowledge System!"
    data3 = b"Different content altogether."

    hash1 = Deduplicator.compute_sha256(data1)
    hash2 = Deduplicator.compute_sha256(data2)
    hash3 = Deduplicator.compute_sha256(data3)

    assert hash1 == hash2
    assert hash1 != hash3
    assert len(hash1) == 64
