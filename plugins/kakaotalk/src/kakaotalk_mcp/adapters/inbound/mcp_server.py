"""Local FastMCP server for KakaoTalk Assistant (stdio default + Streamable HTTP fallback)."""

from __future__ import annotations

import argparse
import asyncio
import dataclasses
import json
import logging
import sys
from enum import Enum
from typing import Annotated, Any, Literal, NoReturn

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from kakaotalk_mcp.adapters.outbound.win32_automation import Win32KakaoAutomationAdapter
from kakaotalk_mcp.application.chat_reader import ChatReaderService
from kakaotalk_mcp.application.chat_writer import ChatWriterService
from kakaotalk_mcp.domain.errors import KakaoTalkError

# Always log to stderr in stdio MCP servers — never write non-JSON-RPC output to stdout.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger("kakaotalk_mcp")

_MAX_OUTPUT_CHARS = 25_000

mcp = MCPServer("kakaotalk_mcp")
_WIN32_LOCK = asyncio.Lock()
_ADAPTER = Win32KakaoAutomationAdapter()
_READER = ChatReaderService(_ADAPTER)
_WRITER = ChatWriterService(_ADAPTER)


class ResponseFormat(str, Enum):
    MARKDOWN = "markdown"
    JSON = "json"


class _StrictInput(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        validate_assignment=True,
        extra="forbid",
    )


class ListChatsInput(_StrictInput):
    scan_main_list: bool = Field(default=False)
    tab: Literal["chats", "friends"] = Field(default="chats")
    scroll_pages: int = Field(default=1, ge=1, le=8)
    unread_only: bool = Field(default=False)
    include_diagnostics: bool = Field(default=False)
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN)


class OpenChatInput(_StrictInput):
    chat_name: str = Field(..., min_length=1, max_length=200)
    search_if_closed: bool = Field(default=True)
    search_in: Literal["auto", "chats", "friends"] = Field(default="auto")
    bring_to_front: bool = Field(default=True)
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN)


class ReadChatInput(_StrictInput):
    chat_name: str = Field(..., min_length=1, max_length=200)
    max_messages: int = Field(default=30, ge=1, le=200)
    load_more_pages: int = Field(default=0, ge=0, le=15)
    since_date: str | None = Field(default=None)
    auto_open: bool = Field(default=True)
    search_in: Literal["auto", "chats", "friends"] = Field(default="auto")
    keep_open: bool = Field(default=False)
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN)


class SearchMessagesInput(_StrictInput):
    chat_name: str = Field(..., min_length=1, max_length=200)
    query: str = Field(..., min_length=1, max_length=200)
    match_index: int = Field(default=1, ge=1, le=20)
    context_messages: int = Field(default=25, ge=5, le=100)
    auto_open: bool = Field(default=True)
    search_in: Literal["auto", "chats", "friends"] = Field(default="auto")
    keep_open: bool = Field(default=False)
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN)


class ReadAttachmentInput(_StrictInput):
    chat_name: str = Field(..., min_length=1, max_length=200)
    target_hint: str | None = Field(default=None)
    run_ocr: bool = Field(default=True)
    save_image: bool = Field(default=True)
    auto_open: bool = Field(default=True)
    search_in: Literal["auto", "chats", "friends"] = Field(default="auto")
    keep_open: bool = Field(default=False)
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN)


class DraftReplyInput(_StrictInput):
    chat_name: str = Field(..., min_length=1, max_length=200)
    message: str = Field(..., min_length=1, max_length=4000)
    replace_existing: bool = Field(default=True)
    bring_to_front: bool = Field(default=True)
    auto_open: bool = Field(default=True)
    search_in: Literal["auto", "chats", "friends"] = Field(default="auto")
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN)


class PrepareSendInput(_StrictInput):
    chat_name: str = Field(..., min_length=1, max_length=200)
    message: str = Field(..., min_length=1, max_length=4000)
    stage_draft: bool = Field(default=False)
    auto_open: bool = Field(default=True)
    search_in: Literal["auto", "chats", "friends"] = Field(default="auto")
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN)


