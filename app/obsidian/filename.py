import re

_ILLEGAL_CHARS_PATTERN = re.compile(r'[/\\:*?"<>|]')
_MULTI_SPACE_PATTERN = re.compile(r"\s+")


def safe_filename(name: str, max_len: int = 80) -> str:
    if not name:
        return "untitled"

    # Remove illegal characters
    name = _ILLEGAL_CHARS_PATTERN.sub("", name)
    # Replace consecutive whitespace with single space
    name = _MULTI_SPACE_PATTERN.sub(" ", name)
    # Strip leading/trailing spaces and dots
    name = name.strip(" .")
    # Truncate
    if len(name) > max_len:
        name = name[:max_len].rstrip(" .")

    return name or "untitled"


def video_note_filename(order: int, title: str, extension: str = ".md") -> str:
    safe_title = safe_filename(title)
    prefix = f"{order:02d}"
    return f"{prefix}_{safe_title}{extension}"
