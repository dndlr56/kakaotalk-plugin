"""In-process Windows local Korean OCR (WinRT), red-badge pixel check, and PNG export."""

from __future__ import annotations

import asyncio
import ctypes
import ctypes.wintypes as wt
import struct
import tempfile
import time
import zlib
from pathlib import Path
from typing import Any

from kakaotalk_mcp.adapters.outbound.win32_api import (
    BI_RGB,
    BITMAPINFO,
    BITMAPINFOHEADER,
    DIB_RGB_COLORS,
    HALFTONE,
    PW_CLIENTONLY,
    PW_RENDERFULLCONTENT,
    SRCCOPY,
    gdi32,
    user32,
)
from kakaotalk_mcp.domain.errors import AttachmentError
from kakaotalk_mcp.domain.list_matcher import (
    parse_main_list_rows,
    split_title_and_member_count,
)
from kakaotalk_mcp.domain.models import MainListRow, OcrLine
from kakaotalk_mcp.ports.interfaces import CapturedImageData


def capture_control_bgra(hwnd: int, scale: int = 2) -> tuple[int, int, bytes] | None:
    """Capture the client area of hwnd via PrintWindow into a top-down BGRA8 buffer."""
    rect = wt.RECT()
    if not user32.GetClientRect(hwnd, ctypes.byref(rect)):
        return None
    w = int(rect.right - rect.left)
    h = int(rect.bottom - rect.top)
    if w < 10 or h < 10:
        return None

    hwnd_dc = user32.GetDC(hwnd)
    if not hwnd_dc:
        return None

    src_dc = src_bmp = old_src = None
    dst_dc = dst_bmp = old_dst = None
    try:
        src_dc = gdi32.CreateCompatibleDC(hwnd_dc)
        src_bmp = gdi32.CreateCompatibleBitmap(hwnd_dc, w, h)
        old_src = gdi32.SelectObject(src_dc, src_bmp)

        ok = bool(user32.PrintWindow(hwnd, src_dc, PW_CLIENTONLY | PW_RENDERFULLCONTENT))
        if not ok:
            ok = bool(gdi32.BitBlt(src_dc, 0, 0, w, h, hwnd_dc, 0, 0, SRCCOPY))
        if not ok:
            return None

        out_w = w * scale
        out_h = h * scale
        if scale > 1:
            dst_dc = gdi32.CreateCompatibleDC(hwnd_dc)
            dst_bmp = gdi32.CreateCompatibleBitmap(hwnd_dc, out_w, out_h)
            old_dst = gdi32.SelectObject(dst_dc, dst_bmp)
            gdi32.SetStretchBltMode(dst_dc, HALFTONE)
            gdi32.SetBrushOrgEx(dst_dc, 0, 0, None)
            gdi32.StretchBlt(dst_dc, 0, 0, out_w, out_h, src_dc, 0, 0, w, h, SRCCOPY)
            read_dc, read_bmp = dst_dc, dst_bmp
        else:
            read_dc, read_bmp = src_dc, src_bmp

        bmi = BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = out_w
        bmi.bmiHeader.biHeight = -out_h
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = BI_RGB

        buf = (ctypes.c_ubyte * (out_w * out_h * 4))()
        rows = gdi32.GetDIBits(read_dc, read_bmp, 0, out_h, buf, ctypes.byref(bmi), DIB_RGB_COLORS)
        if rows <= 0:
            return None

        raw = bytes(buf)
        if not any(raw[: min(len(raw), 4096)]):
            gdi32.BitBlt(src_dc, 0, 0, w, h, hwnd_dc, 0, 0, SRCCOPY)
            if scale > 1 and dst_dc is not None:
                gdi32.StretchBlt(dst_dc, 0, 0, out_w, out_h, src_dc, 0, 0, w, h, SRCCOPY)
            rows = gdi32.GetDIBits(read_dc, read_bmp, 0, out_h, buf, ctypes.byref(bmi), DIB_RGB_COLORS)
            if rows <= 0:
                return None
            raw = bytes(buf)

        return out_w, out_h, raw
    finally:
        if old_dst and dst_dc:
            gdi32.SelectObject(dst_dc, old_dst)
        if dst_bmp:
            gdi32.DeleteObject(dst_bmp)
        if dst_dc:
            gdi32.DeleteDC(dst_dc)
        if old_src and src_dc:
            gdi32.SelectObject(src_dc, old_src)
        if src_bmp:
            gdi32.DeleteObject(src_bmp)
        if src_dc:
            gdi32.DeleteDC(src_dc)
        user32.ReleaseDC(hwnd, hwnd_dc)


