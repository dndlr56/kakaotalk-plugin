"""Read-only and non-sending KakaoTalk application use cases."""

from __future__ import annotations

from typing import Literal

from kakaotalk_mcp.domain.models import (
    AttachmentResult,
    KakaoEnvironmentSnapshot,
    MainListRow,
    ProbeReport,
    RoomReadResult,
    SearchHitResult,
)
from kakaotalk_mcp.domain.transcript_parser import (
    filter_since_date,
    merge_transcript_pages,
    parse_transcript,
)
from kakaotalk_mcp.ports.interfaces import (
    KakaoAutomationPort,
    ResolvedRoomHandle,
    SearchScope,
)


class ChatReaderService:
    """Orchestrates chat discovery, triage, history reading, search, and attachment OCR."""

    def __init__(self, automation: KakaoAutomationPort) -> None:
        self._automation = automation

    def get_environment(self) -> KakaoEnvironmentSnapshot:
        return self._automation.get_environment()

    def run_probe(self) -> ProbeReport:
        return self._automation.run_concurrency_probe()

    def list_chats(
        self,
        *,
        scan_main_list: bool = False,
        tab: Literal["chats", "friends"] = "chats",
        scroll_pages: int = 1,
        unread_only: bool = False,
    ) -> tuple[KakaoEnvironmentSnapshot, list[MainListRow] | None]:
        env = self._automation.get_environment()
        if not scan_main_list or not env.running or env.is_locked or env.main_hwnd is None:
            return env, None

        with self._automation.guard_session(restore_focus=True, keep_open=True):
            rows = self._automation.scan_main_list(tab=tab, scroll_pages=scroll_pages)

        if unread_only:
            rows = [r for r in rows if r.unread_count is not None and r.unread_count > 0]
        return env, rows

    def open_chat(
        self,
        chat_name: str,
        *,
        search_if_closed: bool = True,
        search_in: SearchScope = "auto",
        bring_to_front: bool = True,
    ) -> ResolvedRoomHandle:
        with self._automation.guard_session(restore_focus=not bring_to_front, keep_open=True):
            return self._automation.resolve_room(
                chat_name,
                auto_open=search_if_closed,
                search_in=search_in,
                bring_to_front=bring_to_front,
            )

    def read_chat(
        self,
        chat_name: str,
        *,
        max_messages: int = 30,
        load_more_pages: int = 0,
        since_date: str | None = None,
        auto_open: bool = True,
        search_in: SearchScope = "auto",
        keep_open: bool = False,
    ) -> RoomReadResult:
        with self._automation.guard_session(restore_focus=True, keep_open=keep_open) as tracker:
            room = self._automation.resolve_room(
                chat_name,
                auto_open=auto_open,
                search_in=search_in,
                bring_to_front=False,
                auto_opened_tracker=tracker,
            )
            raw_pages, reached_top = self._automation.read_room_pages(
                room.hwnd,
                load_more_pages=load_more_pages,
            )

        parsed_pages = [parse_transcript(raw) for raw in raw_pages]
        merged = merge_transcript_pages(parsed_pages, newest_first=True)
        if since_date:
            merged = filter_since_date(merged, since_date)

        limit = max(1, max_messages)
        tail = merged[-limit:]
        return RoomReadResult(
            chat_name=room.title,
            hwnd=room.hwnd,
            total_messages=len(merged),
            returned_messages=len(tail),
            messages=tuple(tail),
            pages_loaded=len(raw_pages),
            reached_top=reached_top,
            auto_opened=room.auto_opened,
            kept_open=keep_open or not room.auto_opened,
            has_more=len(merged) > len(tail),
        )

    def search_messages(
        self,
        chat_name: str,
        query: str,
        *,
        match_index: int = 1,
        context_messages: int = 25,
        auto_open: bool = True,
        search_in: SearchScope = "auto",
        keep_open: bool = False,
    ) -> SearchHitResult:
        with self._automation.guard_session(restore_focus=True, keep_open=keep_open) as tracker:
            room = self._automation.resolve_room(
                chat_name,
                auto_open=auto_open,
                search_in=search_in,
                bring_to_front=False,
                auto_opened_tracker=tracker,
            )
            raw_transcript = self._automation.search_in_room(
                room.hwnd,
                query,
                match_index=match_index,
            )

        all_msgs = parse_transcript(raw_transcript)
        q_low = query.strip().lower()
        hit_indices = [
            i
            for i, m in enumerate(all_msgs)
            if q_low in m.text.lower() or q_low in m.sender.lower()
        ]
        hits = [all_msgs[i] for i in hit_indices]
        limit = max(1, context_messages)
        if hit_indices:
            target_idx = hit_indices[max(0, len(hit_indices) - max(1, match_index))]
            half = limit // 2
            start = max(0, target_idx - half)
            end = min(len(all_msgs), start + limit)
            start = max(0, end - limit)
            ctx = all_msgs[start:end]
        else:
            ctx = all_msgs[-limit:]
        return SearchHitResult(
            chat_name=room.title,
            hwnd=room.hwnd,
            query=query,
            match_index=match_index,
            matched_messages=tuple(hits),
            context_messages=tuple(ctx),
            auto_opened=room.auto_opened,
            kept_open=keep_open or not room.auto_opened,
        )

    def read_attachment(
        self,
        chat_name: str,
        *,
        target_hint: str | None = None,
        run_ocr: bool = True,
        save_image: bool = True,
        auto_open: bool = True,
        search_in: SearchScope = "auto",
        keep_open: bool = False,
    ) -> AttachmentResult:
        with self._automation.guard_session(restore_focus=True, keep_open=keep_open) as tracker:
            room = self._automation.resolve_room(
                chat_name,
                auto_open=auto_open,
                search_in=search_in,
                bring_to_front=False,
                auto_opened_tracker=tracker,
            )
            captured = self._automation.capture_room_attachment(
                room.hwnd,
                target_hint=target_hint,
                run_ocr=run_ocr,
                save_image=save_image,
            )

        return AttachmentResult(
            chat_name=room.title,
            hwnd=room.hwnd,
            source=captured.source,
            ocr_text=captured.ocr_text,
            image_path=captured.image_path,
            width=captured.width,
            height=captured.height,
            auto_opened=room.auto_opened,
            kept_open=keep_open or not room.auto_opened,
        )
