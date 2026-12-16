"""Shared-engine PowerShell CLI for KakaoTalk Assistant (safe read/search/draft/probe)."""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys
from typing import Any

from kakaotalk_mcp.adapters.outbound.win32_automation import Win32KakaoAutomationAdapter
from kakaotalk_mcp.application.chat_reader import ChatReaderService
from kakaotalk_mcp.application.chat_writer import ChatWriterService
from kakaotalk_mcp.domain.errors import KakaoTalkError


def _to_plain(obj: Any) -> Any:
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return {k: _to_plain(v) for k, v in dataclasses.asdict(obj).items()}
    if isinstance(obj, (list, tuple)):
        return [_to_plain(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _to_plain(v) for k, v in obj.items()}
    return obj


def _to_json(obj: Any) -> str:
    return json.dumps(_to_plain(obj), ensure_ascii=False, indent=2)


def build_services() -> tuple[ChatReaderService, ChatWriterService]:
    adapter = Win32KakaoAutomationAdapter()
    return ChatReaderService(adapter), ChatWriterService(adapter)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="KakaoTalk Assistant CLI (read/search/draft/probe)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_probe = sub.add_parser("probe", help="Run Phase 0 non-destructive Win32 concurrency probe")
    p_probe.add_argument("--json", action="store_true")

    p_list = sub.add_parser("list", help="List open chats and optionally scan main list via OCR")
    p_list.add_argument("--scan", action="store_true")
    p_list.add_argument("--tab", choices=["chats", "friends"], default="chats")
    p_list.add_argument("--pages", type=int, default=1)
    p_list.add_argument("--unread-only", action="store_true")
    p_list.add_argument("--json", action="store_true")

    p_open = sub.add_parser("open", help="Focus or open a KakaoTalk chat room")
    p_open.add_argument("chat_name")
    p_open.add_argument("--in", dest="search_in", choices=["auto", "chats", "friends"], default="auto")
    p_open.add_argument("--silent", action="store_true")
    p_open.add_argument("--json", action="store_true")

    p_read = sub.add_parser("read", help="Read structured messages with optional history scroll loading")
    p_read.add_argument("chat_name")
    p_read.add_argument("--max", dest="max_messages", type=int, default=30)
    p_read.add_argument("--load-more", type=int, default=0)
    p_read.add_argument("--since", dest="since_date", default=None)
    p_read.add_argument("--keep-open", action="store_true")
    p_read.add_argument("--json", action="store_true")

    p_search = sub.add_parser("search", help="Search keyword inside a chat room")
    p_search.add_argument("chat_name")
    p_search.add_argument("query")
    p_search.add_argument("--index", type=int, default=1)
    p_search.add_argument("--context", type=int, default=25)
    p_search.add_argument("--keep-open", action="store_true")
    p_search.add_argument("--json", action="store_true")

    p_att = sub.add_parser("attachment", help="Capture and OCR visible image attachment")
    p_att.add_argument("chat_name")
    p_att.add_argument("--no-ocr", action="store_true")
    p_att.add_argument("--no-save", action="store_true")
    p_att.add_argument("--keep-open", action="store_true")
    p_att.add_argument("--json", action="store_true")

    p_draft = sub.add_parser("draft", help="Pre-fill reply draft without sending")
    p_draft.add_argument("chat_name")
    p_draft.add_argument("message")
    p_draft.add_argument("--silent", action="store_true")
    p_draft.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)
    reader, writer = build_services()

    try:
        if args.cmd == "probe":
            report = reader.run_probe()
            if args.json:
                print(_to_json(report))
            else:
                print(
                    f"Desktop={report.desktop} | Running={report.running} | Locked={report.is_locked} | "
                    f"MainHWND={report.main_hwnd} | OpenChats={report.open_chats_count}"
                )
                for chk in report.checks:
                    mark = "PASS(no-focus)" if chk.supported_without_focus else "FALLBACK"
                    print(f"- [{mark}] {chk.name}: {chk.detail}")
            return 0

        if args.cmd == "list":
            env, rows = reader.list_chats(
                scan_main_list=args.scan,
                tab=args.tab,
                scroll_pages=args.pages,
                unread_only=args.unread_only,
            )
            if args.json:
                print(_to_json({"environment": env, "main_list_rows": rows}))
            else:
                print(f"Running={env.running} | Locked={env.is_locked} | Open={len(env.open_chats)}")
                for c in env.open_chats:
                    print(f"  [Open] {c.title} (hwnd={c.hwnd})")
                if rows is not None:
                    print(f"Main list rows: {len(rows)}")
                    for r in rows:
                        badge = f" [안읽음:{r.unread_count}]" if r.unread_count else ""
                        print(f"  - {r.title}{badge} ({r.timestamp}) :: {r.preview}")
            return 0

        if args.cmd == "open":
            res = reader.open_chat(
                args.chat_name,
                search_in=args.search_in,
                bring_to_front=not args.silent,
            )
            print(_to_json(res) if args.json else f"Opened '{res.title}' (hwnd={res.hwnd}, via={res.opened_via})")
            return 0

        if args.cmd == "read":
            res = reader.read_chat(
                args.chat_name,
                max_messages=args.max_messages,
                load_more_pages=args.load_more,
                since_date=args.since_date,
                keep_open=args.keep_open,
            )
            if args.json:
                print(_to_json(res))
            else:
                print(f"# {res.chat_name} ({res.returned_messages}/{res.total_messages}, pages={res.pages_loaded})")
                for m in res.messages:
                    d = f"[{m.date}] " if m.date else ""
                    print(f"{d}[{m.sender}] [{m.time}] ({m.kind}) {m.text}")
            return 0

        if args.cmd == "search":
            res = reader.search_messages(
                args.chat_name,
                args.query,
                match_index=args.index,
                context_messages=args.context,
                keep_open=args.keep_open,
            )
            if args.json:
                print(_to_json(res))
            else:
                print(f"Hits for '{res.query}' in {res.chat_name}: {len(res.matched_messages)}")
                for m in res.matched_messages:
                    print(f"  * [{m.date} {m.time}] {m.sender}: {m.text}")
            return 0

        if args.cmd == "attachment":
            res = reader.read_attachment(
                args.chat_name,
                run_ocr=not args.no_ocr,
                save_image=not args.no_save,
                keep_open=args.keep_open,
            )
            print(_to_json(res) if args.json else f"[{res.source}] {res.width}x{res.height} -> {res.image_path}\n{res.ocr_text}")
            return 0

        if args.cmd == "draft":
            res = writer.draft_reply(
                args.chat_name,
                args.message,
                bring_to_front=not args.silent,
            )
            print(_to_json(res) if args.json else f"Drafted {res.drafted_chars} chars in '{res.chat_name}' (sent=False)")
            return 0

    except KakaoTalkError as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 2
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
