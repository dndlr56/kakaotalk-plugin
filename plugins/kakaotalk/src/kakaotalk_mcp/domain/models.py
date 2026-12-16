"""Pure domain data models for KakaoTalk Assistant."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

MessageKind = Literal[
    "text",
    "photo",
    "video",
    "file",
    "emoticon",
    "deleted",
    "link",
    "system",
]


@dataclass(frozen=True)
class OcrLine:
    """Single OCR-recognized text line inside a control's client coordinates."""

    text: str
    clean_title: str
    x: int
    y: int
    width: int
    height: int
    cx: int
    cy: int


@dataclass(frozen=True)
class MainListRow:
    """Structured chat-list row parsed from KakaoTalk's main list OCR."""

    title: str
    member_count: int | None
    preview: str
    timestamp: str
    unread_count: int | None
    click_x: int
    click_y: int
    raw_text: str


@dataclass(frozen=True)
class ChatMessage:
    """Single structured message parsed from a KakaoTalk chat room copy."""

    date: str
    sender: str
    time: str
    text: str
    kind: MessageKind = "text"
    raw: str = ""


@dataclass(frozen=True)
class ChatWindowSnapshot:
    """Metadata of an open KakaoTalk chat window."""

    hwnd: int
    title: str
    has_input: bool
    has_history: bool
    visible: bool = True


@dataclass(frozen=True)
class KakaoEnvironmentSnapshot:
    """High-level snapshot of KakaoTalk process and window state."""

    running: bool
    desktop: str
    pids: tuple[int, ...]
    is_locked: bool
    main_hwnd: int | None
    main_visible: bool
    open_chats: tuple[ChatWindowSnapshot, ...] = field(default_factory=tuple)
    other_windows_count: int = 0


@dataclass(frozen=True)
class RoomReadResult:
    """Result of reading structured messages from a chat room."""

    chat_name: str
    hwnd: int
    total_messages: int
    returned_messages: int
    messages: tuple[ChatMessage, ...]
    pages_loaded: int
    reached_top: bool
    auto_opened: bool
    kept_open: bool
    has_more: bool = False


@dataclass(frozen=True)
class SearchHitResult:
    """Result of in-room keyword search jump and surrounding context."""

    chat_name: str
    hwnd: int
    query: str
    match_index: int
    matched_messages: tuple[ChatMessage, ...]
    context_messages: tuple[ChatMessage, ...]
    auto_opened: bool
    kept_open: bool


@dataclass(frozen=True)
class AttachmentResult:
    """Result of reading or extracting an image attachment from a chat room."""

    chat_name: str
    hwnd: int
    source: str
    ocr_text: str
    image_path: str | None
    width: int
    height: int
    auto_opened: bool
    kept_open: bool


@dataclass(frozen=True)
class DraftResult:
    """Result of pre-filling a reply draft without sending."""

    chat_name: str
    hwnd: int
    drafted_chars: int
    input_box_chars: int
    brought_to_front: bool
    sent: bool = False


@dataclass(frozen=True)
class SendPermit:
    """Issued 1-time confirmation permit returned by prepare_send."""

    send_token: str
    chat_name: str
    hwnd: int
    message: str
    message_sha256: str
    expires_in_seconds: int
    auto_opened: bool
    staged_draft: bool
    sent: bool = False


@dataclass(frozen=True)
class SendReceipt:
    """Confirmation receipt returned after confirm_send completes."""

    chat_name: str
    hwnd: int
    sent_chars: int
    sent: bool
    verified_input_cleared: bool


@dataclass(frozen=True)
class ProbeCheck:
    """Single empirical check result from the Phase 0 Win32 probe."""

    name: str
    supported_without_focus: bool
    detail: str


@dataclass(frozen=True)
class ProbeReport:
    """Complete Phase 0 Win32 concurrency probe report."""

    desktop: str
    running: bool
    is_locked: bool
    main_hwnd: int | None
    open_chats_count: int
    checks: tuple[ProbeCheck, ...]
