import hashlib

class Deduplicator:
    """Calculates cryptographic hashes to detect identical files across or within workspaces."""

    @staticmethod
    def compute_sha256(data: bytes) -> str:
        """Returns hex digest of SHA-256 hash for byte stream."""
        hasher = hashlib.sha256()
        hasher.update(data)
        return hasher.hexdigest()

    @staticmethod
    def compute_text_sha256(text: str) -> str:
        """Returns hex digest of SHA-256 for a normalized string."""
        return Deduplicator.compute_sha256(text.strip().encode("utf-8"))

deduplicator = Deduplicator()
