# KakaoTalk Assistant & Antigravity 커스텀 스킬 모음

공식 **Windows PC 카카오톡**을 Antigravity에서 읽고 답장 초안까지 작성할 수 있는 **카카오톡 플러그인(베타)**과, 문서·PDF·웹 UI·개인 지식 정리에 바로 쓸 수 있는 **커스텀 스킬 8종**을 한 번에 설치할 수 있는 저장소입니다.

> ⚠️ **베타 및 지원 환경 안내**
> - 카카오톡 플러그인은 아직 베타 버전이며, **Windows 10/11 + 공식 Windows PC 카카오톡** 환경에서만 동작합니다. (macOS 미지원)
> - 함께 포함된 커스텀 스킬 8종은 대부분 OS 무관하게 동작합니다. (`pdf-make`의 PDF 변환 스크립트는 Windows PowerShell + Edge/Chrome 기준)

---

## 🚀 쉬운 설치 방법 (Git / 코딩 몰라도 OK!)

Git이나 터미널 명령어를 전혀 몰라도 괜찮습니다. **Antigravity 채팅창에 문장 하나만 붙여넣으면** 알아서 설치해 줍니다.

### 방법 1. ZIP 파일 받아서 설치하기 *(비공개/공개 모두 가능 — 추천)*

1. **저장소 다운로드**
   - *(비공개 저장소로 초대받으신 경우)* 먼저 이메일 또는 GitHub 알림에서 **Accept invitation**을 눌러 초대를 수락해 주세요.
   - 이 페이지 오른쪽 위 초록색 **`<> Code`** 버튼 클릭 → 맨 아래 **`Download ZIP`** 클릭
   - 브라우저 `다운로드(Downloads)` 폴더에 `kakaotalk-plugin-main.zip` 파일이 저장됩니다. *(직접 압축을 풀지 않아도 됩니다!)*
2. **Antigravity 채팅창에 아래 문장 복사해서 보내기**
   *(설치 도중 명령 실행 승인을 물어보면 **Allow / 승인**을 눌러 주세요.)*
   ```text
   내 다운로드 폴더에 있는 kakaotalk-plugin-main.zip 파일 압축을 풀고,
   그 안에 있는 install.ps1 스크립트를 실행해서 카카오톡 플러그인과 스킬들을 내 Antigravity(~/.gemini/config)에 설치해줘.
   (Python/패키지 설치와 설정 폴더 복사 때문에 필요하면 샌드박스 밖에서 실행하고, 끝나면 설치 결과를 확인해줘.)
   ```
3. **설치 마무리**
   - **Antigravity를 한 번 완전히 껐다가 다시 켜 주세요.**
   - **Customizations > Plugins**에서 **`KakaoTalk Assistant`**가 켜져 있는지 확인합니다.
   - Windows PC 카카오톡에 로그인한 상태에서 Antigravity에 *"안 읽은 카톡방만 추려서 요약해줘"*라고 말해보세요!

### 방법 2. 다운로드 클릭 없이 한 번에 설치하기 *(Public 공개 시 사용 가능)*

저장소가 **Public(공개)** 상태일 때는 ZIP을 직접 받지 않고 Antigravity에게 바로 내려받아서 설치하라고 시킬 수 있습니다.

```text
https://github.com/dndlr56/kakaotalk-plugin/archive/refs/heads/main.zip 파일을 다운로드해서 압축을 풀고,
그 안의 install.ps1 스크립트를 실행해서 카카오톡 플러그인과 스킬들을 내 Antigravity(~/.gemini/config)에 설치해줘.
(다운로드, Python/패키지 설치, 설정 폴더 복사 때문에 필요하면 샌드박스 밖에서 실행하고, 끝나면 설치 결과를 확인해줘.)
```

<details>
<summary>💡 원하는 것만 골라서 설치하거나, 개발자 방식으로(git clone) 설치하기</summary>

- **카카오톡 플러그인만 설치하기 (Antigravity 프롬프트):**
  ```text
  다운로드한 kakaotalk-plugin-main.zip 압축을 풀고, install.ps1 -PluginOnly 를 실행해서 카카오톡 플러그인만 설치해줘.
  ```
- **커스텀 스킬 8종만 설치하기 (Antigravity 프롬프트):**
  ```text
  다운로드한 kakaotalk-plugin-main.zip 압축을 풀고, install.ps1 -SkillsOnly 를 실행해서 스킬만 설치해줘.
  ```
