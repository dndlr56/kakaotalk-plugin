---
name: kakaotalk
description: Read, search, triage unread messages, OCR photo attachments, draft replies, and safely send messages (2-step token confirmation) on official Windows PC KakaoTalk without stealing monitor focus.
---

# KakaoTalk Assistant (`kakaotalk`)

Operate official Windows PC `KakaoTalk.exe` via Win32 + local WinRT Korean OCR with minimal screen intrusion.

## Core Workflows

1. **Unread Triage / List Rooms (`kakaotalk_list_chats`)**
   - Call `kakaotalk_list_chats()` to inspect already-open chat windows immediately.
   - Pass `scan_main_list=True, scroll_pages=2, unread_only=True` to scan the KakaoTalk main chat list in the background and list rooms with unread badges.

2. **Read History (`kakaotalk_read_chat`)**
   - Call `kakaotalk_read_chat(chat_name=..., max_messages=30)` **once** with `auto_open=True, search_in="auto"` — it automatically checks open windows, Chats tab, and Friends tab in a single call. Do **not** alternate `kakaotalk_list_chats` and `kakaotalk_read_chat` repeatedly; only retry once if the error lists a more exact OCR candidate name.
   - To load older conversation history beyond the initial page, set `load_more_pages=1..10` or `since_date="YYYY-MM-DD"`.
   - Pass `search_in="friends"` for 1:1 personal chats only when you know it is a friend entry, or `keep_open=True` to keep an auto-opened window open afterward.

3. **Search Inside a Room (`kakaotalk_search_messages`)**
   - Use `kakaotalk_search_messages(chat_name=..., query=..., match_index=1)` to jump directly to matching past messages inside a room without scrolling dozens of pages.

4. **Read Photo / Image Attachments (`kakaotalk_read_attachment`)**
   - Use `kakaotalk_read_attachment(chat_name=...)` to capture a visible image attachment (via PrintWindow/viewer) and run local WinRT Korean OCR, optionally saving a temporary PNG path you can inspect with `read_file`.

5. **Draft First (Default Write Action: `kakaotalk_draft_reply`)**
   - Unless the user explicitly instructs you to send a message right away, ALWAYS use `kakaotalk_draft_reply(chat_name=..., message=...)`.
   - This fills the input box without pressing `Enter` (`sent=False`). Set `bring_to_front=False` when the user wants silent background drafting.

6. **Two-Step Confirmed Send (`kakaotalk_prepare_send` -> Explicit Approval -> `kakaotalk_confirm_send`)**
   - NEVER call `kakaotalk_confirm_send` without first:
     1. Calling `kakaotalk_prepare_send(chat_name=..., message=...)` to obtain a 1-time `send_token` (TTL 120s).
     2. Showing the user the exact **target room name (`room_title`)** and the **full message text** and asking for explicit confirmation.
     3. Receiving explicit user confirmation in the conversation.

## Guardrails

- **Respect User Input**: If a tool raises `UserInputActiveError` because the user is actively typing/clicking during a brief focus-required operation, do not loop aggressively; tell the user to pause briefly and retry.
- **Ambiguous Rooms**: If a tool reports multiple matching chat rooms, ask the user which exact room they mean instead of guessing.
- **Isolated Desktop (`exebox-...`)**: If `kakaotalk_list_chats` reports an isolated desktop where GUI windows are inaccessible, guide the user to run the local Streamable HTTP server from PowerShell (see `README.md`).
