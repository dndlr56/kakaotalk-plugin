"""Local Korean RapidOCR (ONNXRuntime) adapter with lazy load, idle memory unload, and WinRT fallback."""

from __future__ import annotations

import contextlib
import gc
import logging
import sys
import threading
import time
from typing import Any, Callable, Sequence

import numpy as np

from kakaotalk_mcp.adapters.outbound.winrt_ocr import (
    WinRtOcrAdapter,
    capture_control_bgra,
    has_red_badge_pixels,
    save_attachment_png,
)
from kakaotalk_mcp.domain.errors import AttachmentError
from kakaotalk_mcp.domain.list_matcher import (
    parse_main_list_rows,
    split_title_and_member_count,
)
from kakaotalk_mcp.domain.models import MainListRow, OcrLine
from kakaotalk_mcp.ports.interfaces import CapturedImageData

logger = logging.getLogger("kakaotalk_mcp.rapid_ocr")


def _default_engine_factory() -> Any:
    """Create a RapidOCR ONNXRuntime Korean PP-OCRv5 mobile engine."""
    with contextlib.redirect_stdout(sys.stderr):
        # Silence RapidOCR's internal logger before instantiating so stdout stays pure JSON-RPC.
        for name in ("RapidOCR", "rapidocr"):
            lg = logging.getLogger(name)
            lg.setLevel(logging.ERROR)
            lg.propagate = False
        from rapidocr import EngineType, LangRec, ModelType, OCRVersion, RapidOCR

        return RapidOCR(
            params={
                "Global.use_cls": False,
                "Rec.engine_type": EngineType.ONNXRUNTIME,
                "Rec.lang_type": LangRec.KOREAN,
                "Rec.ocr_version": OCRVersion.PPOCRV5,
                "Rec.model_type": ModelType.MOBILE,
            }
        )


def boxes_to_ocr_lines(
    boxes: Sequence[Any] | None,
    txts: Sequence[str] | None,
    scale: int,
) -> list[OcrLine]:
    """Convert RapidOCR polygon boxes and texts into normalized OcrLine objects."""
    if boxes is None or txts is None:
        return []

    items: list[OcrLine] = []
    for box, text in zip(boxes, txts):
        raw_text = (text or "").strip()
        if not raw_text:
            continue
        xs = [float(pt[0]) for pt in box]
        ys = [float(pt[1]) for pt in box]
        x0 = min(xs) / scale
        y0 = min(ys) / scale
        x1 = max(xs) / scale
        y1 = max(ys) / scale
        clean, _ = split_title_and_member_count(raw_text)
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


def bgra_bytes_to_bgr_array(raw: bytes, width: int, height: int) -> np.ndarray:
    """Slice top-down BGRA8 buffer to a contiguous HxWx3 BGR uint8 ndarray."""
    bgra = np.frombuffer(raw, dtype=np.uint8).reshape((height, width, 4))
    return np.ascontiguousarray(bgra[:, :, :3])


class RapidOcrAdapter:
    """OcrPort using RapidOCR Korean ONNX with lazy init, 5-min idle unload, and WinRT fallback."""

    def __init__(
        self,
        *,
        idle_unload_seconds: float = 300.0,
        engine_factory: Callable[[], Any] | None = None,
        fallback: WinRtOcrAdapter | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._idle_unload_seconds = idle_unload_seconds
        self._engine_factory = engine_factory or _default_engine_factory
        self._fallback = fallback or WinRtOcrAdapter()
        self._clock = clock
        self._lock = threading.Lock()
        self._engine: Any = None
        self._last_used: float = 0.0
        self._timer: threading.Timer | None = None

    @property
    def is_loaded(self) -> bool:
        with self._lock:
            return self._engine is not None

    def unload(self) -> None:
        """Explicitly release the ONNXRuntime session and trigger garbage collection."""
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None
            had_engine = self._engine is not None
            self._engine = None
        if had_engine:
            gc.collect()

    def _schedule_idle_unload_locked(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        if self._idle_unload_seconds <= 0:
            return
        timer = threading.Timer(self._idle_unload_seconds, self._on_idle_timer)
        timer.daemon = True
        timer.start()
        self._timer = timer

    def _on_idle_timer(self) -> None:
        should_collect = False
        with self._lock:
            if self._engine is not None and (self._clock() - self._last_used) >= self._idle_unload_seconds:
                self._engine = None
                self._timer = None
                should_collect = True
        if should_collect:
            gc.collect()

    def _run_on_bgra(self, out_w: int, out_h: int, raw: bytes, scale: int) -> list[OcrLine]:
        bgr = bgra_bytes_to_bgr_array(raw, out_w, out_h)
        with self._lock:
            if self._engine is None:
                self._engine = self._engine_factory()
            engine = self._engine
            self._last_used = self._clock()
            self._schedule_idle_unload_locked()
            with contextlib.redirect_stdout(sys.stderr):
                result = engine(bgr)
            self._last_used = self._clock()

        boxes = getattr(result, "boxes", None)
        txts = getattr(result, "txts", None)
        return boxes_to_ocr_lines(boxes, txts, scale=scale)

    def capture_and_read_lines(self, hwnd: int, scale: int = 2) -> tuple[int, list[OcrLine]]:
        captured = capture_control_bgra(hwnd, scale=scale)
        if captured is None:
            return 0, []
        out_w, out_h, raw = captured
        try:
            lines = self._run_on_bgra(out_w, out_h, raw, scale=scale)
            return out_w // scale, lines
        except Exception as err:
            logger.warning("RapidOCR failed, falling back to WinRT OCR: %s", err)
            return self._fallback.capture_and_read_lines(hwnd, scale=scale)

    def scan_chat_list_rows(self, hwnd: int, scale: int = 2) -> list[MainListRow]:
        captured = capture_control_bgra(hwnd, scale=scale)
        if captured is None:
            return []
        out_w, out_h, raw = captured
        try:
            lines = self._run_on_bgra(out_w, out_h, raw, scale=scale)
        except Exception as err:
            logger.warning("RapidOCR list scan failed, falling back to WinRT OCR: %s", err)
            return self._fallback.scan_chat_list_rows(hwnd, scale=scale)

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
                    lines = self._run_on_bgra(uw, uh, uraw, scale=2)
                    ocr_text = "\n".join(it.text for it in lines if it.text.strip())
                except Exception as err:
                    logger.warning("RapidOCR attachment OCR failed, falling back to WinRT: %s", err)
                    return self._fallback.capture_image_and_ocr(
                        hwnd, run_ocr=True, save_png=save_png, source=source
                    )

        image_path = save_attachment_png(w, h, raw) if save_png else None
        return CapturedImageData(
            width=w,
            height=h,
            bgra=raw,
            ocr_text=ocr_text,
            image_path=image_path,
            source=source,
        )
