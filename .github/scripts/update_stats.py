"""Automated GitHub profile stats SVG generator (Python 3 stdlib only)."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import http.client
import json
import os
from pathlib import Path
import sys
from typing import Callable
import urllib.error
import urllib.request
from xml.sax.saxutils import escape as xml_escape

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_OUTPUT = REPO_ROOT / "assets" / "stats.svg"
DEFAULT_STREAK_OUTPUT = REPO_ROOT / "assets" / "streak.svg"
DEFAULT_USERNAME = "sushil930"
GRAPHQL_ENDPOINT = "https://api.github.com/graphql"

# Palette tokens (harmonized with assets/stack.svg and assets/banner.webp)
BG_CANVAS = "#0d1117"
BG_ELEVATED = "#161b22"
BORDER_SUBTLE = "#21262d"
BORDER_STRUCTURAL = "#30363d"
TEXT_PRIMARY = "#e6edf3"
TEXT_SECONDARY = "#8b949e"
TEXT_SLATE = "#7d8590"
ACCENT_TEAL = "#4ecdc4"

LANG_PALETTE: tuple[str, ...] = (
    "#4ecdc4",
    "#3b8c96",
    "#6e859c",
    "#4f5d6b",
    "#8b949e",
)

# Camo-safe system font stacks (zero @import webfonts)
FONT_SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
FONT_MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

CONTRIB_KEYS: tuple[str, ...] = (
    "totalCommitContributions",
    "totalIssueContributions",
    "totalPullRequestContributions",
    "totalPullRequestReviewContributions",
)

GRAPHQL_QUERY = """
query ($login: String!, $after: String) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
      totalIssueContributions
      totalPullRequestContributions
      totalPullRequestReviewContributions
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            contributionCount
          }
        }
      }
    }
    pullRequests {
      totalCount
    }
    repositories(
      first: 100
      after: $after
      ownerAffiliations: OWNER
      isFork: false
      privacy: PUBLIC
    ) {
      totalCount
      pageInfo {
        hasNextPage
        endCursor
      }
      nodes {
        stargazerCount
        primaryLanguage {
          name
          color
        }
        languages(first: 8, orderBy: { field: SIZE, direction: DESC }) {
          edges {
            size
            node {
              name
              color
            }
          }
        }
      }
    }
  }
}
""".strip()

SAMPLE_STATS = {
    "contributions_year": 846,
    "pull_requests": 34,
    "public_repos": 18,
    "total_stars": 24,
    "languages": [
        ("TypeScript", 184200, "#3178c6"),
        ("Python", 118500, "#3572A5"),
        ("JavaScript", 76400, "#f1e05a"),
        ("CSS", 31200, "#563d7c"),
        ("HTML", 19700, "#e34c26"),
    ],
    "weekly_counts": [11, 16, 13, 21, 18, 29, 15, 34, 24, 38, 27, 32],
}


STREAK_META_QUERY = """
query ($login: String!) {
  user(login: $login) {
    createdAt
    contributionsCollection {
      contributionYears
    }
  }
}
""".strip()

SAMPLE_STREAK = {
    "total_contributions": 757,
    "started_label": "22 Apr 2023 - Present",
    "current_streak": 27,
    "current_range": "4 Jun - 30 Jun",
    "longest_streak": 27,
    "longest_range": "4 Jun - 30 Jun",
}


@dataclass(frozen=True)
class StreakStats:
    """Lifetime GitHub contribution totals and streak statistics."""

    username: str
    total_contributions: int
    started_label: str
    current_streak: int
    current_range: str
    longest_streak: int
    longest_range: str


class GitHubStatsError(RuntimeError):
    """Raised when GitHub stats retrieval or validation fails."""


@dataclass
class StatsSnapshot:
    """Normalized GitHub telemetry snapshot rendered into stats.svg."""

    username: str
    contributions_year: int
    pull_requests: int
    public_repos: int
    total_stars: int
    languages: list[tuple[str, int, str]]
    weekly_counts: list[int]


def _escape(value: str) -> str:
    """Escape text for XML attributes and element bodies."""
    return xml_escape(value, {'"': "&quot;", "'": "&apos;"})


def _truncate(text: str, max_chars: int) -> str:
    """Shorten display text cleanly before XML escaping."""
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 1].rstrip() + "…"


def _default_transport(payload: bytes, headers: dict[str, str]) -> dict:
    """Execute a synchronous POST request against GitHub's GraphQL API."""
    request = urllib.request.Request(
        GRAPHQL_ENDPOINT,
        data=payload,
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = response.read().decode("utf-8")
    parsed = json.loads(body)
    if not isinstance(parsed, dict):
        raise GitHubStatsError("GitHub GraphQL returned a non-object JSON payload.")
    return parsed


def _extract_weekly_counts(weeks: list[dict]) -> list[int]:
    """Return the last 12 weeks of contribution counts from calendar weeks."""
    counts: list[int] = []
    for week in weeks[-12:]:
        if not isinstance(week, dict):
            continue
        days = week.get("contributionDays")
        if isinstance(days, list):
            week_total = sum(
                max(0, int(day.get("contributionCount") or 0))
                for day in days
                if isinstance(day, dict)
            )
        else:
            week_total = max(0, int(week.get("contributionCount") or 0))
        counts.append(week_total)
    return counts


def _extract_contributions_year(cc: dict) -> int:
    """Sum commit/issue/PR/review contributions, falling back to calendar total."""
    if any(key in cc for key in CONTRIB_KEYS):
        return sum(max(0, int(cc.get(key) or 0)) for key in CONTRIB_KEYS)
    calendar = cc.get("contributionCalendar") or {}
    return max(0, int(calendar.get("totalContributions") or 0))


def fetch_github_stats(
    username: str,
    token: str,
    transport: Callable[[bytes, dict[str, str]], dict] | None = None,
) -> StatsSnapshot:
    """Fetch and aggregate public GitHub profile stats via GraphQL."""
    clean_user = username.strip()
    clean_token = token.strip()
    if not clean_user:
        raise GitHubStatsError("GitHub username must be non-empty.")
    if not clean_token:
        raise GitHubStatsError("GitHub token is required for live stats fetch.")

    run_transport = transport or _default_transport
    headers = {
        "Authorization": f"Bearer {clean_token}",
        "Content-Type": "application/json",
        "Accept": "application/vnd.github+json",
        "User-Agent": "sushil930-profile-stats",
    }

    after: str | None = None
    seen_cursors: set[str] = set()
    contributions_year = 0
    pull_requests = 0
    weekly_counts: list[int] = []
    public_repos_total: int | None = None
    counted_repos = 0
    total_stars = 0
    lang_bytes: dict[str, int] = {}
    lang_colors: dict[str, str] = {}

    for page_idx in range(50):
        payload = json.dumps(
            {
                "query": GRAPHQL_QUERY,
                "variables": {"login": clean_user, "after": after},
            }
        ).encode("utf-8")

        try:
            response = run_transport(payload, headers)
        except GitHubStatsError:
            raise
        except (
            urllib.error.HTTPError,
            urllib.error.URLError,
            http.client.HTTPException,
            TimeoutError,
            OSError,
            ValueError,
        ) as exc:
            raise GitHubStatsError(f"GitHub GraphQL request failed: {exc}") from exc

        if not isinstance(response, dict):
            raise GitHubStatsError("GitHub GraphQL response must be a JSON object.")
        if response.get("errors"):
            raise GitHubStatsError(f"GitHub GraphQL returned errors: {response['errors']}")

        user = (response.get("data") or {}).get("user")
        if not isinstance(user, dict):
            raise GitHubStatsError(f"GitHub user '{clean_user}' not found in GraphQL response.")

        if page_idx == 0:
            cc = user.get("contributionsCollection") or {}
            contributions_year = _extract_contributions_year(cc)
            calendar = cc.get("contributionCalendar") or {}
            weeks = calendar.get("weeks") or []
            if isinstance(weeks, list):
                weekly_counts = _extract_weekly_counts(weeks)
            pull_requests = max(0, int((user.get("pullRequests") or {}).get("totalCount") or 0))

        repos_conn = user.get("repositories") or {}
        if page_idx == 0 and repos_conn.get("totalCount") is not None:
            public_repos_total = max(0, int(repos_conn["totalCount"]))

        nodes = repos_conn.get("nodes") or []
        for repo in nodes:
            if not isinstance(repo, dict):
                continue
            counted_repos += 1
            total_stars += max(0, int(repo.get("stargazerCount") or 0))
            edges = (repo.get("languages") or {}).get("edges") or []
            for edge in edges:
                if not isinstance(edge, dict):
                    continue
                size = int(edge.get("size") or 0)
                node = edge.get("node") or {}
                lang_name = str(node.get("name") or "").strip()
                lang_color = str(node.get("color") or "").strip() or TEXT_SECONDARY
                if lang_name and size > 0:
                    lang_bytes[lang_name] = lang_bytes.get(lang_name, 0) + size
                    lang_colors.setdefault(lang_name, lang_color)

        page_info = repos_conn.get("pageInfo") or {}
        end_cursor = page_info.get("endCursor")
        if not page_info.get("hasNextPage") or not end_cursor or end_cursor in seen_cursors:
            break
        seen_cursors.add(end_cursor)
        after = str(end_cursor)

    sorted_langs = [
        (name, byte_count, lang_colors[name])
        for name, byte_count in sorted(lang_bytes.items(), key=lambda kv: (-kv[1], kv[0].lower()))
    ]
    return StatsSnapshot(
        username=clean_user,
        contributions_year=contributions_year,
        pull_requests=pull_requests,
        public_repos=public_repos_total if public_repos_total is not None else counted_repos,
        total_stars=total_stars,
        languages=sorted_langs,
        weekly_counts=weekly_counts,
    )


def _allocate_percentages(sizes: list[int]) -> list[int]:
    """Convert byte sizes to integer percentages summing strictly to 100."""
    total = sum(sizes)
    if total <= 0:
        return [0] * len(sizes)
    exact = [(size * 100.0) / total for size in sizes]
    floors = [int(value) for value in exact]
    remainder = 100 - sum(floors)
    rank = sorted(range(len(sizes)), key=lambda idx: (-(exact[idx] - floors[idx]), idx))
    for idx in rank[:remainder]:
        floors[idx] += 1
    return floors


def _prepare_language_slices(languages: list[tuple[str, int, str]]) -> list[tuple[str, int, int, str]]:
    """Normalize top 5 language slices (or top 4 + Other) with palette colors."""
    cleaned = [
        (str(name), max(0, int(size)))
        for name, size, _ in languages
        if str(name).strip() and int(size) > 0
    ]
    if not cleaned:
        return []

    cleaned.sort(key=lambda item: (-item[1], item[0].lower()))
    if len(cleaned) > 5:
        other_bytes = sum(size for _, size in cleaned[4:])
        display = cleaned[:4] + [("Other", other_bytes)]
    else:
        display = cleaned

    percentages = _allocate_percentages([size for _, size in display])
    return [
        (name, size, pct, LANG_PALETTE[idx % len(LANG_PALETTE)])
        for idx, ((name, size), pct) in enumerate(zip(display, percentages))
    ]


def _render_section_header(x: int, title: str, right_meta: str | None = None, right_x: int = 0) -> list[str]:
    """Render an editorial monospace section header with teal left accent tick."""
    lines = [
        f'<rect x="{x}" y="28" width="2" height="11" rx="1" fill="{ACCENT_TEAL}"/>',
        f'<text x="{x + 10}" y="38" font-family="{FONT_MONO}" font-size="11" '
        f'font-weight="600" letter-spacing="1.4" fill="{TEXT_SECONDARY}">{_escape(title)}</text>',
    ]
    if right_meta:
        lines.append(
            f'<text x="{right_x}" y="38" text-anchor="end" font-family="{FONT_MONO}" '
            f'font-size="10" font-weight="500" letter-spacing="0.8" fill="{TEXT_SLATE}">'
            f"{_escape(right_meta)}</text>"
        )
    return lines


def _render_overview_column(stats: StatsSnapshot) -> list[str]:
    """Render Column 1: 4 key overview telemetry rows."""
    handle = f"@{_truncate(stats.username, 15)}" if stats.username else None
    lines = _render_section_header(28, "OVERVIEW", right_meta=handle, right_x=264)
    rows = (
        ("Contributions", max(0, int(stats.contributions_year))),
        ("Pull Requests", max(0, int(stats.pull_requests))),
        ("Repositories", max(0, int(stats.public_repos))),
        ("Stars", max(0, int(stats.total_stars))),
    )
    row_ys = (72, 101, 130, 159)
    for idx, (row_y, (label, value)) in enumerate(zip(row_ys, rows)):
        if idx > 0:
            lines.append(
                f'<line x1="28" y1="{row_y - 19}" x2="264" y2="{row_y - 19}" '
                f'stroke="{BORDER_SUBTLE}" stroke-width="1"/>'
            )
        lines.extend(
            [
                f'<text x="28" y="{row_y}" font-family="{FONT_SANS}" font-size="12.5" '
                f'font-weight="400" fill="{TEXT_SECONDARY}">{_escape(label)}</text>',
                f'<text x="264" y="{row_y}" text-anchor="end" font-family="{FONT_MONO}" '
                f'font-size="13.5" font-weight="600" fill="{TEXT_PRIMARY}">{value:,}</text>',
            ]
        )
    return lines


def _render_languages_column(stats: StatsSnapshot) -> list[str]:
    """Render Column 2: stacked proportional bar + top language breakdown."""
    bar_x, bar_y, bar_w, bar_h = 304, 56, 272, 8
    slices = _prepare_language_slices(stats.languages)
    lines = _render_section_header(
        304,
        "LANGUAGES",
        right_meta="TOP SHARE" if slices else None,
        right_x=576,
    )
    lines.append(
        f'<rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4" '
        f'fill="{BG_ELEVATED}" stroke="{BORDER_SUBTLE}" stroke-width="1"/>'
    )

    if not slices:
        lines.append(
            f'<text x="304" y="114" font-family="{FONT_MONO}" font-size="12" '
            f'fill="{TEXT_SLATE}">No language data</text>'
        )
        return lines

    total_bytes = sum(size for _, size, _, _ in slices)
    cursor_x = float(bar_x)
    segment_rects: list[str] = []
    for idx, (_, size, _, color) in enumerate(slices):
        if idx == len(slices) - 1:
            seg_w = max(0.0, (bar_x + bar_w) - cursor_x)
        else:
            seg_w = (size / total_bytes) * bar_w
        if seg_w > 0.0:
            segment_rects.append(
                f'<rect x="{cursor_x:.2f}" y="{bar_y}" width="{seg_w:.2f}" '
                f'height="{bar_h}" fill="{color}"/>'
            )
            cursor_x += seg_w

    lines.append('<g clip-path="url(#lang-bar-clip)">')
    lines.extend(f"  {rect}" for rect in segment_rects)
    lines.append("</g>")

    row_ys = (86, 105, 124, 143, 162)
    for row_y, (name, _, pct, color) in zip(row_ys, slices):
        display_name = _escape(_truncate(name, 26))
        lines.extend(
            [
                f'<rect x="304" y="{row_y - 8}" width="8" height="8" rx="2" fill="{color}"/>',
                f'<text x="320" y="{row_y}" font-family="{FONT_SANS}" font-size="12.5" '
                f'font-weight="400" fill="{TEXT_PRIMARY}">{display_name}</text>',
                f'<text x="576" y="{row_y}" text-anchor="end" font-family="{FONT_MONO}" '
                f'font-size="11.5" font-weight="500" fill="{TEXT_SECONDARY}">{pct}%</text>',
            ]
        )
    return lines


def _render_sparkline_column(stats: StatsSnapshot) -> list[str]:
    """Render Column 3: 12-week contribution rhythm sparkline inside #161b22 frame."""
    box_x, box_y, box_w, box_h = 616, 56, 236, 88
    plot_x0, plot_x1 = 628.0, 840.0
    plot_y_top, plot_y_bottom = 68.0, 132.0
    flat_y = 128.0

    counts = [max(0, int(val)) for val in stats.weekly_counts[-12:]]
    max_val = max(counts) if counts else 0
    latest_val = counts[-1] if counts else 0

    lines = _render_section_header(
        616,
        "12-WEEK RHYTHM",
        right_meta=f"{latest_val:,}/WK" if counts else "0/WK",
        right_x=852,
    )
    lines.extend(
        [
            f'<rect x="{box_x}" y="{box_y}" width="{box_w}" height="{box_h}" rx="4" '
            f'fill="{BG_ELEVATED}" stroke="{BORDER_SUBTLE}" stroke-width="1"/>',
            f'<line x1="{plot_x0:.0f}" y1="100" x2="{plot_x1:.0f}" y2="100" '
            f'stroke="{BORDER_SUBTLE}" stroke-width="1" stroke-dasharray="2 3"/>',
            f'<line x1="{plot_x0:.0f}" y1="{plot_y_bottom:.0f}" x2="{plot_x1:.0f}" y2="{plot_y_bottom:.0f}" '
            f'stroke="{BORDER_SUBTLE}" stroke-width="1"/>',
        ]
    )

    if max_val <= 0:
        n_pts = max(2, len(counts))
        step_x = (plot_x1 - plot_x0) / (n_pts - 1)
        points = [(plot_x0 + idx * step_x, flat_y) for idx in range(n_pts)]
        line_d = "M " + " L ".join(f"{px:.1f} {py:.1f}" for px, py in points)
        lines.append(
            f'<path d="{line_d}" fill="none" stroke="{ACCENT_TEAL}" '
            f'stroke-opacity="0.45" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"/>'
        )
    else:
        if len(counts) == 1:
            single_y = (plot_y_top + plot_y_bottom) / 2.0
            points = [(plot_x0, single_y), (plot_x1, single_y)]
        else:
            step_x = (plot_x1 - plot_x0) / (len(counts) - 1)
            span_y = plot_y_bottom - plot_y_top
            points = [
                (plot_x0 + idx * step_x, plot_y_bottom - (count / max_val) * span_y)
                for idx, count in enumerate(counts)
            ]
        line_d = "M " + " L ".join(f"{px:.1f} {py:.1f}" for px, py in points)
        area_d = f"{line_d} L {points[-1][0]:.1f} {plot_y_bottom:.1f} L {points[0][0]:.1f} {plot_y_bottom:.1f} Z"
        end_x, end_y = points[-1]
        lines.extend(
            [
                f'<path d="{area_d}" fill="url(#spark-grad)"/>',
                f'<path d="{line_d}" fill="none" stroke="{ACCENT_TEAL}" stroke-width="2" '
                f'stroke-linecap="round" stroke-linejoin="round"/>',
                f'<circle cx="{end_x:.1f}" cy="{end_y:.1f}" r="3" fill="{ACCENT_TEAL}" '
                f'stroke="{BG_CANVAS}" stroke-width="1.5"/>',
            ]
        )

    left_caption = f"{len(counts)}W AGO" if len(counts) > 1 else "12W WINDOW"
    lines.extend(
        [
            f'<text x="616" y="162" font-family="{FONT_MONO}" font-size="10" '
            f'font-weight="500" letter-spacing="0.8" fill="{TEXT_SLATE}">{left_caption}</text>',
            f'<text x="852" y="162" text-anchor="end" font-family="{FONT_MONO}" font-size="10" '
            f'font-weight="500" letter-spacing="0.8" fill="{TEXT_SECONDARY}">PEAK {max_val:,}/WK</text>',
        ]
    )
    return lines


def render_stats_svg(stats: StatsSnapshot) -> str:
    """Render an 880x196 Camo-safe dark telemetry card matching assets/stack.svg."""
    width, height = 880, 196
    aria_label = f"GitHub Stats for {stats.username or DEFAULT_USERNAME}"

    body_lines: list[str] = [
        "<defs>",
        '  <clipPath id="lang-bar-clip">',
        '    <rect x="304" y="56" width="272" height="8" rx="4"/>',
        "  </clipPath>",
        '  <linearGradient id="spark-grad" x1="0" y1="0" x2="0" y2="1">',
        f'    <stop offset="0%" stop-color="{ACCENT_TEAL}" stop-opacity="0.24"/>',
        f'    <stop offset="100%" stop-color="{ACCENT_TEAL}" stop-opacity="0.0"/>',
        "  </linearGradient>",
        "</defs>",
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="{BG_CANVAS}"/>',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="6" '
        f'fill="none" stroke="{BORDER_STRUCTURAL}" stroke-width="1"/>',
        f'<line x1="284" y1="24" x2="284" y2="172" stroke="{BORDER_SUBTLE}" stroke-width="1"/>',
        f'<line x1="596" y1="24" x2="596" y2="172" stroke="{BORDER_SUBTLE}" stroke-width="1"/>',
    ]
    body_lines.extend(_render_overview_column(stats))
    body_lines.extend(_render_languages_column(stats))
    body_lines.extend(_render_sparkline_column(stats))

    inner = "\n  ".join(body_lines)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img" aria-label="{_escape(aria_label)}">\n'
        f"  {inner}\n"
        "</svg>\n"
    )


