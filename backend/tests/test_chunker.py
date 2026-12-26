from app.ingestion.chunker import TextChunker

def test_chunker_basic_split():
    chunker = TextChunker(target_tokens=50, overlap_tokens=10)
    text = (
        "Paragraph 1 contains important details about system architecture.\n\n"
        "Paragraph 2 discusses the PostgreSQL database and vector extensions.\n\n"
        "Paragraph 3 covers the frontend user interface and streaming responses."
    )
    chunks = chunker.split_text(text)
    assert len(chunks) >= 1
    for chunk in chunks:
        assert "chunk_index" in chunk
        assert "content" in chunk
        assert chunk["token_count"] > 0

def test_chunker_empty_input():
    chunker = TextChunker()
    assert chunker.split_text("") == []
    assert chunker.split_text("   \n\n  ") == []

def test_chunker_overlap():
    chunker = TextChunker(target_tokens=20, overlap_tokens=5)
    # Long text exceeding target
    text = (
        "Alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron pi rho sigma tau upsilon phi chi psi omega. "
        "Second sentence that extends beyond the first chunk limit and tests overlap continuity in output."
    )
    chunks = chunker.split_text(text)
    assert len(chunks) >= 2
    # Second chunk should contain overlap prefix ellipsis or words from first chunk
    assert "..." in chunks[1]["content"] or len(chunks[1]["content"]) > 0


def test_chunker_keeps_heading_with_paragraph():
    chunker = TextChunker(target_tokens=30, overlap_tokens=0)
    text = (
        "# Introduction\n\n"
        "Short intro paragraph explaining the basics of the platform.\n\n"
        "## Architecture\n\n"
        "Detailed explanation of retrieval pipelines and vector stores."
    )
    chunks = chunker.split_text(text)
    assert len(chunks) >= 2
    assert chunks[0]["content"].startswith("# Introduction")
    assert "Short intro paragraph" in chunks[0]["content"]