- **터미널(`git clone`)로 직접 설치하기:**
  ```powershell
  git clone https://github.com/dndlr56/kakaotalk-plugin.git
  cd kakaotalk-plugin
  powershell -ExecutionPolicy Bypass -File .\install.ps1
  ```

</details>

---

## 💬 카카오톡 플러그인 (`kakaotalk`) 소개

공식 Windows PC 카카오톡(`KakaoTalk.exe`)을 Win32 + 로컬 한국어 OCR로 읽어 들이고 답장 초안을 작성하는 플러그인입니다.

### 주요 기능 & 바로 써볼 프롬프트
- **안 읽은 방 스캔 & 요약**: *"안 읽은 카카오톡 채팅방만 추려서 요약해줘"*
- **과거 대화까지 쭉 읽기**: *"[방 이름] 카톡방 최근 대화랑 이전 기록까지 읽어서 핵심만 정리해줘"*
- **방 안 키워드 검색**: *"[방 이름] 카톡방에서 '약속' 키워드 나온 과거 대화 찾아줘"*
- **사진(이미지) 글자 읽기**: *"[방 이름] 방에 올라온 사진 내용 읽어줘"*
- **답장 초안 작성 (전송 안 함)**: *"[방 이름] 방에 '확인했습니다! 조금 뒤에 연락드릴게요'라고 초안만 적어둬"*

### 안심할 수 있는 안전장치
- **기본 동작은 '초안 입력'만**: 답장해 달라고 해도 기본적으로 입력창에 글만 적어두고 **Enter를 누르지 않습니다**.
- **실제 전송은 2단계 승인 필수**: 바로 보내 달라고 요청해도, 먼저 **받는 방 이름 + 전체 메시지 내용**을 보여주고 1회용 토큰(유효시간 120초)으로 최종 확인을 받은 뒤에만 전송합니다.
- **로컬 OCR 처리**: 화면 캡처 및 한국어 OCR(RapidOCR / Windows WinRT)은 내 PC 안에서만 동작합니다. *(단, 읽어온 대화 텍스트를 바탕으로 요약·답장을 만들 때는 Antigravity AI 모델에 대화 내용이 전달됩니다.)*

### 알아두실 점 & 자주 겪는 문제 해결
1. **첫 실행 시 잠깐 멈출 수 있음**: 처음 대화를 읽을 때 한국어 OCR 모델(RapidOCR)을 인터넷에서 자동으로 1회 다운로드하므로 몇 초~수십 초 정도 걸릴 수 있습니다. (Windows 설정에 **한국어 언어 팩 / OCR**이 설치되어 있으면 폴백 동작도 더 안정적입니다.)
2. **플러그인이나 도구가 안 보일 때**: Antigravity를 재시작한 뒤, **Additional Options (`...`) > MCP Servers**에서 `kakaotalk` 서버가 정상 연결(초록색) 상태인지 확인해 주세요.
3. **카카오톡이 관리자 권한으로 실행된 경우**: 일반 권한 Antigravity가 관리자 권한 카카오톡 창을 제어하지 못할 수 있습니다. 카카오톡은 일반 권한으로 실행하는 것을 권장합니다.
4. **격리 데스크톱(`exebox-...`) 오류가 날 때**: Antigravity 터미널 샌드박스/격리 데스크톱 환경에서 GUI 창 접근이 막히면, 일반 PowerShell 창을 직접 열어 아래 명령으로 로컬 MCP 서버를 띄운 뒤 `mcp_config.json`을 HTTP 모드로 연결할 수 있습니다.
   ```powershell
   & "$env:USERPROFILE\.gemini\config\plugins\kakaotalk\.venv\Scripts\python.exe" -m kakaotalk_mcp.adapters.inbound.mcp_server --transport streamable-http --port 8765
   ```
   그다음 `%USERPROFILE%\.gemini\config\plugins\kakaotalk\mcp_config.json` 내용을 아래처럼 바꾸고 Antigravity에서 MCP 서버를 재시작하세요:
   ```json
   {
     "mcpServers": {
       "kakaotalk": {
         "url": "http://127.0.0.1:8765/mcp"
       }
     }
   }
   ```

---

## 🛠️ 함께 설치되는 커스텀 스킬 8종