def _build_sample_snapshot(username: str) -> StatsSnapshot:
    """Create a deterministic offline snapshot for initial assets/stats.svg build."""
    return StatsSnapshot(
        username=username,
        contributions_year=int(SAMPLE_STATS["contributions_year"]),
        pull_requests=int(SAMPLE_STATS["pull_requests"]),
        public_repos=int(SAMPLE_STATS["public_repos"]),
        total_stars=int(SAMPLE_STATS["total_stars"]),
        languages=list(SAMPLE_STATS["languages"]),
        weekly_counts=list(SAMPLE_STATS["weekly_counts"]),
    )


def _format_day(d: date, *, include_year: bool = False) -> str:
    """Format a date as '4 Jun' or '22 Apr 2023' without leading zero on day."""
    month = d.strftime("%b")
    return f"{d.day} {month} {d.year}" if include_year else f"{d.day} {month}"


def _format_streak_range(start: date, end: date, ref_year: int) -> str:
    """Format a streak span concisely, showing years when outside ref_year or cross-year."""
    if start == end:
        return _format_day(start, include_year=(start.year != ref_year))
    if start.year != end.year:
        return f"{_format_day(start, include_year=True)} - {_format_day(end, include_year=True)}"
    show_year = end.year != ref_year
    return f"{_format_day(start, include_year=show_year)} - {_format_day(end, include_year=show_year)}"


