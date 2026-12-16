"""Unit tests for 2-step confirmation SendTokenStore policy."""

from __future__ import annotations

import pytest

from kakaotalk_mcp.domain.errors import TokenInvalidError
from kakaotalk_mcp.domain.send_policy import SendTokenStore


def test_token_single_use_and_replay_blocked() -> None:
    now = [100.0]
    store = SendTokenStore(ttl_seconds=120.0, clock=lambda: now[0])
    rec = store.issue(hwnd=123, chat_name="나와의 채팅", message="테스트", auto_opened=False)

    consumed = store.consume(rec.token)
    assert consumed.hwnd == 123
    assert consumed.chat_name == "나와의 채팅"
    assert consumed.message == "테스트"

    with pytest.raises(TokenInvalidError):
        store.consume(rec.token)


def test_token_expiration_enforced() -> None:
    now = [100.0]
    store = SendTokenStore(ttl_seconds=120.0, clock=lambda: now[0])
    rec = store.issue(hwnd=123, chat_name="나와의 채팅", message="테스트", auto_opened=True)

    now[0] = 221.0
    with pytest.raises(TokenInvalidError):
        store.consume(rec.token)


def test_unknown_token_rejected() -> None:
    store = SendTokenStore()
    with pytest.raises(TokenInvalidError):
        store.consume("nonexistent-token")