스킬은 Antigravity에게 특정 작업을 더 똑똑하고 일관되게 시키는 작업 매뉴얼입니다. (`%USERPROFILE%\.gemini\config\skills\`에 설치됩니다.)

| 스킬 이름 | 어떤 일을 하나요? | 이렇게 시켜보세요 (예시) | 비고 |
| :--- | :--- | :--- | :--- |
| **`pdf-make`** | 대화·메모·마크다운·문서를 깔끔한 한국어 PDF로 조판/생성 | *"이 정리 내용을 깔끔한 PDF로 뽑아줘"* | PC에 설치된 Edge 또는 Chrome 사용 |
| **`doc-coauthoring`** | 보고서·기획서·에세이·제안서 등을 단계별로 같이 구조화하고 작성 | *"이 메모 바탕으로 제안서 초안 같이 쓰자"* | 범용 글쓰기/문서 협업 |
| **`frontend-design`** | 뻔한 AI 템플릿 느낌이 나지 않는 세련된 웹페이지/대시보드/HTML UI 제작 | *"이 주제로 깔끔한 HTML 대시보드 만들어줘"* | 웹 UI / 프론트엔드 작업용 |
| **`context-save`** | 현재 대화의 결정사항과 진행 상황을 체크포인트로 저장하고 새 채팅에서 이어받기 | *"여기까지 맥락 저장해줘" / "저번에 하던 거 불러와줘"* | `%USERPROFILE%\.gemini\antigravity\scratch\checkpoints\` 사용 |
| **`skill-writer`** | 나만의 반복 작업을 새 Antigravity 스킬(`SKILL.md`)로 만들거나 개선 | *"방금 한 작업 흐름을 스킬로 저장해줘"* | 커스텀 스킬 제작/튜닝 |
| **`library-ingest`** | PDF·웹글·유튜브·메모 등을 정리된 마크다운 노트로 변환해 개인 지식 도서관에 저장 | *"이 글/PDF 정리해서 내 도서관에 저장해줘"* | 기본 저장 경로: `바탕화면\Alexandria` (`ALEXANDRIA_VAULT` 환경변수로 변경 가능, 일부 문서는 선택적 MCP 도구 활용) |
| **`library-query`** | `바탕화면\Alexandria`에 모아둔 노트들을 검색·교차참조하고 위키 페이지로 종합 | *"내 도서관에서 ~ 관련 자료 찾아서 정리해줘"* | `library-ingest`와 짝꿍 스킬 |
| **`mcp-builder`** | 외부 API나 로컬 앱을 제어하는 나만의 MCP 서버를 직접 개발·연동 | *"~ 서비스 연동하는 MCP 서버 만들어줘"* | 개발자/MCP 제작용 |

---

## 🔄 업데이트 및 삭제(제거) 방법

- **업데이트**: 최신 버전을 다시 받아 `install.ps1`을 재실행하면 기존 Python 가상환경(`.venv`)은 유지한 채 플러그인 코드와 스킬만 깔끔하게 덮어씌워집니다.
- **삭제(제거)**:
  - 카카오톡 플러그인 제거: `%USERPROFILE%\.gemini\config\plugins\kakaotalk` 폴더 삭제
  - 커스텀 스킬 제거: `%USERPROFILE%\.gemini\config\skills\` 안에서 원하지 않는 스킬 폴더 삭제
  - 삭제 후 Antigravity를 재시작하면 반영됩니다.

---

## 📁 저장소 구조

```text
kakaotalk-plugin/
├── install.ps1                 # Windows PowerShell 자동 설치 스크립트
├── LICENSE                     # MIT 라이선스
├── README.md                   # 설치 및 사용 안내서
├── plugins/
│   └── kakaotalk/              # 카카오톡 MCP 서버 + 스킬 플러그인 번들
└── skills/                     # 커스텀 스킬 8종
```

## ⚖️ 안내 및 라이선스

- 이 프로젝트는 개인이 제작한 비공식 오픈소스 프로젝트이며 Kakao Corp.과 무관합니다.
- 모든 Win32/OCR 자동화는 사용자 본인 PC에서 로컬로 실행되며, 서비스 이용 약관 및 개인정보 보호에 대한 책임은 사용자에게 있습니다.
- [MIT License](./LICENSE)에 따라 자유롭게 사용·수정·공유할 수 있습니다.