def compute_streak_stats(
    daily_counts: dict[str, int],
    created_at: str,
    today: date | None = None,
    username: str = DEFAULT_USERNAME,
) -> StreakStats:
    """Compute lifetime total contributions, current streak, and longest streak."""
    ref_today = today or datetime.now(timezone.utc).date()

    # Parse account creation date for the 'Total Contributions' span label.
    joined_label = "Present"
    if created_at:
        try:
            joined_dt = date.fromisoformat(created_at[:10])
            joined_label = f"{_format_day(joined_dt, include_year=True)} - Present"
        except ValueError:
            joined_label = "Present"

    parsed_days: dict[date, int] = {}
    for raw_date, raw_count in daily_counts.items():
        try:
            d = date.fromisoformat(str(raw_date)[:10])
        except ValueError:
            continue
        if d > ref_today:
            continue
        count = max(0, int(raw_count or 0))
        parsed_days[d] = max(parsed_days.get(d, 0), count)

    total_contributions = sum(parsed_days.values())

    active_dates = sorted(d for d, count in parsed_days.items() if count > 0)
    if not active_dates:
        return StreakStats(
            username=username,
            total_contributions=total_contributions,
            started_label=joined_label,
            current_streak=0,
            current_range="No active streak",
            longest_streak=0,
            longest_range="No contributions yet",
        )

    # Compute longest consecutive active streak across all dates.
    longest_len = 0
    longest_start = active_dates[0]
    longest_end = active_dates[0]
    run_start = active_dates[0]
    prev = active_dates[0]
    for cur in active_dates[1:]:
        if cur == prev + timedelta(days=1):
            prev = cur
            continue
        run_len = (prev - run_start).days + 1
        if run_len >= longest_len:
            longest_len = run_len
            longest_start, longest_end = run_start, prev
        run_start = cur
        prev = cur
    run_len = (prev - run_start).days + 1
    if run_len >= longest_len:
        longest_len = run_len
        longest_start, longest_end = run_start, prev

    # Compute current active streak (allows today to be 0 if yesterday was active).
    current_end: date | None = None
    if parsed_days.get(ref_today, 0) > 0:
        current_end = ref_today
    elif parsed_days.get(ref_today - timedelta(days=1), 0) > 0:
        current_end = ref_today - timedelta(days=1)

    if current_end is None:
        current_len = 0
        current_range = "No active streak"
    else:
        current_start = current_end
        while parsed_days.get(current_start - timedelta(days=1), 0) > 0:
            current_start -= timedelta(days=1)
        current_len = (current_end - current_start).days + 1
        current_range = _format_streak_range(current_start, current_end, ref_today.year)

    return StreakStats(
        username=username,
        total_contributions=total_contributions,
        started_label=joined_label,
        current_streak=current_len,
        current_range=current_range,
        longest_streak=longest_len,
        longest_range=_format_streak_range(longest_start, longest_end, ref_today.year),
    )


