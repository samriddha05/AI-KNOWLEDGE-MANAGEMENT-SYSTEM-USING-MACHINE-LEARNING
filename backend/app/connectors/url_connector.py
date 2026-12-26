import re
import socket
import ipaddress
from html.parser import HTMLParser
from typing import AsyncGenerator, List, Tuple
from urllib.parse import urlparse

import httpx

from app.connectors.base import BaseConnector
from app.ingestion.deduplicator import deduplicator
from app.models.dto import ExtractedDocument

MAX_WEB_BYTES = 5 * 1024 * 1024  # 5 MB safety limit


class _ReadableHTMLParser(HTMLParser):
    """Lightweight HTML-to-text extractor skipping scripts, styles, nav, and SVG."""

    _SKIP_TAGS = {"script", "style", "noscript", "svg", "nav", "footer", "header"}
    _BLOCK_TAGS = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article"}

    def __init__(self):
        super().__init__()
        self._skip_depth = 0
        self._in_title = False
        self.title_parts: List[str] = []
        self.text_parts: List[str] = []

    def handle_starttag(self, tag, attrs):
        tag_l = tag.lower()
        if tag_l in self._SKIP_TAGS:
            self._skip_depth += 1
        elif tag_l == "title":
            self._in_title = True
        elif tag_l in self._BLOCK_TAGS and self._skip_depth == 0:
            self.text_parts.append("\n")

    def handle_endtag(self, tag):
        tag_l = tag.lower()
        if tag_l in self._SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
        elif tag_l == "title":
            self._in_title = False
        elif tag_l in self._BLOCK_TAGS and self._skip_depth == 0:
            self.text_parts.append("\n")

    def handle_data(self, data):
        if self._in_title:
            self.title_parts.append(data)
        elif self._skip_depth == 0:
            self.text_parts.append(data)

    def get_result(self) -> Tuple[str, str]:
        title = " ".join("".join(self.title_parts).split()).strip()
        raw_text = "".join(self.text_parts)
        lines = [" ".join(line.split()) for line in raw_text.splitlines()]
        cleaned = re.sub(r"\n{3,}", "\n\n", "\n".join(line for line in lines if line))
        return title, cleaned.strip()


def validate_public_http_url(url: str) -> str:
    """Validates an HTTP/HTTPS URL and blocks loopback/private/link-local targets (SSRF protection)."""
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Only http:// and https:// URLs are supported.")

    hostname = (parsed.hostname or "").strip().lower()
    if not hostname or hostname in {"localhost"} or hostname.endswith(".local"):
        raise ValueError("Target hostname is not permitted.")

    try:
        addr_infos = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
    except socket.gaierror as exc:
        raise ValueError(f"Could not resolve hostname '{hostname}'.") from exc

    if not addr_infos:
        raise ValueError(f"No IP addresses resolved for '{hostname}'.")

    for info in addr_infos:
        ip_str = info[4][0]
        ip_obj = ipaddress.ip_address(ip_str)
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_reserved
            or ip_obj.is_unspecified
        ):
            raise ValueError("Target IP address is in a restricted network range.")

    return parsed.geturl()


def extract_html_text(html_str: str) -> Tuple[str, str]:
    parser = _ReadableHTMLParser()
    parser.feed(html_str)
    parser.close()
    return parser.get_result()


class URLConnector(BaseConnector):
    """Fetches and extracts readable text from public web pages or plain-text/Markdown URLs."""

    async def validate_config(self) -> bool:
        return True

    async def fetch_documents(self) -> AsyncGenerator[ExtractedDocument, None]:
        if False:
            yield

    @staticmethod
    async def fetch_url(url: str, acls: List[str] = None) -> ExtractedDocument:
        safe_url = validate_public_http_url(url)
        acl_list = acls or ["general"]

        async with httpx.AsyncClient(timeout=15.0, follow_redirects=False) as client:
            resp = await client.get(safe_url, headers={"User-Agent": "AegisKnowledgeBot/1.0"})
            if resp.is_redirect:
                raise ValueError("Redirects are disabled for security; please provide the final canonical URL.")
            resp.raise_for_status()

            raw_bytes = resp.content
            if len(raw_bytes) > MAX_WEB_BYTES:
                raise ValueError("Remote document exceeds 5 MB limit.")

        content_type = resp.headers.get("content-type", "text/html").split(";")[0].strip().lower()
        decoded = raw_bytes.decode("utf-8", errors="ignore")

        if "html" in content_type or "<html" in decoded[:500].lower():
            page_title, clean_text = extract_html_text(decoded)
            title = page_title or urlparse(safe_url).netloc
        else:
            title = urlparse(safe_url).path.rsplit("/", 1)[-1] or urlparse(safe_url).netloc
            clean_text = decoded.strip()

        if not clean_text:
            raise ValueError("No readable text content found at the provided URL.")

        checksum = deduplicator.compute_sha256(clean_text.encode("utf-8"))
        return ExtractedDocument(
            title=title[:250],
            content=clean_text,
            uri=safe_url,
            mime_type=content_type or "text/html",
            checksum=checksum,
            file_size_bytes=len(raw_bytes),
            acls=acl_list,
            metadata={"source_url": safe_url, "content_type": content_type},
        )


url_connector = URLConnector()