class ConfirmSendInput(_StrictInput):
    send_token: str = Field(..., min_length=8, max_length=200)
    keep_open: bool = Field(default=False)
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN)


def _raise_tool_error(err: Exception) -> NoReturn:
    if isinstance(err, (KakaoTalkError, ValidationError)):
        raise ToolError(str(err)) from err
    logger.exception("Unexpected error in kakaotalk_mcp")
    raise ToolError(f"Unexpected {type(err).__name__}: {err}") from err


def _to_plain(obj: Any) -> Any:
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return {k: _to_plain(v) for k, v in dataclasses.asdict(obj).items()}
    if isinstance(obj, (list, tuple)):
        return [_to_plain(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _to_plain(v) for k, v in obj.items()}
    return obj


def _bounded_json(payload: dict[str, Any], trim_key: str | None = None) -> str:
    """Serialize payload to JSON, trimming list items cleanly if exceeding _MAX_OUTPUT_CHARS."""
    serializable = _to_plain(payload)
    encoded = json.dumps(serializable, ensure_ascii=False, indent=2)
    if len(encoded) <= _MAX_OUTPUT_CHARS or not trim_key:
        return encoded

    items = serializable.get(trim_key)
    if not isinstance(items, list) or not items:
        return encoded

    trimmed = list(items)
    while trimmed and len(encoded) > _MAX_OUTPUT_CHARS:
        drop = max(1, len(trimmed) // 4)
        trimmed = trimmed[drop:]
        serializable[trim_key] = trimmed
        serializable["truncated"] = True
        serializable["returned_count"] = len(trimmed)
        encoded = json.dumps(serializable, ensure_ascii=False, indent=2)
    return encoded


def _bounded_markdown(lines: list[str]) -> str:
    text = "\n".join(lines)
    if len(text) <= _MAX_OUTPUT_CHARS:
        return text
    kept: list[str] = []
    acc = 0
    for line in lines:
        if acc + len(line) + 1 > _MAX_OUTPUT_CHARS - 80:
            kept.append("\n... (응답 길이 상한으로 일부 항목이 생략되었습니다)")
            break
        kept.append(line)
        acc += len(line) + 1
    return "\n".join(kept)


@mcp.tool(
    name="kakaotalk_list_chats",
    annotations={
        "title": "List Open & Unread KakaoTalk Chats",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
async def kakaotalk_list_chats(
    scan_main_list: Annotated[
        bool,
        Field(description="If true, scan KakaoTalk's main list in the background via local Korean OCR."),
    ] = False,
    tab: Annotated[
        Literal["chats", "friends"],
        Field(description="Main list tab to scan when scan_main_list=true: 'chats' or 'friends'."),
    ] = "chats",
    scroll_pages: Annotated[
        int,
        Field(ge=1, le=8, description="Number of main list scroll pages to capture when scan_main_list=true (1-8)."),
    ] = 1,
    unread_only: Annotated[
        bool,
        Field(description="If true with scan_main_list=true, return only rooms with unread badge counts."),
    ] = False,
    include_diagnostics: Annotated[
        bool,
        Field(description="Include desktop name, PIDs, main_hwnd, and other window counts."),
    ] = False,
    response_format: Annotated[
        ResponseFormat,
        Field(description="Output format: 'markdown' or 'json'."),
    ] = ResponseFormat.MARKDOWN,
) -> str:
    """List open KakaoTalk chat windows and optionally scan the main list in the background."""
    try:
        params = ListChatsInput(
            scan_main_list=scan_main_list,
            tab=tab,
            scroll_pages=scroll_pages,
            unread_only=unread_only,
            include_diagnostics=include_diagnostics,
            response_format=response_format,
        )
        async with _WIN32_LOCK:
            env, rows = await asyncio.to_thread(
                _READER.list_chats,
                scan_main_list=params.scan_main_list,
                tab=params.tab,
                scroll_pages=params.scroll_pages,
                unread_only=params.unread_only,
            )

        if params.response_format == ResponseFormat.JSON:
            payload: dict[str, Any] = {
                "running": env.running,
                "is_locked": env.is_locked,
                "open_chats_count": len(env.open_chats),
                "open_chats": list(env.open_chats),
            }
            if rows is not None:
                payload["main_list_rows"] = rows
            if params.include_diagnostics:
                payload["diagnostics"] = {
                    "desktop": env.desktop,
                    "pids": list(env.pids),
                    "main_hwnd": env.main_hwnd,
                    "main_visible": env.main_visible,
                    "other_windows_count": env.other_windows_count,
                }
            return _bounded_json(payload, trim_key="main_list_rows")

        lines = ["# KakaoTalk Chats", ""]
        if not env.running:
            lines.append("- 상태: **실행 중이 아님** (PC 카카오톡을 먼저 실행해 주세요)")
        elif (
            env.main_hwnd is None
            and not env.open_chats
            and env.other_windows_count == 0
            and env.desktop.lower() != "default"
        ):
            lines.append(
                f"- 상태: **격리 데스크톱(`{env.desktop}`) 감지** — PID {list(env.pids)}는 실행 중이나 "
                "현재 데스크톱에서 창에 접근할 수 없습니다. Streamable HTTP 모드(README 참고)를 사용해 주세요."
            )
        else:
            lock_label = "잠금 모드" if env.is_locked else "정상"
            lines.append(f"- 상태: **실행 중** ({lock_label}) | 열린 채팅방: **{len(env.open_chats)}개**")

        if env.open_chats:
            lines.append("")
            for c in env.open_chats:
                lines.append(
                    f"- **{c.title}** (hwnd={c.hwnd}, 입력창={'OK' if c.has_input else '없음'}, 대화목록={'OK' if c.has_history else '없음'})"
                )

        if rows is not None:
            title_suffix = "안 읽은 방만" if params.unread_only else "전체"
            lines.extend(["", f"## Main List OCR ({title_suffix}: {len(rows)}개)"])
            for r in rows:
                badge = f" **[안읽음 {r.unread_count}]**" if r.unread_count else ""
                members = f" ({r.member_count})" if r.member_count else ""
                ts = f" · {r.timestamp}" if r.timestamp else ""
                prev = f" — {r.preview}" if r.preview else ""
                lines.append(f"- **{r.title}**{members}{badge}{ts}{prev}")

        if params.include_diagnostics:
            lines.extend(
                [
                    "",
                    "## Diagnostics",
                    f"- Desktop: `{env.desktop}`",
                    f"- PIDs: `{list(env.pids)}`",
                    f"- Main HWND: `{env.main_hwnd}` (visible={env.main_visible})",
                    f"- Other Windows: `{env.other_windows_count}`",
                ]
            )
        return _bounded_markdown(lines)
    except Exception as err:
        _raise_tool_error(err)


@mcp.tool(
    name="kakaotalk_open_chat",
    annotations={
        "title": "Open or Focus KakaoTalk Chat",
        "readOnlyHint": False,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
async def kakaotalk_open_chat(
    chat_name: Annotated[
        str,
        Field(min_length=1, max_length=200, description="Friend or chat room name (exact or unique substring)."),
    ],
    search_if_closed: Annotated[
        bool,
        Field(description="If true and closed, search and open from KakaoTalk main window."),
    ] = True,
    search_in: Annotated[
        Literal["auto", "chats", "friends"],
        Field(description="Where to search if closed: 'chats', 'friends', or 'auto'."),
    ] = "auto",
    bring_to_front: Annotated[
        bool,
        Field(description="If true, bring the opened/found chat window to the foreground."),
    ] = True,
    response_format: Annotated[
        ResponseFormat,
        Field(description="Output format: 'markdown' or 'json'."),
    ] = ResponseFormat.MARKDOWN,
) -> str:
    """Focus an open KakaoTalk chat room or search and open it from Chats/Friends tabs."""
    try:
        params = OpenChatInput(
            chat_name=chat_name,
            search_if_closed=search_if_closed,
            search_in=search_in,
            bring_to_front=bring_to_front,
            response_format=response_format,
        )
        async with _WIN32_LOCK:
            res = await asyncio.to_thread(
                _READER.open_chat,
                params.chat_name,
                search_if_closed=params.search_if_closed,
                search_in=params.search_in,
                bring_to_front=params.bring_to_front,
            )
        if params.response_format == ResponseFormat.JSON:
            return _bounded_json(_to_plain(res))
        via_map = {
            "already_open": "이미 열려 있던 창을 찾았습니다.",
            "friends": "친구 탭에서 검색해 1:1 채팅방을 열었습니다.",
            "chats": "채팅 탭에서 검색해 채팅방을 열었습니다.",
        }
        return f"**{res.title}** (hwnd={res.hwnd}): {via_map.get(res.opened_via, res.opened_via)}"
    except Exception as err:
        _raise_tool_error(err)


@mcp.tool(
    name="kakaotalk_read_chat",
    annotations={
        "title": "Read KakaoTalk Chat History",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
async def kakaotalk_read_chat(
    chat_name: Annotated[str, Field(min_length=1, max_length=200, description="Chat room or friend name.")],
    max_messages: Annotated[
        int,
        Field(ge=1, le=200, description="Maximum recent structured messages to return (1-200)."),
    ] = 30,
    load_more_pages: Annotated[
        int,
        Field(ge=0, le=15, description="How many scroll-up pages of older history to load (0-15)."),
    ] = 0,
    since_date: Annotated[
        str | None,
        Field(description="Optional ISO date filter 'YYYY-MM-DD'."),
    ] = None,
    auto_open: Annotated[bool, Field(description="Automatically open closed chat room via OCR if needed.")] = True,
    search_in: Annotated[Literal["auto", "chats", "friends"], Field(description="Tab scope when auto-opening.")] = "auto",
    keep_open: Annotated[bool, Field(description="Keep an auto-opened chat room open after reading.")] = False,
    response_format: Annotated[ResponseFormat, Field(description="Output format: 'markdown' or 'json'.")] = ResponseFormat.MARKDOWN,
) -> str:
    """Read structured messages from a KakaoTalk room, optionally scrolling up for older history."""
    try:
        params = ReadChatInput(
            chat_name=chat_name,
            max_messages=max_messages,
            load_more_pages=load_more_pages,
            since_date=since_date,
            auto_open=auto_open,
            search_in=search_in,
            keep_open=keep_open,
            response_format=response_format,
        )
        async with _WIN32_LOCK:
            res = await asyncio.to_thread(
                _READER.read_chat,
                params.chat_name,
                max_messages=params.max_messages,
                load_more_pages=params.load_more_pages,
                since_date=params.since_date,
                auto_open=params.auto_open,
                search_in=params.search_in,
                keep_open=params.keep_open,
            )
        if params.response_format == ResponseFormat.JSON:
            return _bounded_json(_to_plain(res), trim_key="messages")

        lines = [
            f"# {res.chat_name} (반환 {res.returned_messages}건 / 수집 {res.total_messages}건, 페이지 {res.pages_loaded}회, 상단도달={res.reached_top})",
            "",
        ]
        if not res.messages:
            lines.append("(읽어온 메시지가 없습니다)")
        for m in res.messages:
            d = f"[{m.date}] " if m.date else ""
            kind_tag = f" ({m.kind})" if m.kind != "text" else ""
            lines.append(f"- {d}**{m.sender or '알수없음'}** [{m.time}]{kind_tag}: {m.text}")
        return _bounded_markdown(lines)
    except Exception as err:
        _raise_tool_error(err)


@mcp.tool(
    name="kakaotalk_search_messages",
    annotations={
        "title": "Search Messages Inside KakaoTalk Room",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
async def kakaotalk_search_messages(
    chat_name: Annotated[str, Field(min_length=1, max_length=200, description="Chat room or friend name.")],
    query: Annotated[str, Field(min_length=1, max_length=200, description="Keyword to search inside the room.")],
    match_index: Annotated[
        int,
        Field(ge=1, le=20, description="Which match occurrence to jump to (1 = most recent hit)."),
    ] = 1,
    context_messages: Annotated[
        int,
        Field(ge=5, le=100, description="Number of surrounding messages to return around the jump position."),
    ] = 25,
    auto_open: Annotated[bool, Field(description="Automatically open closed chat room via OCR if needed.")] = True,
    search_in: Annotated[Literal["auto", "chats", "friends"], Field(description="Tab scope when auto-opening.")] = "auto",
    keep_open: Annotated[bool, Field(description="Keep an auto-opened chat room open after searching.")] = False,
    response_format: Annotated[ResponseFormat, Field(description="Output format: 'markdown' or 'json'.")] = ResponseFormat.MARKDOWN,
) -> str:
    """Search for a keyword inside a KakaoTalk room (Ctrl+F jump) and return surrounding context."""
    try:
        params = SearchMessagesInput(
            chat_name=chat_name,
            query=query,
            match_index=match_index,
            context_messages=context_messages,
            auto_open=auto_open,
            search_in=search_in,
            keep_open=keep_open,
            response_format=response_format,
        )
        async with _WIN32_LOCK:
            res = await asyncio.to_thread(
                _READER.search_messages,
                params.chat_name,
                params.query,
                match_index=params.match_index,
                context_messages=params.context_messages,
                auto_open=params.auto_open,
                search_in=params.search_in,
                keep_open=params.keep_open,
            )
        if params.response_format == ResponseFormat.JSON:
            return _bounded_json(_to_plain(res), trim_key="context_messages")

        lines = [
            f"# {res.chat_name} — 검색 '{res.query}' (매칭 {len(res.matched_messages)}건, {res.match_index}번째 이동)",
            "",
            "## 매칭 메시지",
        ]
        if not res.matched_messages:
            lines.append("- 검색어와 직접 일치하는 메시지 라인을 찾지 못했습니다.")
        for m in res.matched_messages:
            lines.append(f"- [{m.date} {m.time}] **{m.sender}**: {m.text}")
        lines.extend(["", "## 주변 대화 문맥"])
        for m in res.context_messages:
            lines.append(f"- [{m.date} {m.time}] {m.sender}: {m.text}")
        return _bounded_markdown(lines)
    except Exception as err:
        _raise_tool_error(err)


@mcp.tool(
    name="kakaotalk_read_attachment",
    annotations={
        "title": "Read Photo Attachment via OCR / PNG",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
async def kakaotalk_read_attachment(
    chat_name: Annotated[str, Field(min_length=1, max_length=200, description="Chat room or friend name.")],
    target_hint: Annotated[
        str | None,
        Field(description="Optional hint such as 'viewer_only' to require an open photo viewer window."),
    ] = None,
    run_ocr: Annotated[bool, Field(description="Run local WinRT Korean OCR on captured image.")] = True,
    save_image: Annotated[
        bool,
        Field(description="Save captured PNG to %TEMP%/kakaotalk_mcp_attachments for visual inspection."),
    ] = True,
    auto_open: Annotated[bool, Field(description="Automatically open closed chat room via OCR if needed.")] = True,
    search_in: Annotated[Literal["auto", "chats", "friends"], Field(description="Tab scope when auto-opening.")] = "auto",
    keep_open: Annotated[bool, Field(description="Keep an auto-opened chat room open after reading.")] = False,
    response_format: Annotated[ResponseFormat, Field(description="Output format: 'markdown' or 'json'.")] = ResponseFormat.MARKDOWN,
) -> str:
    """Capture a visible image attachment or photo viewer via PrintWindow, run OCR, and save PNG."""
    try:
        params = ReadAttachmentInput(
            chat_name=chat_name,
            target_hint=target_hint,
            run_ocr=run_ocr,
            save_image=save_image,
            auto_open=auto_open,
            search_in=search_in,
            keep_open=keep_open,
            response_format=response_format,
        )
        async with _WIN32_LOCK:
            res = await asyncio.to_thread(
                _READER.read_attachment,
                params.chat_name,
                target_hint=params.target_hint,
                run_ocr=params.run_ocr,
                save_image=params.save_image,
                auto_open=params.auto_open,
                search_in=params.search_in,
                keep_open=params.keep_open,
            )
        if params.response_format == ResponseFormat.JSON:
            return _bounded_json(_to_plain(res))

        lines = [
            f"# {res.chat_name} 첨부 캡처 ({res.source}, {res.width}x{res.height})",
            f"- PNG 경로: `{res.image_path or '저장 안 함'}`",
            "",
            "## OCR 텍스트",
            res.ocr_text or "(인식된 텍스트가 없습니다)",
        ]
        return _bounded_markdown(lines)
    except Exception as err:
        _raise_tool_error(err)


@mcp.tool(
    name="kakaotalk_draft_reply",
    annotations={
        "title": "Draft KakaoTalk Reply (No Send)",
        "readOnlyHint": False,
        "destructiveHint": False,
        "idempotentHint": False,
        "openWorldHint": False,
    },
)
async def kakaotalk_draft_reply(
    chat_name: Annotated[str, Field(min_length=1, max_length=200, description="Chat room or friend name.")],
    message: Annotated[
        str,
        Field(min_length=1, max_length=4000, description="Reply draft text to paste into the input box. Never sent."),
    ],
    replace_existing: Annotated[bool, Field(description="Replace existing unsent text in input box.")] = True,
    bring_to_front: Annotated[
        bool,
        Field(description="Bring chat window forward so you can review and press Enter; false drafts silently behind."),
    ] = True,
    auto_open: Annotated[bool, Field(description="Automatically open closed chat room via OCR if needed.")] = True,
    search_in: Annotated[Literal["auto", "chats", "friends"], Field(description="Tab scope when auto-opening.")] = "auto",
    response_format: Annotated[ResponseFormat, Field(description="Output format: 'markdown' or 'json'.")] = ResponseFormat.MARKDOWN,
) -> str:
    """Pre-fill a reply draft in the KakaoTalk input box without ever pressing Enter."""
    try:
        params = DraftReplyInput(
            chat_name=chat_name,
            message=message,
            replace_existing=replace_existing,
            bring_to_front=bring_to_front,
            auto_open=auto_open,
            search_in=search_in,
            response_format=response_format,
        )
        async with _WIN32_LOCK:
            res = await asyncio.to_thread(
                _WRITER.draft_reply,
                params.chat_name,
                params.message,
                replace_existing=params.replace_existing,
                bring_to_front=params.bring_to_front,
                auto_open=params.auto_open,
                search_in=params.search_in,
            )
        if params.response_format == ResponseFormat.JSON:
            return _bounded_json(_to_plain(res))
        return (
            f"**{res.chat_name}** 입력창에 답장 초안({res.drafted_chars}자, 입력창 확인={res.input_box_chars}자)을 채웠습니다.\n"
            f"- 전송 여부: **미전송 (`sent=False`)**\n"
            f"- 안내: 창에서 내용을 확인한 뒤 직접 `Enter`를 눌러 전송하세요."
        )
    except Exception as err:
        _raise_tool_error(err)


@mcp.tool(
    name="kakaotalk_prepare_send",
    annotations={
        "title": "Prepare KakaoTalk Send (Step 1 of 2)",
        "readOnlyHint": False,
        "destructiveHint": False,
        "idempotentHint": False,
        "openWorldHint": False,
    },
)
async def kakaotalk_prepare_send(
    chat_name: Annotated[str, Field(min_length=1, max_length=200, description="Chat room or friend name.")],
    message: Annotated[str, Field(min_length=1, max_length=4000, description="Exact message text to confirm and send.")],
    stage_draft: Annotated[
        bool,
        Field(description="Optionally pre-fill the message into the input box while awaiting confirmation."),
    ] = False,
    auto_open: Annotated[bool, Field(description="Automatically open closed chat room via OCR if needed.")] = True,
    search_in: Annotated[Literal["auto", "chats", "friends"], Field(description="Tab scope when auto-opening.")] = "auto",
    response_format: Annotated[ResponseFormat, Field(description="Output format: 'markdown' or 'json'.")] = ResponseFormat.MARKDOWN,
) -> str:
    """Resolve target room and issue a single-use 120s token for explicit user confirmation."""
    try:
        params = PrepareSendInput(
            chat_name=chat_name,
            message=message,
            stage_draft=stage_draft,
            auto_open=auto_open,
            search_in=search_in,
            response_format=response_format,
        )
        async with _WIN32_LOCK:
            permit = await asyncio.to_thread(
                _WRITER.prepare_send,
                params.chat_name,
                params.message,
                stage_draft=params.stage_draft,
                auto_open=params.auto_open,
                search_in=params.search_in,
            )
        if params.response_format == ResponseFormat.JSON:
            return _bounded_json(_to_plain(permit))
        return (
            f"# 전송 준비 완료 (미전송 `sent=False`)\n"
            f"- 대상 채팅방: **{permit.chat_name}** (hwnd={permit.hwnd})\n"
            f"- 1회용 토큰: `{permit.send_token}` (유효시간 {permit.expires_in_seconds}초)\n"
            f"- 메시지 전문:\n\n> {permit.message}\n\n"
            f"사용자의 명시적 승인 후 `kakaotalk_confirm_send`를 호출하세요."
        )
    except Exception as err:
        _raise_tool_error(err)


@mcp.tool(
    name="kakaotalk_confirm_send",
    annotations={
        "title": "Confirm & Send KakaoTalk Message (Step 2 of 2)",
        "readOnlyHint": False,
        "destructiveHint": True,
        "idempotentHint": False,
        "openWorldHint": False,
    },
)
async def kakaotalk_confirm_send(
    send_token: Annotated[
        str,
        Field(min_length=8, max_length=200, description="Single-use token from kakaotalk_prepare_send after explicit user approval."),
    ],
    keep_open: Annotated[bool, Field(description="Keep an auto-opened room open after sending.")] = False,
    response_format: Annotated[ResponseFormat, Field(description="Output format: 'markdown' or 'json'.")] = ResponseFormat.MARKDOWN,
) -> str:
    """Send a prepared message after explicit user approval using a single-use send_token."""
    try:
        params = ConfirmSendInput(
            send_token=send_token,
            keep_open=keep_open,
            response_format=response_format,
        )
        async with _WIN32_LOCK:
            receipt = await asyncio.to_thread(
                _WRITER.confirm_send,
                params.send_token,
                keep_open=params.keep_open,
            )
        if params.response_format == ResponseFormat.JSON:
            return _bounded_json(_to_plain(receipt))
        return (
            f"**{receipt.chat_name}** 채팅방에 메시지({receipt.sent_chars}자)를 전송했습니다.\n"
            f"- 전송 여부: `sent={receipt.sent}` | 입력창 비움 확인: `{receipt.verified_input_cleared}`"
        )
    except Exception as err:
        _raise_tool_error(err)


def main() -> None:
    parser = argparse.ArgumentParser(description="KakaoTalk Assistant MCP Server")
    parser.add_argument(
        "--transport",
        choices=["stdio", "streamable-http"],
        default="stdio",
        help="MCP transport mode (default: stdio)",
    )
    parser.add_argument("--host", default="127.0.0.1", help="HTTP host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="HTTP port (default: 8765)")
    args = parser.parse_args()

    if args.transport == "streamable-http":
        logger.info("Starting kakaotalk_mcp on http://%s:%d/mcp", args.host, args.port)
        mcp.run(transport="streamable-http", host=args.host, port=args.port)
    else:
        mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
