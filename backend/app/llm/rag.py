import json
import logging
from typing import List, AsyncGenerator, Tuple
from app.config import settings
from app.models.dto import SearchResult, Citation, ChatMessage
from app.llm import get_llm_provider

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are the AI Knowledge Management System Assistant.
Your task is to answer user inquiries accurately and authoritatively based strictly on the provided verified context chunks.

RULES:
1. Always cite your sources using inline numbered brackets like [1], [2] directly where the claim is supported.
2. If the context does not contain enough information to answer truthfully, state clearly: "I cannot find sufficient documentation in the verified knowledge base to answer this question with confidence."
3. Do NOT make up facts, URLs, or internal company guidelines that are not in the context.
4. Keep explanations clear, well-structured, and concise. Use markdown formatting where appropriate.
"""

class RAGOrchestrator:
    @staticmethod
    def prepare_context(
        results: List[SearchResult],
        max_tokens: int = 3500
    ) -> Tuple[str, List[Citation], bool]:
        """
        Packs top search results into numbered citations within the token budget.
        Returns: (context_string, citations_list, is_low_confidence)
        """
        if not results:
            return "NO_VERIFIED_CONTEXT", [], True

        best_score = results[0].score
        # Guardrail: Check if best score or keyword/vector signal meets threshold
        top_vec = results[0].vector_score if results[0].vector_score is not None else 0.0
        top_kw = results[0].keyword_score if results[0].keyword_score is not None else 0.0

        if best_score < settings.SIMILARITY_THRESHOLD and top_vec < 0.1 and top_kw < 0.1:
            logger.info(f"Top result confidence (score: {best_score:.3f}, vec: {top_vec:.3f}, kw: {top_kw:.3f}) below threshold.")
            return "NO_VERIFIED_CONTEXT", [], True

        context_lines: List[str] = []
        citations: List[Citation] = []
        total_chars = 0
        char_budget = max_tokens * 4

        for i, item in enumerate(results, start=1):
            if total_chars + len(item.content) > char_budget:
                break

            context_lines.append(f"[Citation {i}]: (Source: {item.document_title})\n{item.content}\n")
            total_chars += len(item.content)

            # Create clean snippet for the citation payload
            snippet = item.content.strip()
            if len(snippet) > 200:
                snippet = snippet[:200].rsplit(" ", 1)[0] + "..."

            citations.append(
                Citation(
                    index=i,
                    chunk_id=item.chunk_id,
                    document_id=item.document_id,
                    document_title=item.document_title,
                    snippet=snippet,
                    full_content=item.content.strip(),
                    score=round(item.score, 4),
                    uri=item.metadata.get("uri")
                )
            )

        context_str = "\n".join(context_lines)
        return context_str, citations, False

    @staticmethod
    def build_prompt(
        query: str,
        context_str: str,
        history: List[ChatMessage] = None
    ) -> str:
        history_block = ""
        if history:
            recent = [m for m in history[-6:] if m.content and m.content.strip()]
            if recent:
                formatted = "\n".join(
                    f"{'User' if m.role == 'user' else 'Assistant'}: {m.content.strip()}"
                    for m in recent
                )
                history_block = f"Conversation History:\n{formatted}\n\n"

        return f"{history_block}Verified Context Chunks:\n{context_str}\n\nUser Query: {query}\n\nAnswer:"

    @staticmethod
    async def stream_rag(
        query: str,
        results: List[SearchResult],
        history: List[ChatMessage] = None
    ) -> AsyncGenerator[str, None]:
        """
        Streams answer tokens followed by citation metadata formatted as Server-Sent Events (SSE).
        """
        context_str, citations, is_low_confidence = RAGOrchestrator.prepare_context(results)
        llm = get_llm_provider()

        prompt = RAGOrchestrator.build_prompt(query, context_str, history)

        # Stream LLM tokens
        async for token in llm.stream_response(prompt, system_prompt=SYSTEM_PROMPT):
            event_payload = json.dumps({"token": token})
            yield f"event: token\ndata: {event_payload}\n\n"

        # Emit citations metadata event
        citation_payload = json.dumps({
            "citations": [c.model_dump() for c in citations],
            "low_confidence": is_low_confidence
        })
        yield f"event: citations\ndata: {citation_payload}\n\n"
        yield f"event: done\ndata: [DONE]\n\n"

rag_orchestrator = RAGOrchestrator()
