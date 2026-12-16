"""Two-step confirmation token policy for safe message sending."""

from __future__ import annotations

import hashlib
import secrets
import time
from dataclasses import dataclass
from typing import Callable

from kakaotalk_mcp.domain.errors import TokenInvalidError


@dataclass
class PendingSendRecord:
    """Internal token record bound to target window, title, and message hash."""

    token: str
    hwnd: int
    chat_name: str
    message: str
    message_sha256: str
    auto_opened: bool
    expires_at: float
    used: bool = False


class SendTokenStore:
    """In-memory single-use TTL token store for 2-step confirmed sending."""

    def __init__(
        self,
        ttl_seconds: float = 120.0,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._ttl_seconds = ttl_seconds
        self._clock = clock or time.monotonic
        self._records: dict[str, PendingSendRecord] = {}

    @property
    def ttl_seconds(self) -> float:
        return self._ttl_seconds

    @staticmethod
    def hash_message(message: str) -> str:
        return hashlib.sha256(message.encode("utf-8")).hexdigest()

    def purge_expired(self) -> None:
        now = self._clock()
        stale = [k for k, v in self._records.items() if v.used or now > v.expires_at]
        for key in stale:
            self._records.pop(key, None)

    def issue(
        self,
        hwnd: int,
        chat_name: str,
        message: str,
        auto_opened: bool,
    ) -> PendingSendRecord:
        """Issue a fresh 1-time confirmation token bound to room and message hash."""
        self.purge_expired()
        token = secrets.token_urlsafe(18)
        record = PendingSendRecord(
            token=token,
            hwnd=hwnd,
            chat_name=chat_name,
            message=message,
            message_sha256=self.hash_message(message),
            auto_opened=auto_opened,
            expires_at=self._clock() + self._ttl_seconds,
        )
        self._records[token] = record
        return record

    def consume(self, token: str) -> PendingSendRecord:
        """Atomically validate and invalidate a confirmation token (1-time use only)."""
        stripped = token.strip()
        record = self._records.get(stripped)
        if record is None:
            raise TokenInvalidError(
                "유효하지 않거나 이미 만료된 전송 토큰입니다. `kakaotalk_prepare_send`를 다시 호출해 새 토큰을 발급받아 주세요."
            )
        if record.used:
            raise TokenInvalidError(
                "이미 사용된 전송 토큰입니다(재사용 차단). 다시 전송하려면 `kakaotalk_prepare_send`로 새 토큰을 발급받으세요."
            )
        if self._clock() > record.expires_at:
            record.used = True
            raise TokenInvalidError(
                "전송 확인 토큰 유효시간(120초)이 만료되었습니다. `kakaotalk_prepare_send`로 다시 확인 후 진행해 주세요."
            )
        record.used = True
        return record
