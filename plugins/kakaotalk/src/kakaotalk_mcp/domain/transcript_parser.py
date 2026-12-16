"""Pure-Python parser and page deduplicator for copied KakaoTalk transcripts."""

from __future__ import annotations

import re
from typing import Sequence

from kakaotalk_mcp.domain.models import ChatMessage, MessageKind

# Examples:
# --------------- 2026년 12월 15일 화요일 ---------------
# 2026년 12월 15일 화요일
_KO_DATE_RE = re.compile(
    r"^[-\s]*(?P<y>\d{4})년\s*(?P<m>\d{1,2})월\s*(?P<d>\d{1,2})일"
    r"(?:\s*[월화수목금토일]요일)?[-\s]*$"
)

# Example: Monday, December 15, 2026 or 2026. 12. 15.
_DOT_DATE_RE = re.compile(r"^[-\s]*(?P<y>\d{4})\.\s*(?P<m>\d{1,2})\.\s*(?P<d>\d{1,2})\.?[-\s]*$")
_ISO_DATE_RE = re.compile(r"^(?P<y>\d{4})-(?P<m>\d{1,2})-(?P<d>\d{1,2})$")

_EN_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4,
    "may": 5, "june": 6, "july": 7, "august": 8,
    "september": 9, "october": 10, "november": 11, "december": 12,
}
_EN_DATE_RE = re.compile(
    r"^[-\s]*(?:(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday),?\s+)?"
    r"(?P<month>[A-Za-z]+)\s+(?P<d>\d{1,2}),\s*(?P<y>\d{4})[-\s]*$",
    re.IGNORECASE,
)

# Examples:
# [홍길동] [오전 11:23] 안녕하세요
# [Alice] [11:23 AM] Hello
_KO_MSG_RE = re.compile(
    r"^\[(?P<sender>.+?)\]\s*\[(?P<ampm>오전|오후)\s*(?P<hm>\d{1,2}:\d{2})\]\s*(?P<body>.*)$"
)
_EN_MSG_RE = re.compile(
    r"^\[(?P<sender>.+?)\]\s*\[(?P<hm>\d{1,2}:\d{2})\s*(?P<ampm>AM|PM)\]\s*(?P<body>.*)$",
    re.IGNORECASE,
)

_PHOTO_RE = re.compile(r"^(?:사진(?:\s*\d+장)?|Photo(?:\s*\(\d+\))?)$", re.IGNORECASE)
_VIDEO_RE = re.compile(r"^(?:동영상|Video)$", re.IGNORECASE)
_FILE_RE = re.compile(r"^(?:파일\s*:|File\s*:)", re.IGNORECASE)
_EMOTICON_RE = re.compile(r"^(?:이모티콘|Emoticon)$", re.IGNORECASE)
_DELETED_RE = re.compile(r"^(?:삭제된 메시지입니다\.|This message was deleted\.)$", re.IGNORECASE)
_URL_ONLY_RE = re.compile(r"^https?://\S+$", re.IGNORECASE)
_SYSTEM_LINE_RE = re.compile(
    r"(?:님이 들어왔습니다\.|님이 나갔습니다\.|님을 초대했습니다\.|메시지가 가려졌습니다\.)"
)


def normalize_date_str(text: str) -> str | None:
    """Normalize a KakaoTalk date divider or YYYY-MM-DD string to ISO 'YYYY-MM-DD'."""
    s = text.strip()
    if not s:
        return None
    for pattern in (_ISO_DATE_RE, _KO_DATE_RE, _DOT_DATE_RE):
        m = pattern.match(s)
        if m:
            y, mth, d = int(m.group("y")), int(m.group("m")), int(m.group("d"))
            if 1 <= mth <= 12 and 1 <= d <= 31:
                return f"{y:04d}-{mth:02d}-{d:02d}"
    m_en = _EN_DATE_RE.match(s)
    if m_en:
        mth = _EN_MONTHS.get(m_en.group("month").lower())
        d = int(m_en.group("d"))
        y = int(m_en.group("y"))
        if mth and 1 <= d <= 31:
            return f"{y:04d}-{mth:02d}-{d:02d}"
    return None


def classify_message_kind(text: str) -> MessageKind:
    """Classify message body text into a structured kind."""
    stripped = text.strip()
    if _DELETED_RE.match(stripped):
        return "deleted"
    if _PHOTO_RE.match(stripped):
        return "photo"
    if _VIDEO_RE.match(stripped):
        return "video"
    if _FILE_RE.match(stripped):
        return "file"
    if _EMOTICON_RE.match(stripped):
        return "emoticon"
    if _URL_ONLY_RE.match(stripped):
        return "link"
    return "text"


def _parse_message_header(line: str) -> tuple[str, str, str] | None:
    m = _KO_MSG_RE.match(line)
    if m:
        return m.group("sender").strip(), f"{m.group('ampm')} {m.group('hm')}", m.group("body")
    m_en = _EN_MSG_RE.match(line)
    if m_en:
        return m_en.group("sender").strip(), f"{m_en.group('hm')} {m_en.group('ampm').upper()}", m_en.group("body")
    return None


