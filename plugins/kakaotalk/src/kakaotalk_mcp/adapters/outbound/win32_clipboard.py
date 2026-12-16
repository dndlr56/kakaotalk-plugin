"""Multi-format Windows clipboard snapshot & restore adapter."""

from __future__ import annotations

import contextlib
import ctypes
import time
from typing import Iterator

from kakaotalk_mcp.adapters.outbound.win32_api import (
    CF_BITMAP,
    CF_DSPBITMAP,
    CF_DSPENHMETAFILE,
    CF_DSPMETAFILEPICT,
    CF_ENHMETAFILE,
    CF_METAFILEPICT,
    CF_OWNERDISPLAY,
    CF_PALETTE,
    CF_UNICODETEXT,
    GMEM_MOVEABLE,
    kernel32,
    user32,
)
from kakaotalk_mcp.domain.errors import KakaoTalkError

# Non-HGLOBAL / GDI handle formats that must NOT be passed to GlobalLock/GlobalSize.
_NON_HGLOBAL_FORMATS = {
    CF_BITMAP,
    CF_METAFILEPICT,
    CF_PALETTE,
    CF_ENHMETAFILE,
    CF_OWNERDISPLAY,
    CF_DSPBITMAP,
    CF_DSPMETAFILEPICT,
    CF_DSPENHMETAFILE,
}


def _is_copyable_hglobal_format(fmt: int) -> bool:
    if fmt in _NON_HGLOBAL_FORMATS:
        return False
    # Private clipboard range (0x0200-0x02FF) and GDI object range (0x0300-0x03FF)
    if 0x0200 <= fmt <= 0x03FF:
        return False
    return True


def open_clipboard_with_retry(retries: int = 12, delay_s: float = 0.025) -> None:
    for _ in range(retries):
        if user32.OpenClipboard(None):
            return
        time.sleep(delay_s)
    raise KakaoTalkError("Windows 클립보드를 열 수 없습니다. 다른 프로그램이 사용 중일 수 있습니다.")


def read_clipboard_text() -> str | None:
    if not user32.IsClipboardFormatAvailable(CF_UNICODETEXT):
        return None
    open_clipboard_with_retry()
    try:
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return None
        ptr = kernel32.GlobalLock(handle)
        if not ptr:
            return None
        try:
            return ctypes.wstring_at(ptr)
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


def write_clipboard_text(text: str) -> None:
    encoded = (text + "\0").encode("utf-16-le")
    hmem = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(encoded))
    if not hmem:
        raise KakaoTalkError("클립보드 메모리 할당에 실패했습니다.")
    ptr = kernel32.GlobalLock(hmem)
    if not ptr:
        kernel32.GlobalFree(hmem)
        raise KakaoTalkError("클립보드 메모리 잠금에 실패했습니다.")
    ctypes.memmove(ptr, encoded, len(encoded))
    kernel32.GlobalUnlock(hmem)

    open_clipboard_with_retry()
    try:
        user32.EmptyClipboard()
        if not user32.SetClipboardData(CF_UNICODETEXT, hmem):
            kernel32.GlobalFree(hmem)
            raise KakaoTalkError("클립보드 데이터 설정에 실패했습니다.")
    finally:
        user32.CloseClipboard()


def snapshot_all_formats() -> list[tuple[int, bytes]]:
    """Snapshot all HGLOBAL-backed clipboard formats (text, HTML, RTF, HDROP, DIB, etc.)."""
    saved: list[tuple[int, bytes]] = []
    open_clipboard_with_retry()
    try:
        fmt = user32.EnumClipboardFormats(0)
        while fmt != 0:
            if _is_copyable_hglobal_format(fmt):
                handle = user32.GetClipboardData(fmt)
                if handle:
                    size = int(kernel32.GlobalSize(handle))
                    if 0 < size <= 64 * 1024 * 1024:
                        ptr = kernel32.GlobalLock(handle)
                        if ptr:
                            try:
                                buf = ctypes.string_at(ptr, size)
                                saved.append((int(fmt), buf))
                            finally:
                                kernel32.GlobalUnlock(handle)
            fmt = user32.EnumClipboardFormats(fmt)
    finally:
        user32.CloseClipboard()
    return saved


def restore_all_formats(saved: list[tuple[int, bytes]]) -> None:
    """Restore previously snapshotted clipboard formats (or empty if originally empty)."""
    open_clipboard_with_retry()
    try:
        user32.EmptyClipboard()
        for fmt, raw in saved:
            if not raw:
                continue
            hmem = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(raw))
            if not hmem:
                continue
            ptr = kernel32.GlobalLock(hmem)
            if not ptr:
                kernel32.GlobalFree(hmem)
                continue
            ctypes.memmove(ptr, raw, len(raw))
            kernel32.GlobalUnlock(hmem)
            if not user32.SetClipboardData(fmt, hmem):
                kernel32.GlobalFree(hmem)
    finally:
        user32.CloseClipboard()


class Win32ClipboardAdapter:
    """ClipboardPort implementation preserving multi-format Windows clipboard state."""

    @contextlib.contextmanager
    def preserve(self) -> Iterator[None]:
        saved: list[tuple[int, bytes]] | None = None
        try:
            saved = snapshot_all_formats()
        except Exception:
            saved = None
        try:
            yield
        finally:
            if saved is not None:
                try:
                    restore_all_formats(saved)
                except Exception:
                    pass
