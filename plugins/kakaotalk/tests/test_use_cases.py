"""Hexagonal end-to-end tests for ChatReaderService and ChatWriterService using fakes."""

from __future__ import annotations

import pytest

from fakes import FakeKakaoAutomationAdapter
from kakaotalk_mcp.application.chat_reader import ChatReaderService
from kakaotalk_mcp.application.chat_writer import ChatWriterService
from kakaotalk_mcp.domain.errors import SendVerificationError, TokenInvalidError


def test_unread_triage_list_chats() -> None:
    adapter = FakeKakaoAutomationAdapter()
    reader = ChatReaderService(adapter)

    env, unread = reader.list_chats(scan_main_list=True, scroll_pages=2, unread_only=True)
    assert env.running is True
    assert unread is not None
    assert [r.title for r in unread] == ["가족톡"]
    assert unread[0].unread_count == 3


def test_read_chat_load_more_and_auto_close() -> None:
    adapter = FakeKakaoAutomationAdapter()
    reader = ChatReaderService(adapter)

    res = reader.read_chat("가족톡", load_more_pages=2, keep_open=False)
    assert res.auto_opened is True
    assert res.kept_open is False
    assert [m.text for m in res.messages] == [
        "다들 잘 지내죠?",
        "이번 주 일요일 어때?",
        "좋아요!",
    ]
    assert adapter.closed_on_exit == [2002]


def test_search_and_attachment() -> None:
    adapter = FakeKakaoAutomationAdapter()
    reader = ChatReaderService(adapter)

    hit = reader.search_messages("나와의 채팅", "계약서")
    assert len(hit.matched_messages) == 1
    assert "계약서" in hit.matched_messages[0].text

    att = reader.read_attachment("나와의 채팅", target_hint="viewer_only")
    assert att.source == "photo_viewer"
    assert "15,000원" in att.ocr_text
    assert att.image_path == "C:\\temp\\att_test.png"


def test_draft_and_two_step_send_flow() -> None:
    adapter = FakeKakaoAutomationAdapter()
    writer = ChatWriterService(adapter)

    draft = writer.draft_reply("나와의 채팅", "초안 테스트", bring_to_front=False)
    assert draft.sent is False
    assert draft.brought_to_front is False
    assert adapter.drafted[-1] == (2001, "초안 테스트", True, False)

    permit = writer.prepare_send("가족톡", "일요일 1시에 봐요", stage_draft=False)
    assert permit.sent is False
    assert permit.auto_opened is True
    # Must NOT have closed the auto-opened room during prepare_send!
    assert 2002 not in adapter.closed_on_exit

    receipt = writer.confirm_send(permit.send_token, keep_open=False)
    assert receipt.sent is True
    assert receipt.verified_input_cleared is True
    assert adapter.sent_calls[-1] == (2002, "가족톡", "일요일 1시에 봐요")
    assert 2002 in adapter.closed_on_exit

    # Replay must fail
    with pytest.raises(TokenInvalidError):
        writer.confirm_send(permit.send_token)


def test_confirm_send_aborts_if_window_title_changed() -> None:
    adapter = FakeKakaoAutomationAdapter()
    writer = ChatWriterService(adapter)

    permit = writer.prepare_send("나와의 채팅", "비밀 메시지")
    adapter.live_titles[2001] = "다른 사람 방"

    with pytest.raises(SendVerificationError):
        writer.confirm_send(permit.send_token)
    assert adapter.sent_calls == []


def test_search_messages_centers_context_around_match_index() -> None:
    adapter = FakeKakaoAutomationAdapter()
    lines = ["2026년 12월 10일 목요일"]
    for i in range(1, 31):
        if i in (5, 25):
            lines.append(f"[철수] [오후 1:{i:02d}] 예약 {i}번 확인")
        else:
            lines.append(f"[영희] [오후 1:{i:02d}] 일반 대화 {i}")
    adapter.search_hits[2001] = "\n".join(lines)
    reader = ChatReaderService(adapter)

    # match_index=2 selects the 2nd newest hit (the older match at index 4 / message #5)
    hit = reader.search_messages("나와의 채팅", "예약", match_index=2, context_messages=5)
    assert len(hit.matched_messages) == 2
    ctx_texts = [m.text for m in hit.context_messages]
    assert len(ctx_texts) == 5
    assert "예약 5번 확인" in ctx_texts
    assert "일반 대화 3" in ctx_texts
    assert "일반 대화 7" in ctx_texts
    assert "일반 대화 30" not in ctx_texts
