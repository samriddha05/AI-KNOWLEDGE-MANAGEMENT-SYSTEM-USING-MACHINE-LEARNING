import re
from typing import List, Dict, Any

class TextChunker:
    """
    Recursive boundary chunker with target token estimation and configurable overlap.
    Preserves paragraph and sentence integrity whenever possible.
    """

    def __init__(self, target_tokens: int = 512, overlap_tokens: int = 64):
        self.target_tokens = target_tokens
        self.overlap_tokens = overlap_tokens

    @staticmethod
    def estimate_tokens(text: str) -> int:
        """Rough token count estimation (~4 characters per token)."""
        if not text:
            return 0
        return max(1, len(text) // 4)

    def split_text(self, text: str) -> List[Dict[str, Any]]:
        """
        Splits text into sequential chunks respecting paragraph and sentence boundaries.
        Returns a list of dicts with:
        - chunk_index
        - content
        - token_count
        """
        text = text.strip()
        if not text:
            return []

        # Target character counts (approx. 4 chars per token)
        target_chars = self.target_tokens * 4
        overlap_chars = self.overlap_tokens * 4

        # Primary paragraph split, keeping Markdown headings attached to their following paragraph
        raw_paragraphs = re.split(r'\n\s*\n', text)
        paragraphs: List[str] = []
        i = 0
        while i < len(raw_paragraphs):
            p = raw_paragraphs[i].strip()
            if not p:
                i += 1
                continue
            if re.match(r'^#{1,4}\s+\S', p) and '\n' not in p and i + 1 < len(raw_paragraphs):
                next_p = raw_paragraphs[i + 1].strip()
                if next_p:
                    paragraphs.append(f"{p}\n\n{next_p}")
                    i += 2
                    continue
            paragraphs.append(p)
            i += 1

        chunks: List[str] = []
        current_chunk = ""

        for para in paragraphs:
            para = para.strip()
            if not para:
                continue

            # Start a fresh chunk on major section headings when current chunk already has meaningful content
            if re.match(r'^#{1,2}\s+\S', para) and current_chunk and len(current_chunk) > target_chars * 0.35:
                chunks.append(current_chunk)
                current_chunk = para
                continue

            # If a single paragraph exceeds target chars, split into sentences
            if len(para) > target_chars:
                sentences = re.split(r'(?<=[.!?])\s+', para)
                for sentence in sentences:
                    sentence = sentence.strip()
                    if not sentence:
                        continue
                    if len(current_chunk) + len(sentence) + 1 <= target_chars:
                        current_chunk = f"{current_chunk} {sentence}".strip()
                    else:
                        if current_chunk:
                            chunks.append(current_chunk)
                        current_chunk = sentence
            else:
                if len(current_chunk) + len(para) + 2 <= target_chars:
                    current_chunk = f"{current_chunk}\n\n{para}".strip()
                else:
                    if current_chunk:
                        chunks.append(current_chunk)
                    current_chunk = para

        if current_chunk:
            chunks.append(current_chunk)

        # Apply overlap and package chunks
        results: List[Dict[str, Any]] = []
        for i, chunk_text in enumerate(chunks):
            # If not first chunk and overlap is requested, prepend snippet of previous chunk
            content = chunk_text
            if i > 0 and overlap_chars > 0 and len(chunks[i - 1]) > overlap_chars:
                overlap_prefix = chunks[i - 1][-overlap_chars:].strip()
                # Find the nearest whitespace to avoid partial words
                space_idx = overlap_prefix.find(" ")
                if space_idx != -1:
                    overlap_prefix = overlap_prefix[space_idx + 1:]
                content = f"...{overlap_prefix} {content}"

            token_count = self.estimate_tokens(content)
            results.append({
                "chunk_index": i,
                "content": content,
                "token_count": token_count
            })

        return results

chunker = TextChunker()
