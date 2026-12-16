"""Pure-Python OCR line clustering, unread badge parsing, and chat name matching."""

from __future__ import annotations

import re
from typing import Callable, Sequence

from kakaotalk_mcp.domain.models import MainListRow, OcrLine

TIMESTAMP_RE = re.compile(
    r"^(?:오전|오후)\s*\d{1,2}\s*:\s*\d{2}$"
    r"|^어제$"
    r"|^\d{4}[.\-/]\s*\d{1,2}[.\-/]\s*\d{1,2}$"
    r"|^\d{1,2}월\s*\d{1,2}일$"
    r"|^\d{1,2}:\d{2}\s*(?:AM|PM)$",
    re.IGNORECASE,
)

TRAILING_TIMESTAMP_RE = re.compile(
    r"(?:오전|오후)\s*\d{1,2}\s*:\s*\d{2}$"
    r"|어제$"
    r"|\d{4}[.\-/]\s*\d{1,2}[.\-/]\s*\d{1,2}$"
    r"|\d{1,2}월\s*\d{1,2}일$"
)

SECTION_HEADER_RE = re.compile(
    r"^(?:채팅방|친구|내\s*프로필|즐겨찾기|오픈채팅|플러스친구|채널|통합검색|그룹)(?:\s*\d+)?$"
)

UNREAD_BADGE_RE = re.compile(r"^(?P<num>\d{1,4})\+?$")

RedBadgeChecker = Callable[[int, int, int, int], bool]


def split_title_and_member_count(text: str) -> tuple[str, int | None]:
    """Strip OCR badge artifacts and extract optional trailing group member count."""
    cleaned = TRAILING_TIMESTAMP_RE.sub("", text.strip()).strip()
    cleaned = re.sub(r"^[0Oo@]\s*(?=[가-힣A-Za-z\[])", "", cleaned).strip()
    cleaned = re.sub(r"\s+[%′』•·]+$", "", cleaned).strip()
    m = re.match(r"^(.+?)\s+(\d{1,4})(?:\s*[%′』•·]+)?$", cleaned)
    if m and not m.group(1).isdigit():
        return m.group(1).strip(), int(m.group(2))
    return cleaned, None


def is_section_header(text: str) -> bool:
    """Return True for non-room list divider headers like '채팅방 3' or '친구 1'."""
    return bool(SECTION_HEADER_RE.match(text.strip()))


def _is_section_header_line(line: OcrLine, ctrl_width: int) -> bool:
    """Filter section headers ('친구 1', '채팅방 3') including OCR-misread headers in the far-left margin."""
    if is_section_header(line.text):
        return True
    header_col_max_x = max(42, int(ctrl_width * 0.14))
    return line.x < header_col_max_x


def _is_avatar_noise(line: OcrLine, ctrl_width: int) -> bool:
    """Filter out tiny 1-2 char OCR noise inside the left profile avatar column."""
    avatar_col_max_x = max(72, int(ctrl_width * 0.22))
    txt = line.text.strip()
    if line.x < avatar_col_max_x and len(txt) <= 2 and not re.search(r"[가-힣A-Za-z]", txt):
        return True
    return False


def _cluster_rows_by_y(
    lines: Sequence[OcrLine],
    ctrl_width: int,
    row_pitch_threshold: int = 54,
) -> list[list[OcrLine]]:
    """Group OCR lines belonging to the same KakaoTalk list row (~60-84px tall)."""
    sorted_lines = sorted(lines, key=lambda it: (it.y, it.x))
    clusters: list[list[OcrLine]] = []

    for line in sorted_lines:
        txt = line.text.strip()
        if not txt or _is_section_header_line(line, ctrl_width) or _is_avatar_noise(line, ctrl_width):
            continue
        if not clusters:
            clusters.append([line])
            continue

        anchor_y = min(it.y for it in clusters[-1])
        if line.y - anchor_y <= row_pitch_threshold:
            clusters[-1].append(line)
        else:
            clusters.append([line])
    return clusters


