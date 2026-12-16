# KakaoTalk Assistant (`kakaotalk`)

공식 Windows PC 카카오톡(`KakaoTalk.exe`)을 Win32 + 로컬 WinRT 한국어 OCR로 제어하는 **실용적 헥사고날(Ports & Adapters)** 구조의 MCP 서버 및 CLI 플러그인입니다.

## 주요 특징

- **비간섭 우선 (Zero-Intrusion)**: `HWND_TOPMOST`를 사용하지 않으며, `PrintWindow` / `WM_MOUSEWHEEL` / `PostMessage` 등 백그라운드 경로를 우선 사용하고 불가피한 포커스 전환 시에는 유휴 대기(0.4s) 후 즉시 `prev_fg` 복원 및 자동 오픈 창 닫기를 수행합니다.
- **초안 기본 + 2단계 토큰 전송**: `kakaotalk_draft_reply`는 절대 `Enter`를 누르지 않으며, 전송이 필요할 때는 `kakaotalk_prepare_send` → 사용자 명시적 승인 → `kakaotalk_confirm_send`(1회용 TTL 120초 토큰 + 라이브 HWND/방 제목 재검증)를 거칩니다.
- **과거 대화 스크롤 로딩 & 구조화 파싱**: `load_more_pages` / `since_date`로 이전 대화를 불러와 날짜·발신자·시각·메시지 유형을 구조화합니다.
- **확장 기능**: 메인 목록 스크롤 OCR 및 안 읽은 방 트리아지, 방 내 `Ctrl+F` 키워드 검색 점프, 사진 첨부 로컬 OCR 및 임시 PNG 추출.

## CLI 사용법 (PowerShell)

```powershell
# Win32 비간섭/동시성 실측 프로브
%USERPROFILE%\.gemini\config\plugins\kakaotalk\.venv\Scripts\python.exe -m kakaotalk_mcp.adapters.inbound.cli probe

# 열린 채팅방 + 메인 목록 안 읽은 방 스캔
%USERPROFILE%\.gemini\config\plugins\kakaotalk\.venv\Scripts\python.exe -m kakaotalk_mcp.adapters.inbound.cli list --scan --pages 2 --unread-only

# 과거 대화 포함 읽기
%USERPROFILE%\.gemini\config\plugins\kakaotalk\.venv\Scripts\python.exe -m kakaotalk_mcp.adapters.inbound.cli read "나와의 채팅" --load-more 2 --json

# 방 내 키워드 검색
%USERPROFILE%\.gemini\config\plugins\kakaotalk\.venv\Scripts\python.exe -m kakaotalk_mcp.adapters.inbound.cli search "나와의 채팅" "키워드" --json

# 답장 초안 입력 (전송 안 됨)
%USERPROFILE%\.gemini\config\plugins\kakaotalk\.venv\Scripts\python.exe -m kakaotalk_mcp.adapters.inbound.cli draft "나와의 채팅" "확인했습니다!"
```

## 격리 데스크톱(`exebox-...`) 감지 시: Streamable HTTP 모드

```powershell
%USERPROFILE%\.gemini\config\plugins\kakaotalk\.venv\Scripts\python.exe -m kakaotalk_mcp.adapters.inbound.mcp_server --transport streamable-http --port 8765
```

`mcp_config.json`을 `{ "mcpServers": { "kakaotalk": { "url": "http://127.0.0.1:8765/mcp" } } }`로 변경해 연결합니다.
