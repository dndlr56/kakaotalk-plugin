"""Unit tests for transcript parsing, message kinds, date filtering, and scroll page merging."""

from __future__ import annotations

from kakaotalk_mcp.domain.transcript_parser import (
    filter_since_date,
    merge_transcript_pages,
    parse_transcript,
)


def test_parse_korean_transcript_multiline_and_kinds() -> None:
    raw = """--------------- 2026년 12월 14일 월요일 ---------------
[홍길동] [오전 9:15] 안녕하세요
오늘 오후 3시에 회의 가능합니다.
[김철수] [오후 1:02] 사진
[김철수] [오후 1:03] 이모티콘
[김철수] [오후 1:04] 삭제된 메시지입니다.
[김철수] [오후 1:05] https://example.com
"""
    msgs = parse_transcript(raw)
    assert len(msgs) == 5
    assert msgs[0].date == "2026-12-14"
    assert msgs[0].sender == "홍길동"
    assert msgs[0].time == "오전 9:15"
    assert msgs[0].text == "안녕하세요\n오늘 오후 3시에 회의 가능합니다."
    assert msgs[0].kind == "text"
    assert msgs[1].kind == "photo"
    assert msgs[2].kind == "emoticon"
    assert msgs[3].kind == "deleted"
    assert msgs[4].kind == "link"


def test_parse_english_transcript_format() -> None:
    raw = """Monday, December 15, 2026
[Alice] [9:05 AM] Good morning!
[Bob] [10:30 PM] File: report.pdf
"""
    msgs = parse_transcript(raw)
    assert len(msgs) == 2
    assert msgs[0].date == "2026-12-15"
    assert msgs[0].sender == "Alice"
    assert msgs[0].time == "9:05 AM"
    assert msgs[1].kind == "file"


def test_merge_transcript_pages_deduplicates_overlap_and_preserves_order() -> None:
    page_newest = parse_transcript(
        """2026년 12월 15일 화요일
[A] [오후 1:00] 둘
[B] [오후 1:05] 셋
[A] [오후 1:10] 넷
"""
    )
    page_older = parse_transcript(
        """2026년 12월 14일 월요일
[A] [오후 11:00] 하나
2026년 12월 15일 화요일
[A] [오후 1:00] 둘
[B] [오후 1:05] 셋
"""
    )
    merged = merge_transcript_pages([page_newest, page_older], newest_first=True)
    assert [m.text for m in merged] == ["하나", "둘", "셋", "넷"]
    assert merged[0].date == "2026-12-14"
    assert merged[-1].date == "2026-12-15"


def test_filter_since_date() -> None:
    raw = """2026년 12월 10일 목요일
[A] [오전 9:00] 옛날
2026년 12월 14일 월요일
[B] [오전 10:00] 어제
2026년 12월 15일 화요일
[C] [오전 11:00] 오늘
"""
    msgs = parse_transcript(raw)
    filtered = filter_since_date(msgs, "2026-12-14")
    assert [m.text for m in filtered] == ["어제", "오늘"]