def has_red_badge_pixels(
    bgra: bytes,
    img_w: int,
    img_h: int,
    x: int,
    y: int,
    w: int,
    h: int,
    scale: int = 2,
) -> bool:
    """Verify whether a bounding box in control coordinates overlaps KakaoTalk's red unread badge."""
    pad = 6 * scale
    x0 = max(0, x * scale - pad)
    y0 = max(0, y * scale - pad)
    x1 = min(img_w, (x + w) * scale + pad)
    y1 = min(img_h, (y + h) * scale + pad)

    red_hits = 0
    stride = img_w * 4
    for py in range(y0, y1, max(1, scale)):
        row_off = py * stride
        for px in range(x0, x1, max(1, scale)):
            off = row_off + px * 4
            b = bgra[off]
            g = bgra[off + 1]
            r = bgra[off + 2]
            if r >= 185 and g <= 95 and b <= 95:
                red_hits += 1
                if red_hits >= 4:
                    return True
    return False


def encode_bgra_to_png(width: int, height: int, bgra: bytes) -> bytes:
    """Encode a top-down BGRA8 buffer to a 24-bit RGB PNG using only Python stdlib."""
    rgb_rows = bytearray()
    stride = width * 4
    for y in range(height):
        rgb_rows.append(0)  # PNG filter type 0 (None)
        row_start = y * stride
        row = bgra[row_start : row_start + stride]
        # Convert BGRA -> RGB per pixel cleanly via slice assignment
        rgb = bytearray((width * 3))
        rgb[0::3] = row[2::4]
        rgb[1::3] = row[1::4]
        rgb[2::3] = row[0::4]
        rgb_rows.extend(rgb)

    compressed = zlib.compress(bytes(rgb_rows), level=6)

    def _chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", compressed)
        + _chunk(b"IEND", b"")
    )


def save_attachment_png(width: int, height: int, bgra: bytes, max_keep: int = 30) -> str:
    """Persist captured BGRA image under %TEMP%/kakaotalk_mcp_attachments with rotation cleanup."""
    root = (Path(tempfile.gettempdir()) / "kakaotalk_mcp_attachments").resolve()
    root.mkdir(parents=True, exist_ok=True)
    filename = f"att_{int(time.time() * 1000)}.png"
    target = (root / filename).resolve()
    if target.parent != root:
        raise AttachmentError("임시 첨부 이미지 경로 검증에 실패했습니다.")

    target.write_bytes(encode_bgra_to_png(width, height, bgra))

    pngs = sorted(root.glob("att_*.png"), key=lambda p: p.stat().st_mtime, reverse=True)
    for stale in pngs[max_keep:]:
        try:
            stale.unlink(missing_ok=True)
        except Exception:
            pass

    return str(target)


def _extract_clean_title(words: list[Any], ctrl_width: int, scale: int) -> str:
    right_cutoff = ctrl_width * 0.72 * scale
    title_words = [
        (w.text or "").strip()
        for w in words
        if w.bounding_rect.x <= right_cutoff and (w.text or "").strip()
    ]
    joined = " ".join(title_words).strip()
    clean, _ = split_title_and_member_count(joined)
    return clean