def parse_main_list_rows(
    lines: Sequence[OcrLine],
    ctrl_width: int,
    red_badge_checker: RedBadgeChecker | None = None,
) -> list[MainListRow]:
    """Parse OCR lines from ChatRoomListCtrl / SearchListCtrl into structured MainListRow items."""
    if not lines:
        return []

    right_col_x = max(120, int(ctrl_width * 0.68))
    clusters = _cluster_rows_by_y(lines, ctrl_width=ctrl_width)
    rows: list[MainListRow] = []

    for cluster in clusters:
        left_lines = [it for it in cluster if it.x < right_col_x]
        right_lines = [it for it in cluster if it.x >= right_col_x]

        if not left_lines:
            # Handle case where clean_title stripped right-side words onto left column
            left_lines = sorted(cluster, key=lambda it: (it.y, it.x))

        left_lines.sort(key=lambda it: (it.y, it.x))
        title_line = left_lines[0]
        title_source = title_line.clean_title or title_line.text
        title, member_count = split_title_and_member_count(title_source)
        if not title or is_section_header(title):
            continue

        preview_lines = [
            it.text.strip()
            for it in left_lines[1:]
            if it.text.strip() and not TIMESTAMP_RE.match(it.text.strip())
        ]
        preview = " ".join(preview_lines).strip()

        timestamp = ""
        unread_count: int | None = None
        right_lines.sort(key=lambda it: (it.y, it.x))
        for r_item in right_lines:
            r_txt = r_item.text.strip()
            if not timestamp and TIMESTAMP_RE.match(r_txt):
                timestamp = r_txt
                continue
            m_badge = UNREAD_BADGE_RE.match(r_txt)
            if m_badge and unread_count is None:
                is_below_title = r_item.y >= title_line.y + 8
                if red_badge_checker is not None:
                    if red_badge_checker(r_item.x, r_item.y, r_item.width, r_item.height):
                        unread_count = int(m_badge.group("num"))
                elif is_below_title:
                    unread_count = int(m_badge.group("num"))

        rows.append(
            MainListRow(
                title=title,
                member_count=member_count,
                preview=preview,
                timestamp=timestamp,
                unread_count=unread_count,
                click_x=title_line.cx,
                click_y=title_line.cy,
                raw_text=" | ".join(it.text.strip() for it in cluster if it.text.strip()),
            )
        )

    return rows


def deduplicate_rows(pages: Sequence[Sequence[MainListRow]]) -> list[MainListRow]:
    """Deduplicate MainListRow items scanned across multiple scroll pages while keeping order."""
    seen: set[tuple[str, str, str]] = set()
    result: list[MainListRow] = []
    for page in pages:
        for row in page:
            key = (
                re.sub(r"\s+", "", row.title.lower()),
                row.timestamp.strip(),
                row.preview.strip()[:60],
            )
            if key in seen:
                continue
            seen.add(key)
            result.append(row)
    return result


def score_row_title(title: str, raw_text: str, query: str, x_pos: int = 60) -> int:
    """Compute a deterministic match score between a row title and search query."""
    q_plain = query.strip().lower()
    q_norm = re.sub(r"\s+", "", q_plain)
    if not q_norm:
        return 0

    clean_low = title.strip().lower()
    clean_nospace = re.sub(r"\s+", "", clean_low)
    raw_nospace = re.sub(r"\s+", "", raw_text.strip().lower())

    score = 0
    if clean_nospace == q_norm or clean_low == q_plain:
        score = 100
    elif len(q_norm) == 1:
        # Strict guard: 1-char names like "집" match "집4" (group member count) but never "모집"
        if re.match(rf"^{re.escape(q_norm)}\d{{1,4}}$", clean_nospace):
            score = 95
    elif clean_low.startswith(q_plain + " ") or (
        clean_low.split() and clean_low.split()[0] == q_plain
    ):
        score = 85
    elif q_norm in clean_nospace:
        length_penalty = min(20, max(0, len(clean_nospace) - len(q_norm)))
        score = 70 - length_penalty
    elif q_norm in raw_nospace:
        score = 35

    if score > 0 and x_pos >= 45:
        score += 5
    return score


def find_best_row_match(
    rows: Sequence[MainListRow],
    query: str,
    min_score: int = 40,
) -> MainListRow | None:
    """Select the highest-scoring MainListRow for query, preferring higher rows on ties."""
    scored: list[tuple[int, int, MainListRow]] = []
    for row in rows:
        score = score_row_title(row.title, row.raw_text, query, x_pos=row.click_x)
        if score >= min_score:
            scored.append((score, -row.click_y, row))
    if not scored:
        return None
    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return scored[0][2]
