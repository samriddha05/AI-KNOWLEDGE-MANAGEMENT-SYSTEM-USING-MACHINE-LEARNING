from typing import List
from app.models.schema import Chunk
from app.core.security import user_has_access

class ACLFilter:
    """Pre-ranking ACL evaluator ensuring unauthorized chunks never enter the ranking or RAG context."""

    @staticmethod
    def filter_chunks(chunks: List[Chunk], user_roles: List[str]) -> List[Chunk]:
        allowed = []
        for chunk in chunks:
            chunk_acls = chunk.acls or []
            if user_has_access(user_roles, chunk_acls):
                allowed.append(chunk)
        return allowed

acl_filter = ACLFilter()
