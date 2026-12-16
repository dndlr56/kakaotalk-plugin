"""Draft-first and 2-step token-confirmed sending application use cases."""

from __future__ import annotations

from kakaotalk_mcp.domain.models import DraftResult, SendPermit, SendReceipt
from kakaotalk_mcp.domain.send_policy import SendTokenStore
from kakaotalk_mcp.ports.interfaces import KakaoAutomationPort, SearchScope


class ChatWriterService:
    """Orchestrates safe draft pre-filling and 2-step token-verified message sending."""

    def __init__(
        self,
        automation: KakaoAutomationPort,
        token_store: SendTokenStore | None = None,
    ) -> None:
        self._automation = automation
        self._tokens = token_store or SendTokenStore()

    def draft_reply(
        self,
        chat_name: str,
        message: str,
        *,
        replace_existing: bool = True,
        bring_to_front: bool = True,
        auto_open: bool = True,
        search_in: SearchScope = "auto",
    ) -> DraftResult:
        with self._automation.guard_session(restore_focus=not bring_to_front, keep_open=True):
            room = self._automation.resolve_room(
                chat_name,
                auto_open=auto_open,
                search_in=search_in,
                bring_to_front=bring_to_front,
            )
            input_chars = self._automation.draft_to_input(
                room.hwnd,
                message,
                replace_existing=replace_existing,
                bring_to_front=bring_to_front,
            )

        return DraftResult(
            chat_name=room.title,
            hwnd=room.hwnd,
            drafted_chars=len(message),
            input_box_chars=input_chars,
            brought_to_front=bring_to_front,
            sent=False,
        )

    def prepare_send(
        self,
        chat_name: str,
        message: str,
        *,
        stage_draft: bool = False,
        auto_open: bool = True,
        search_in: SearchScope = "auto",
    ) -> SendPermit:
        # Keep the resolved hwnd open (behind prev_fg) so confirm_send can verify live hwnd & title.
        with self._automation.guard_session(restore_focus=True, keep_open=True):
            room = self._automation.resolve_room(
                chat_name,
                auto_open=auto_open,
                search_in=search_in,
                bring_to_front=False,
            )
            if stage_draft:
                self._automation.draft_to_input(
                    room.hwnd,
                    message,
                    replace_existing=True,
                    bring_to_front=False,
                )

        record = self._tokens.issue(
            hwnd=room.hwnd,
            chat_name=room.title,
            message=message,
            auto_opened=room.auto_opened,
        )
        return SendPermit(
            send_token=record.token,
            chat_name=record.chat_name,
            hwnd=record.hwnd,
            message=record.message,
            message_sha256=record.message_sha256,
            expires_in_seconds=int(self._tokens.ttl_seconds),
            auto_opened=record.auto_opened,
            staged_draft=stage_draft,
            sent=False,
        )

    def confirm_send(self, send_token: str, *, keep_open: bool = False) -> SendReceipt:
        record = self._tokens.consume(send_token)
        with self._automation.guard_session(restore_focus=True, keep_open=keep_open) as tracker:
            if record.auto_opened and not keep_open:
                tracker.append(record.hwnd)
            sent_chars, cleared = self._automation.send_verified(
                record.hwnd,
                record.chat_name,
                record.message,
            )

        return SendReceipt(
            chat_name=record.chat_name,
            hwnd=record.hwnd,
            sent_chars=sent_chars,
            sent=True,
            verified_input_cleared=cleared,
        )
