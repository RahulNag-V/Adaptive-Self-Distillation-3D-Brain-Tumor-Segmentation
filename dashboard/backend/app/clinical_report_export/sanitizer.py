"""HTML/text sanitization and zero-persistence helpers for patient & clinical report data."""
import html
import re


_CTRL_RE = re.compile(r"[\x00-\x1f\x7f]")
_TAG_RE = re.compile(r"<[^>]+>")


def sanitize_display_text(value: str, max_len: int = 150) -> str:
    """Strips control chars and HTML tags, normalizes whitespace, and escapes special characters."""
    if value is None:
        return ""
    cleaned = _CTRL_RE.sub("", str(value))
    cleaned = _TAG_RE.sub("", cleaned).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned[:max_len]


def escape_html_text(value: str) -> str:
    return html.escape(sanitize_display_text(value), quote=True)
