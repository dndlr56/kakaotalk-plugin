"""Hexagonal port interfaces (Protocols) isolating domain/application from OS adapters."""

from __future__ import annotations

import contextlib
from dataclasses import dataclass
from typing import ContextManager, Iterator, Literal, Protocol

from kakaotalk_mcp.domain.models import (
    KakaoEnvironmentSnapshot,
    MainListRow,
    OcrLine,
    ProbeReport,
)

SearchScope = Literal["auto", "chats", "friends"]


@dataclass(frozen=True)
class ResolvedRoomHandle:
    """Resolved chat window handle and metadata returned by the automation port."""

    hwnd: int
    title: str
    has_input: bool
    has_history: bool
    auto_opened: bool
    opened_via: str


@dataclass(frozen=True)
class CapturedImageData:
    """Raw BGRA8 control capture with optional persisted PNG path."""

    width: int
    height: int
    bgra: bytes
    ocr_text: str
    image_path: str | None = None
    source: str = "chat_window"


class ClipboardPort(Protocol):
    """Port for preserving and restoring clipboard state across operations."""

    def preserve(self) -> ContextManager[None]:
        """Save current clipboard formats and restore them on exit."""
        ...


class ActivityPort(Protocol):
    """Port for observing user input idleness before brief focus switches."""

    def wait_for_idle(self, idle_ms: int = 400, timeout_s: float = 3.0) -> None:
        """Wait briefly for user input idle; raise UserInputActiveError on timeout."""
        ...


class OcrPort(Protocol):
    """Port for capturing a control and recognizing Korean/English text or rows."""

    def capture_and_read_lines(self, hwnd: int, scale: int = 2) -> tuple[int, list[OcrLine]]:
        """Return (control_client_width, recognized OcrLine list)."""
        ...

    def scan_chat_list_rows(self, hwnd: int, scale: int = 2) -> list[MainListRow]:
        """Capture list control and parse structured MainListRow items with red-badge check."""
        ...

    def capture_image_and_ocr(
        self,
        hwnd: int,
        run_ocr: bool = True,
        save_png: bool = True,
        source: str = "chat_window",
    ) -> CapturedImageData:
        """Capture image/control via PrintWindow, optionally run OCR and save PNG."""
        ...


class KakaoAutomationPort(Protocol):
    """Outbound port encapsulating all KakaoTalk PC UI interactions."""

    def get_environment(self) -> KakaoEnvironmentSnapshot:
        """Inspect KakaoTalk process, desktop, lock state, and open chat windows."""
        ...

    def run_concurrency_probe(self) -> ProbeReport:
        """Run Phase 0 non-destructive probe measuring focus-free capabilities."""
        ...

    def guard_session(
        self,
        *,
        restore_focus: bool = True,
        keep_open: bool = False,
    ) -> ContextManager[list[int]]:
        """Context yielding a mutable list of auto-opened hwnds to close on exit."""
        ...

    def scan_main_list(
        self,
        tab: Literal["chats", "friends"] = "chats",
        scroll_pages: int = 1,
    ) -> list[MainListRow]:
        """Scan visible (and scrolled) main list rows in the background."""
        ...

    def resolve_room(
        self,
        chat_name: str,
        *,
        auto_open: bool = True,
        search_in: SearchScope = "auto",
        bring_to_front: bool = False,
        auto_opened_tracker: list[int] | None = None,
    ) -> ResolvedRoomHandle:
        """Find an open room or search & open it from Chats/Friends tabs."""
        ...

    def focus_window(self, hwnd: int) -> bool:
        """Bring a room window to the foreground (without topmost)."""
        ...

    def read_room_pages(
        self,
        hwnd: int,
        load_more_pages: int = 0,
    ) -> tuple[list[str], bool]:
        """Scroll up as requested and copy transcript pages (newest page first).

        Returns (raw_pages, reached_top).
        """
        ...

    def search_in_room(
        self,
        hwnd: int,
        query: str,
        match_index: int = 1,
    ) -> str:
        """Invoke in-room search for query, jump to match_index, copy surrounding transcript."""
        ...

    def capture_room_attachment(
        self,
        hwnd: int,
        target_hint: str | None = None,
        run_ocr: bool = True,
        save_image: bool = True,
    ) -> CapturedImageData:
        """Capture visible photo/image attachment (or photo viewer) and optionally OCR/save PNG."""
        ...

    def draft_to_input(
        self,
        hwnd: int,
        message: str,
        *,
        replace_existing: bool = True,
        bring_to_front: bool = True,
    ) -> int:
        """Fill reply input box without pressing Enter; return input box character length."""
        ...

    def verify_room_live(self, hwnd: int, expected_title: str) -> str:
        """Confirm hwnd still exists and matches expected_title; return live title."""
        ...

    def send_verified(self, hwnd: int, expected_title: str, message: str) -> tuple[int, bool]:
        """Fill input box, press Enter after live title check, return (sent_chars, input_cleared)."""
        ...


@contextlib.contextmanager
def noop_context() -> Iterator[None]:
    """Reusable empty context manager."""
    yield
