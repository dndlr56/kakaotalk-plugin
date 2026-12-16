"""Unit tests for main list OCR clustering, unread badge filtering, and room matching."""

from __future__ import annotations

from kakaotalk_mcp.domain.list_matcher import (
    deduplicate_rows,
    find_best_row_match,
    parse_main_list_rows,
)
from kakaotalk_mcp.domain.models import OcrLine


def _line(
    text: str,
    x: int,
    y: int,
    w: int = 80,
    h: int = 18,
    clean_title: str | None = None,
) -> OcrLine:
    return OcrLine(
        text=text,
        clean_title=clean_title or text,
        x=x,
        y=y,
        width=w,
        height=h,
        cx=x + w // 2,
        cy=y + h // 2,
    )


def test_parse_main_list_rows_separates_member_count_and_red_unread_badge() -> None:
    lines = [
        _line("채팅방 2", 10, 5),  # section header -> skipped
        _line("0가족톡 4", 60, 30, clean_title="0가족톡 4"),
        _line("오후 3:15", 260, 30, w=50),
        _line("주말에 뭐 먹지?", 60, 56),
        _line("12", 285, 56, w=20),  # red unread badge
        _line("집", 60, 115),
        _line("어제", 260, 115, w=40),
        _line("다녀왔어", 60, 140),
        _line("99", 285, 140, w=20),  # suppose pixel check says NOT red
    ]
    rows = parse_main_list_rows(
        lines,
        ctrl_width=340,
        red_badge_checker=lambda x, y, w, h: y < 100,
    )
    assert len(rows) == 2
    assert rows[0].title == "가족톡"
    assert rows[0].member_count == 4
    assert rows[0].preview == "주말에 뭐 먹지?"
    assert rows[0].timestamp == "오후 3:15"
    assert rows[0].unread_count == 12

    assert rows[1].title == "집"
    assert rows[1].unread_count is None


def test_one_char_query_never_matches_substring() -> None:
    rows = parse_main_list_rows(
        [
            _line("스터디 모집 공고", 60, 30),
            _line("집", 60, 110),
        ],
        ctrl_width=340,
    )
    hit = find_best_row_match(rows, "집")
    assert hit is not None
    assert hit.title == "집"

    no_hit = find_best_row_match([rows[0]], "집")
    assert no_hit is None

    group_rows = parse_main_list_rows([_line("집4", 60, 110)], ctrl_width=340)
    group_hit = find_best_row_match(group_rows, "집")
    assert group_hit is not None and group_hit.title == "집4"


def test_deduplicate_rows_preserves_first_seen_order() -> None:
    p1 = parse_main_list_rows([_line("방A", 60, 30), _line("방B", 60, 110)], ctrl_width=340)
    p2 = parse_main_list_rows([_line("방B", 60, 30), _line("방C", 60, 110)], ctrl_width=340)
    merged = deduplicate_rows([p1, p2])
    assert [r.title for r in merged] == ["방A", "방B", "방C"]


def test_misread_far_left_section_header_never_swallows_friend_row() -> None:
    # Real KakaoTalk Friends SearchListCtrl geometry: "친구 1" misread as "진구 1" at x=26, y=10
    lines = [
        _line("진구 1", 26, 10, w=38, h=13, clean_title="진구"),
        _line("김건운 공명19", 91, 58, w=96, h=15, clean_title="김건운 공명19"),
    ]
    rows = parse_main_list_rows(lines, ctrl_width=407)
    assert len(rows) == 1
    assert rows[0].title == "김건운 공명19"
    assert rows[0].click_y == 65

    hit_partial = find_best_row_match(rows, "건운")
    hit_full = find_best_row_match(rows, "김건운")
    assert hit_partial is not None and hit_partial.title == "김건운 공명19"
    assert hit_full is not None and hit_full.title == "김건운 공명19"