async def _recognize_bgra_async(out_w: int, out_h: int, raw: bytes, scale: int) -> list[OcrLine]:
    from winrt.windows.globalization import Language
    from winrt.windows.graphics.imaging import BitmapAlphaMode, BitmapPixelFormat, SoftwareBitmap
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage.streams import Buffer

    engine = OcrEngine.try_create_from_language(Language("ko"))
    if engine is None:
        engine = OcrEngine.try_create_from_user_profile_languages()
    if engine is None:
        return []

    buf = Buffer(len(raw))
    buf.length = len(raw)
    mv = memoryview(buf)
    mv[:] = raw

    bmp = SoftwareBitmap.create_copy_from_buffer(
        buf,
        BitmapPixelFormat.BGRA8,
        out_w,
        out_h,
        BitmapAlphaMode.IGNORE,
    )
    res = await engine.recognize_async(bmp)

    ctrl_w = out_w // scale
    items: list[OcrLine] = []
    for line in res.lines:
        words = list(line.words)
        if not words:
            continue
        x0 = min(w.bounding_rect.x for w in words) / scale
        y0 = min(w.bounding_rect.y for w in words) / scale
        x1 = max(w.bounding_rect.x + w.bounding_rect.width for w in words) / scale
        y1 = max(w.bounding_rect.y + w.bounding_rect.height for w in words) / scale
        raw_text = (line.text or "").strip()
        clean = _extract_clean_title(words, ctrl_w, scale)
        items.append(
            OcrLine(
                text=raw_text,
                clean_title=clean or raw_text,
                x=int(round(x0)),
                y=int(round(y0)),
                width=max(1, int(round(x1 - x0))),
                height=max(1, int(round(y1 - y0))),
                cx=int(round((x0 + x1) / 2.0)),
                cy=int(round((y0 + y1) / 2.0)),
            )
        )
    items.sort(key=lambda it: (it.y, it.x))
    return items


class WinRtOcrAdapter:
    """OcrPort implementation backed by GDI PrintWindow + WinRT Windows.Media.Ocr."""

    def capture_and_read_lines(self, hwnd: int, scale: int = 2) -> tuple[int, list[OcrLine]]:
        captured = capture_control_bgra(hwnd, scale=scale)
        if captured is None:
            return 0, []
        out_w, out_h, raw = captured
        try:
            lines = asyncio.run(_recognize_bgra_async(out_w, out_h, raw, scale=scale))
        except Exception:
            lines = []
        return out_w // scale, lines

    def scan_chat_list_rows(self, hwnd: int, scale: int = 2) -> list[MainListRow]:
        captured = capture_control_bgra(hwnd, scale=scale)
        if captured is None:
            return []
        out_w, out_h, raw = captured
        try:
            lines = asyncio.run(_recognize_bgra_async(out_w, out_h, raw, scale=scale))
        except Exception:
            return []

        ctrl_w = out_w // scale
        return parse_main_list_rows(
            lines,
            ctrl_width=ctrl_w,
            red_badge_checker=lambda x, y, w, h: has_red_badge_pixels(
                raw, out_w, out_h, x, y, w, h, scale=scale
            ),
        )

    def capture_image_and_ocr(
        self,
        hwnd: int,
        run_ocr: bool = True,
        save_png: bool = True,
        source: str = "chat_window",
    ) -> CapturedImageData:
        captured = capture_control_bgra(hwnd, scale=1)
        if captured is None:
            raise AttachmentError("대상 창에서 이미지 영역을 캡처하지 못했습니다.")
        w, h, raw = captured

        ocr_text = ""
        if run_ocr:
            upscaled = capture_control_bgra(hwnd, scale=2)
            if upscaled is not None:
                uw, uh, uraw = upscaled
                try:
                    lines = asyncio.run(_recognize_bgra_async(uw, uh, uraw, scale=2))
                    ocr_text = "\n".join(it.text for it in lines if it.text.strip())
                except Exception:
                    ocr_text = ""

        image_path = save_attachment_png(w, h, raw) if save_png else None
        return CapturedImageData(
            width=w,
            height=h,
            bgra=raw,
            ocr_text=ocr_text,
            image_path=image_path,
            source=source,
        )