def _run_graphql(
    query: str,
    variables: dict,
    headers: dict[str, str],
    run_transport: Callable[[bytes, dict[str, str]], dict],
) -> dict:
    """Execute one GraphQL request and validate response shape and errors."""
    payload = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    try:
        response = run_transport(payload, headers)
    except GitHubStatsError:
        raise
    except (
        urllib.error.HTTPError,
        urllib.error.URLError,
        http.client.HTTPException,
        TimeoutError,
        OSError,
        ValueError,
    ) as exc:
        raise GitHubStatsError(f"GitHub GraphQL request failed: {exc}") from exc

    if not isinstance(response, dict):
        raise GitHubStatsError("GitHub GraphQL response must be a JSON object.")
    if response.get("errors"):
        raise GitHubStatsError(f"GitHub GraphQL returned errors: {response['errors']}")
    return response


def fetch_streak_stats(
    username: str,
    token: str,
    transport: Callable[[bytes, dict[str, str]], dict] | None = None,
    today: date | None = None,
) -> StreakStats:
    """Fetch lifetime contributions across every contribution year since account creation."""
    clean_user = username.strip()
    clean_token = token.strip()
    if not clean_user:
        raise GitHubStatsError("GitHub username must be non-empty.")
    if not clean_token:
        raise GitHubStatsError("GitHub token is required for live streak fetch.")

    run_transport = transport or _default_transport
    headers = {
        "Authorization": f"Bearer {clean_token}",
        "Content-Type": "application/json",
        "Accept": "application/vnd.github+json",
        "User-Agent": "sushil930-profile-stats",
    }

    meta_resp = _run_graphql(STREAK_META_QUERY, {"login": clean_user}, headers, run_transport)
    user = (meta_resp.get("data") or {}).get("user")
    if not isinstance(user, dict):
        raise GitHubStatsError(f"GitHub user '{clean_user}' not found in GraphQL response.")

    created_at = str(user.get("createdAt") or "")
    years_raw = (user.get("contributionsCollection") or {}).get("contributionYears") or []
    years = sorted({int(y) for y in years_raw if isinstance(y, int) or str(y).isdigit()})

    ref_today = today or datetime.now(timezone.utc).date()
    if not years and created_at:
        try:
            start_yr = int(created_at[:4])
            years = list(range(start_yr, ref_today.year + 1))
        except ValueError:
            years = [ref_today.year]
    if not years:
        years = [ref_today.year]

    # Batch up to 5 years per GraphQL query to keep payloads compact and avoid API timeouts.
    daily_counts: dict[str, int] = {}
    for chunk_start in range(0, len(years), 5):
        chunk = years[chunk_start : chunk_start + 5]
        year_blocks = "\n".join(
            f'    y{yr}: contributionsCollection(from: "{yr}-01-01T00:00:00Z", to: "{yr}-12-31T23:59:59Z") {{\n'
            "      contributionCalendar {\n"
            "        weeks {\n"
            "          contributionDays {\n"
            "            date\n"
            "            contributionCount\n"
            "          }\n"
            "        }\n"
            "      }\n"
            "    }"
            for yr in chunk
        )
        batch_query = f"query ($login: String!) {{\n  user(login: $login) {{\n{year_blocks}\n  }}\n}}"
        batch_resp = _run_graphql(batch_query, {"login": clean_user}, headers, run_transport)
        batch_user = (batch_resp.get("data") or {}).get("user") or {}
        for yr in chunk:
            cc = batch_user.get(f"y{yr}") or {}
            weeks = (cc.get("contributionCalendar") or {}).get("weeks") or []
            for week in weeks:
                if not isinstance(week, dict):
                    continue
                for day in week.get("contributionDays") or []:
                    if not isinstance(day, dict):
                        continue
                    d_str = str(day.get("date") or "").strip()
                    if d_str:
                        cnt = max(0, int(day.get("contributionCount") or 0))
                        daily_counts[d_str] = max(daily_counts.get(d_str, 0), cnt)

    return compute_streak_stats(daily_counts, created_at, today=ref_today, username=clean_user)


