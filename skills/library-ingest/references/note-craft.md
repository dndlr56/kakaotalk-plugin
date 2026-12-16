# Deep Note Crafting & Genre Blueprints

Apply these rules whenever creating a **`digest` (structured deep study note)** in Alexandria or preparing structured study content for `pdf-make`. Naive AI summaries flatten concrete evidence into generic abstractions — these rules keep notes sharp enough to replace re-reading the source 90% of the time.

## 1. Universal Writing Discipline

- **Preserve load-bearing specifics:** Keep exact numbers, percentages, sample sizes (`N=...`), dates, named researchers/speakers, statutory articles, case docket numbers, and boundary conditions. Never compress *"Recall@10 rose from 61% to 84% on multi-hop queries, though single-entity queries favored BM25 (88%)"* into *"성능이 크게 향상되었다"*.
- **State mechanisms and trade-offs, not just outcomes:** Explain *how* and *why* (`A leads to B via C, provided D holds`), name the explicit trade-off (*what was sacrificed or risked to gain X*), and note which key assumption or boundary condition, if changed, would flip the conclusion.
- **Cut throat-clearing & AI cliché vocabulary:** Start directly with the claim or mechanism. Ban meta-narration (*"이 논문은 ~을 다룬다"*, *"저자는 흥미로운 통찰을 제시한다"*) and hollow AI filler (*"심도 있게 탐구"*, *"다각도로 조명"*, *"중추적 역할"*, *"유의미한 시사점"*, `delve`, `pivotal`, `multifaceted`, `comprehensive`, `underscores`).
- **Paragraph rhythm for human reading:** Never dump 7+ dense sentences into one unbroken wall of text. Split distinct logical steps into 2 crisp paragraphs (`3–4 sentences` each) so long Korean prose scans cleanly.
- **Strict attribution boundary:**
  - Body sections represent **what the source claims or demonstrates**.
  - Analytical caveats not stated by the author must carry an explicit `[검토 메모]` or `[독자 유의점]` tag.
  - The user's own views, reactions, and hypotheses belong strictly in `## 내 메모 & 연결고리`.
- **Include verbatim anchors:** Every external `digest` note must preserve **2–4 exact verbatim quotes** (original text + natural Korean translation when non-Korean, with page/section/`[MM:SS]` locator when available) so future syntheses can cite primary wording without opening the raw file.
- **Protect Korean tilde ranges:** Use `∼` (or run `lib-tool.mjs reflow`) for numeric/date ranges (`10∼20%`, `제1조∼제5조`) so Markdown renderers never misparse two single tildes in one paragraph as strikethrough.

---

## 2. Genre Blueprints (Match Structure to Source Type)

Never force every source into a generic `개요 / 본론 / 결론` outline. Pick the blueprint that fits what makes the source valuable:

### A. Academic Paper / Research Report (`docs/`, `type: paper`)
1. `## ⚡ 핵심 요약 (3–4 Bullets)` — Core problem, methodology in one phrase, headline finding with numbers, main implication.
2. `## 1. 문제의식 및 핵심 테제` — What orthodox view or gap this work challenges, and its exact counter-claim.
3. `## 2. 연구 설계 및 검증 구조` — Dataset, sample, experimental/empirical setup, or theoretical framework (*why and how far to trust the results*).
4. `## 3. 주요 발견 및 작동 원리` — Thematic `###` subsections explaining causal mechanisms; include a compact GFM table (`| 지표·조건 | 결과·수치 | 의미 |`) whenever quantitative comparisons exist.
5. `## 4. 원문 핵심 발췌` — 2–4 verbatim quotes (original + Korean translation + section/page).
6. `## 5. 한계 및 적용 범위` — Author-stated limitations plus external-validity boundaries.
7. `## 내 메모 & 연결고리` — User's takeaway + `[[related-note]]` links.

### B. Legal Case / Statute / Doctrinal Analysis (`docs/`, `type: legal`)
1. `## ⚡ 판시·법리 요지 (3 Bullets)` — Core holding/rule and practical takeaway.
2. `## 1. 사안의 뼈대 및 쟁점` — Essential factual timeline stripped of procedural noise + exact legal issue(s) framed as yes/no questions.
3. `## 2. 관련 조문 및 선례 지형` — Controlling statutes and how prior cases stood.
4. `## 3. 논거 구조 (판시 이유 / 학설 대립)` — Competing positions (문언·체계·입법취지·이익형량) and the decisive step that tipped the outcome.
5. `## 4. 사안 포섭 및 구별 포인트 (Distinguishing)` — Concrete facts that triggered the rule, and which factual changes would flip the result.
6. `## 5. 원문 핵심 판시 발췌` — Exact holding sentences with citation.
7. `## 내 메모 & 연결고리`

### C. Lecture / Podcast / Video / Interview (`media/`, `type: lecture | podcast | video`)
- **Reorganize by theme, never chronological chatter:** Strip greetings, tangents, and repetition, **but keep the speaker's concrete stories, analogies, and mental models** paired with each claim (stripping examples makes talks lifeless).
1. `## ⚡ 핵심 메시지 (3–4 Bullets)`
2. `## 1. 연사 맥락 & 관점의 출발점` — Who is speaking, from what field/experience, and what conventional wisdom they push against.
3. `## 2. 주제별 핵심 논의` — 3–5 thematic `###` sections (Claim → Reasoning → Concrete Case/Example).
4. `## 3. 인상적인 발화 (Verbatim)` — Memorable direct quotes with `[MM:SS]` timestamps when available.
5. `## 내 메모 & 연결고리`

### D. Essay / Blog / Community Thread (`clippings/`, `type: blog | community | news`)
1. `## ⚡ 핵심 요지`
2. `## 1. 문제 제기 및 핵심 시각`
3. `## 2. 주요 논거 및 현장 디테일` — Preserve concrete first-hand tips, workflows, numbers, or contrarian points that make practitioner/community posts valuable. Explicitly separate verifiable facts from personal anecdotes. If community comments contain sharp rebuttals or additions, summarize them under `### 주요 반론·보충 의견`.
4. `## 3. 원문 핵심 문장`
5. `## 내 메모 & 연결고리`

### E. Personal Memo / Original Thought (`notes/`, `type: memo`)
- **Highest authority — preserve the user's authentic voice:** Never rewrite rough personal notes into sterile AI textbook prose.
1. Clean up only broken line wraps and obvious typos while keeping the user's exact wording, tone, and phrasing intact in the main body.
2. If the dump contains multiple tangled ideas, group them gently under clear subheadings without altering the underlying sentences.
3. Add a brief `## 확장 질문 & 연결고리` section at the bottom *only* to link related library notes (`[[...]]`) or record open questions implied by the memo.

### F. Email / Assignment / Operational Record (`records/`, `type: email | assignment`)
1. Context block (`발신/과목`, `일시/마감`, `핵심 목적`)
2. `## 핵심 요구사항 및 결정 사항`
3. `## 기한 및 후속 조치 (Action Items)` — Checklist (`- [ ]`) if actionable tasks exist.
4. `## 본문 정리` — Clean, reflowed full content + summary of any attachments.