def parse_transcript(raw_text: str) -> list[ChatMessage]:
    """Parse raw copied KakaoTalk transcript text into structured ChatMessage objects."""
    if not raw_text or not raw_text.strip():
        return []

    messages: list[ChatMessage] = []
    current_date = ""
    pending_sender: str | None = None
    pending_time = ""
    pending_lines: list[str] = []
    pending_raw: list[str] = []

    def _flush_pending() -> None:
        nonlocal pending_sender, pending_time, pending_lines, pending_raw
        if pending_sender is None:
            return
        body = "\n".join(pending_lines).strip()
        messages.append(
            ChatMessage(
                date=current_date,
                sender=pending_sender,
                time=pending_time,
                text=body,
                kind=classify_message_kind(body),
                raw="\n".join(pending_raw),
            )
        )
        pending_sender = None
        pending_time = ""
        pending_lines = []
        pending_raw = []

    for raw_line in raw_text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        stripped = raw_line.strip()
        if not stripped:
            if pending_sender is not None and pending_lines:
                pending_lines.append("")
                pending_raw.append(raw_line)
            continue

        parsed_date = normalize_date_str(stripped)
        if parsed_date is not None:
            _flush_pending()
            current_date = parsed_date
            continue

        header = _parse_message_header(stripped)
        if header is not None:
            _flush_pending()
            sender, msg_time, body = header
            pending_sender = sender
            pending_time = msg_time
            pending_lines = [body] if body else []
            pending_raw = [raw_line]
            continue

        if pending_sender is not None:
            pending_lines.append(raw_line.rstrip())
            pending_raw.append(raw_line)
        elif _SYSTEM_LINE_RE.search(stripped):
            messages.append(
                ChatMessage(
                    date=current_date,
                    sender="SYSTEM",
                    time="",
                    text=stripped,
                    kind="system",
                    raw=raw_line,
                )
            )
        else:
            # Top-of-copy orphan continuation before the first visible header
            messages.append(
                ChatMessage(
                    date=current_date,
                    sender="",
                    time="",
                    text=stripped,
                    kind=classify_message_kind(stripped),
                    raw=raw_line,
                )
            )

    _flush_pending()
    return messages


def _msg_key(msg: ChatMessage) -> tuple[str, str, str, str]:
    # Ignore empty date when comparing boundary messages across partial top-of-scroll copies
    return (msg.sender, msg.time, msg.text.strip(), msg.kind)


def _merge_two_chronological(older_acc: list[ChatMessage], newer_page: Sequence[ChatMessage]) -> list[ChatMessage]:
    """Merge an older accumulated list with a newer (or overlapping) page in chronological order."""
    if not older_acc:
        return list(newer_page)
    if not newer_page:
        return older_acc

    acc_keys = [_msg_key(m) for m in older_acc]
    new_keys = [_msg_key(m) for m in newer_page]

    # Check if newer_page is already fully contained inside older_acc
    n = len(new_keys)
    if n <= len(acc_keys):
        for start in range(len(acc_keys) - n, -1, -1):
            if acc_keys[start : start + n] == new_keys:
                return older_acc

    # Longest suffix of older_acc matching prefix of newer_page
    max_overlap = min(len(acc_keys), len(new_keys))
    overlap = 0
    for k in range(max_overlap, 0, -1):
        if acc_keys[-k:] == new_keys[:k]:
            overlap = k
            break

    merged = list(older_acc)
    # Prefer dated entries at overlap boundary if older_acc had empty date on top lines
    for idx in range(overlap):
        acc_idx = len(older_acc) - overlap + idx
        if not merged[acc_idx].date and newer_page[idx].date:
            merged[acc_idx] = newer_page[idx]
    merged.extend(newer_page[overlap:])
    return merged


def merge_transcript_pages(
    pages: Sequence[Sequence[ChatMessage]],
    newest_first: bool = True,
) -> list[ChatMessage]:
    """Merge multiple scrolled transcript snapshots into one chronological deduplicated list."""
    non_empty = [list(p) for p in pages if p]
    if not non_empty:
        return []
    ordered = list(reversed(non_empty)) if newest_first else non_empty
    merged: list[ChatMessage] = []
    for page in ordered:
        merged = _merge_two_chronological(merged, page)
    return merged


def filter_since_date(messages: Sequence[ChatMessage], since_date: str) -> list[ChatMessage]:
    """Filter messages to those on or after since_date (YYYY-MM-DD)."""
    target = normalize_date_str(since_date)
    if target is None:
        return list(messages)

    filtered: list[ChatMessage] = []
    seen_qualifying_date = False
    for msg in messages:
        if msg.date:
            if msg.date >= target:
                seen_qualifying_date = True
                filtered.append(msg)
        elif seen_qualifying_date:
            filtered.append(msg)
    return filtered