def render_streak_svg(streak: StreakStats) -> str:
    """Render an 880x184 Camo-safe 3-column streak card in our #0d1117 / #4ecdc4 system."""
    width, height = 880, 184
    aria_label = f"GitHub Contribution Streak for {streak.username or DEFAULT_USERNAME}"
    ring_cx, ring_cy, ring_r = 440, 74, 41

    # Circular ring with an open gap at the top centered around x=440 for the flame mark.
    ring_path = (
        f"M {ring_cx - 16} {ring_cy - 37.7} "
        f"A {ring_r} {ring_r} 0 1 0 {ring_cx + 16} {ring_cy - 37.7}"
    )

    body_lines: list[str] = [
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="{BG_CANVAS}"/>',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="6" '
        f'fill="none" stroke="{BORDER_STRUCTURAL}" stroke-width="1"/>',
        f'<line x1="293" y1="24" x2="293" y2="160" stroke="{BORDER_SUBTLE}" stroke-width="1"/>',
        f'<line x1="587" y1="24" x2="587" y2="160" stroke="{BORDER_SUBTLE}" stroke-width="1"/>',
        # Column 1: Total Contributions
        f'<text x="146.5" y="84" text-anchor="middle" font-family="{FONT_SANS}" '
        f'font-size="40" font-weight="700" fill="{ACCENT_TEAL}">'
        f"{_escape(f'{max(0, int(streak.total_contributions)):,}')}</text>",
        f'<text x="146.5" y="118" text-anchor="middle" font-family="{FONT_SANS}" '
        f'font-size="14" font-weight="500" fill="{TEXT_PRIMARY}">Total Contributions</text>',
        f'<text x="146.5" y="142" text-anchor="middle" font-family="{FONT_MONO}" '
        f'font-size="11.5" fill="{TEXT_SECONDARY}">{_escape(streak.started_label)}</text>',
        # Column 2: Current Streak (ring + flame)
        f'<path d="{ring_path}" fill="none" stroke="{ACCENT_TEAL}" stroke-width="4" '
        f'stroke-linecap="round"/>',
        f'<g transform="translate({ring_cx - 10}, {ring_cy - 52}) scale(0.85)" fill="none" '
        f'stroke="{ACCENT_TEAL}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">'
        f'<path d="M 12 2.5 C 12.6 6.2 16.5 8 16.5 12.5 C 16.5 15.8 14.3 18.5 11.5 18.5 '
        f'C 8.7 18.5 6.5 16 6.5 12.8 C 6.5 10.6 7.8 9 8.7 7.8 C 8.8 9.2 9.5 10 10.3 10.1 '
        f'C 10.5 7.4 10.9 5.1 12 2.5 Z"/>'
        f'<path d="M 11.6 18.5 C 10.3 18.5 9.5 17.4 9.5 16.1 C 9.5 14.6 10.7 13.7 11.6 12.6 '
        f'C 12.5 13.7 13.6 14.6 13.6 16.1 C 13.6 17.4 12.9 18.5 11.6 18.5 Z" '
        f'fill="{ACCENT_TEAL}" stroke="none"/></g>',
        f'<text x="{ring_cx}" y="{ring_cy + 12}" text-anchor="middle" font-family="{FONT_SANS}" '
        f'font-size="36" font-weight="700" fill="{ACCENT_TEAL}">'
        f"{_escape(f'{max(0, int(streak.current_streak)):,}')}</text>",
        f'<text x="{ring_cx}" y="138" text-anchor="middle" font-family="{FONT_SANS}" '
        f'font-size="14" font-weight="700" fill="{TEXT_PRIMARY}">Current Streak</text>',
        f'<text x="{ring_cx}" y="160" text-anchor="middle" font-family="{FONT_MONO}" '
        f'font-size="11.5" fill="{TEXT_SECONDARY}">{_escape(streak.current_range)}</text>',
        # Column 3: Longest Streak
        f'<text x="733.5" y="84" text-anchor="middle" font-family="{FONT_SANS}" '
        f'font-size="40" font-weight="700" fill="{ACCENT_TEAL}">'
        f"{_escape(f'{max(0, int(streak.longest_streak)):,}')}</text>",
        f'<text x="733.5" y="118" text-anchor="middle" font-family="{FONT_SANS}" '
        f'font-size="14" font-weight="500" fill="{TEXT_PRIMARY}">Longest Streak</text>',
        f'<text x="733.5" y="142" text-anchor="middle" font-family="{FONT_MONO}" '
        f'font-size="11.5" fill="{TEXT_SECONDARY}">{_escape(streak.longest_range)}</text>',
    ]

    inner = "\n  ".join(body_lines)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img" aria-label="{_escape(aria_label)}">\n'
        f"  {inner}\n"
        "</svg>\n"
    )


