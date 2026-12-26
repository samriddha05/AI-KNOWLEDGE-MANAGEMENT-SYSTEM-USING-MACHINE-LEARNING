import re
import math
import hashlib
import asyncio
from typing import List, AsyncGenerator
from app.llm.base import BaseEmbeddingProvider, BaseLLMProvider

class DeterministicMockEmbeddingProvider(BaseEmbeddingProvider):
    """
    Fast, zero-dependency, deterministic semantic vector generator.
    Produces 384-dimensional unit-norm vectors using hashed n-gram token bags.
    Texts sharing vocabulary and semantic themes yield high cosine similarity.
    """

    def __init__(self, dim: int = 384):
        self._dim = dim

    @property
    def dimension(self) -> int:
        return self._dim

    async def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        embeddings = []
        for text in texts:
            vec = [0.0] * self._dim
            tokens = re.findall(r'\b[a-zA-Z0-9_-]{2,}\b', text.lower())
            if not tokens:
                vec[0] = 1.0
                embeddings.append(vec)
                continue

            for token in tokens:
                h = int(hashlib.md5(token.encode('utf-8')).hexdigest(), 16)
                idx = h % self._dim
                sign = 1.0 if (h // self._dim) % 2 == 0 else -1.0
                vec[idx] += sign

            # Normalize to unit length (L2 norm)
            norm = math.sqrt(sum(x * x for x in vec))
            if norm > 0:
                vec = [x / norm for x in vec]
            else:
                vec[0] = 1.0
            embeddings.append(vec)
        return embeddings


class DeterministicMockLLMProvider(BaseLLMProvider):
    """
    Zero-key offline LLM provider that synthesizes responses from context chunks
    with verifiable citations and simulated streaming token generation.
    """

    async def generate_response(self, prompt: str, system_prompt: str = "") -> str:
        tokens: List[str] = []
        async for token in self.stream_response(prompt, system_prompt):
            tokens.append(token)
        return "".join(tokens)

    async def stream_response(self, prompt: str, system_prompt: str = "") -> AsyncGenerator[str, None]:
        # Check if the prompt includes low-confidence / empty context flag
        if "NO_VERIFIED_CONTEXT" in prompt:
            yield "I cannot find sufficient documentation in the verified knowledge base to answer this question with confidence."
            return

        # Extract user question from prompt
        match_q = re.search(r'User Query:\s*(.*?)(?:\n|$)', prompt)
        question = match_q.group(1).strip() if match_q else "your question"

        # Extract context snippets
        context_chunks = re.findall(
            r'\[Citation (\d+)\]:\s*(.*?)(?=(?:\[Citation \d+\]:|\n\nUser Query:|\n\nRespond to|$))',
            prompt,
            re.DOTALL,
        )

        if not context_chunks:
            yield "I cannot find sufficient documentation in the verified knowledge base to answer this question with confidence."
            return

        yield f"Based on the verified knowledge repository, here is the synthesis regarding **{question}**:\n\n"
        await asyncio.sleep(0.04)

        for idx, text in context_chunks:
            clean_snippet = text.strip().replace("\n", " ")
            if len(clean_snippet) > 220:
                clean_snippet = clean_snippet[:220].rsplit(" ", 1)[0] + "..."

            yield f"• {clean_snippet} [{idx}]\n\n"
            await asyncio.sleep(0.03)

        yield "This conclusion is directly supported by the indexed documentation sources referenced above."
