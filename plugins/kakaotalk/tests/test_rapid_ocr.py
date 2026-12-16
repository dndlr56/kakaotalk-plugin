"""Unit tests for RapidOcrAdapter lazy loading, idle memory unload, box mapping, and WinRT fallback."""

from __future__ import annotations

import time
from dataclasses import dataclass

from kakaotalk_mcp.adapters.outbound import rapid_ocr
from kakaotalk_mcp.adapters.outbound.rapid_ocr import (
    RapidOcrAdapter,
    bgra_bytes_to_bgr_array,
    boxes_to_ocr_lines,
)
from kakaotalk_mcp.domain.models import OcrLine


@dataclass
class _FakeRapidOutput:
    boxes: list
    txts: list[str]


def test_boxes_to_ocr_lines_scales_and_sorts() -> None:
    boxes = [
        [[180, 116], [372, 116], [372, 146], [180, 146]],
        [[52, 20], [128, 20], [128, 46], [52, 46]],
    ]
    txts = ["김건운 공명19", "친구 1"]
    lines = boxes_to_ocr_lines(boxes, txts, scale=2)
    assert len(lines) == 2
    assert lines[0].text == "친구 1"
    assert lines[0].x == 26 and lines[0].y == 10
    assert lines[1].text == "김건운 공명19"
    assert lines[1].x == 90 and lines[1].y == 58


def test_bgra_bytes_to_bgr_array_strips_alpha() -> None:
    raw = bytes([10, 20, 30, 255]) * 4
    arr = bgra_bytes_to_bgr_array(raw, width=2, height=2)
    assert arr.shape == (2, 2, 3)
    assert tuple(arr[0, 0]) == (10, 20, 30)


def test_rapid_ocr_lazy_init_and_idle_unload(monkeypatch) -> None:
    created = [0]

    def _factory():
        created[0] += 1
        return lambda img: _FakeRapidOutput(
            boxes=[[[120, 60], [260, 60], [260, 90], [120, 90]]],
            txts=["가족톡"],
        )

    monkeypatch.setattr(
        rapid_ocr,
        "capture_control_bgra",
        lambda hwnd, scale=2: (340 * scale, 200 * scale, bytes(340 * scale * 200 * scale * 4)),
    )

    adapter = RapidOcrAdapter(idle_unload_seconds=0.06, engine_factory=_factory)
    assert adapter.is_loaded is False
    assert created[0] == 0

    w, lines = adapter.capture_and_read_lines(123, scale=2)
    assert w == 340
    assert len(lines) == 1 and lines[0].text == "가족톡"
    assert adapter.is_loaded is True
    assert created[0] == 1

    # Wait past idle TTL so daemon timer releases the ONNX session
    time.sleep(0.15)
    assert adapter.is_loaded is False

    # Re-creates lazily on next call
    _, lines2 = adapter.capture_and_read_lines(123, scale=2)
    assert len(lines2) == 1
    assert created[0] == 2
    adapter.unload()
    assert adapter.is_loaded is False


def test_rapid_ocr_falls_back_to_winrt_on_error(monkeypatch) -> None:
    class _FakeWinRt:
        def capture_and_read_lines(self, hwnd: int, scale: int = 2):
            return 300, [OcrLine("폴백방", "폴백방", 60, 30, 80, 15, 100, 37)]

    monkeypatch.setattr(
        rapid_ocr,
        "capture_control_bgra",
        lambda hwnd, scale=2: (600, 400, bytes(600 * 400 * 4)),
    )

    def _broken_factory():
        raise RuntimeError("no onnx model")

    adapter = RapidOcrAdapter(engine_factory=_broken_factory, fallback=_FakeWinRt())  # type: ignore[arg-type]
    w, lines = adapter.capture_and_read_lines(123, scale=2)
    assert w == 300
    assert len(lines) == 1 and lines[0].text == "폴백방"