def _build_sample_streak(username: str) -> StreakStats:
    """Create a deterministic offline streak card snapshot."""
    return StreakStats(
        username=username,
        total_contributions=int(SAMPLE_STREAK["total_contributions"]),
        started_label=str(SAMPLE_STREAK["started_label"]),
        current_streak=int(SAMPLE_STREAK["current_streak"]),
        current_range=str(SAMPLE_STREAK["current_range"]),
        longest_streak=int(SAMPLE_STREAK["longest_streak"]),
        longest_range=str(SAMPLE_STREAK["longest_range"]),
    )


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for generating assets/stats.svg (and optional assets/streak.svg)."""
    parser = argparse.ArgumentParser(description="Generate GitHub profile telemetry SVGs.")
    parser.add_argument(
        "--username",
        default=DEFAULT_USERNAME,
        help=f"GitHub username to query (default: {DEFAULT_USERNAME}).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Destination SVG file path (default: assets/stats.svg).",
    )
    parser.add_argument(
        "--streak-output",
        type=Path,
        default=None,
        help="Optional destination SVG file path for lifetime contributions & streak card.",
    )
    parser.add_argument(
        "--sample",
        action="store_true",
        help="Render deterministic offline sample stats without calling GitHub API.",
    )
    args = parser.parse_args(argv)

    if args.sample:
        snapshot = _build_sample_snapshot(args.username)
        streak = _build_sample_streak(args.username) if args.streak_output else None
    else:
        token = ""
        for env_key in ("GH_STATS_TOKEN", "GITHUB_TOKEN", "GH_TOKEN"):
            candidate = (os.environ.get(env_key) or "").strip()
            if candidate:
                token = candidate
                break
        if not token:
            print(
                "Error: missing GitHub token (set GH_STATS_TOKEN or GITHUB_TOKEN, or pass --sample).",
                file=sys.stderr,
            )
            return 1
        try:
            snapshot = fetch_github_stats(args.username, token)
            streak = fetch_streak_stats(args.username, token) if args.streak_output else None
        except GitHubStatsError as exc:
            print(f"Error fetching GitHub stats: {exc}", file=sys.stderr)
            return 1

    svg_text = render_stats_svg(snapshot)
    output_path: Path = args.output
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(svg_text, encoding="utf-8")

    if args.streak_output and streak is not None:
        streak_svg = render_streak_svg(streak)
        args.streak_output.parent.mkdir(parents=True, exist_ok=True)
        args.streak_output.write_text(streak_svg, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
