"""Tests for automated GitHub stats SVG generator and workflow."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import contextlib
import http.client
import io
import json
import os
import re
import tempfile
import unittest
import urllib.error
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

ALLOWED_FONT_STACKS = (
    "Georgia, 'Times New Roman', serif",
    "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif",
    "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace",
)


def _strip_svg_ns(xml_text: str) -> str:
    """Remove only the standard W3C SVG XML namespace declaration."""
    return xml_text.replace('xmlns="http://www.w3.org/2000/svg"', "")


def _collect_text(root: ET.Element) -> str:
    """Collect all visible text inside an XML tree."""
    return "\n".join(t.strip() for t in root.itertext() if t and t.strip())


def _has_bg_rect(root: ET.Element, fill: str = "#0d1117") -> bool:
    """Return True if an SVG contains a full-canvas background <rect> at origin."""
    view_box = root.attrib.get("viewBox", "").split()
    vb_w = view_box[2] if len(view_box) == 4 else None
    vb_h = view_box[3] if len(view_box) == 4 else None
    for elem in root.iter():
        if elem.tag.split("}")[-1] != "rect":
            continue
        if elem.attrib.get("fill", "").lower() != fill.lower():
            continue
        x = elem.attrib.get("x", "0")
        y = elem.attrib.get("y", "0")
        w = elem.attrib.get("width", "")
        h = elem.attrib.get("height", "")
        if x in ("0", "0px") and y in ("0", "0px") and (
            (w == "100%" and h == "100%") or (vb_w and vb_h and w == vb_w and h == vb_h)
        ):
            return True
    return False


def _assert_camo_safe_svg(testcase: unittest.TestCase, raw_svg: str) -> ET.Element:
    """Assert strict XML validity and GitHub Camo safety invariants."""
    root = ET.fromstring(raw_svg)
    testcase.assertEqual(root.tag, "{http://www.w3.org/2000/svg}svg")

    lowered = raw_svg.lower()
    testcase.assertNotIn("<script", lowered)
    testcase.assertNotIn("@import", lowered)

    without_ns = _strip_svg_ns(raw_svg).lower()
    testcase.assertNotIn("http://", without_ns)
    testcase.assertNotIn("https://", without_ns)

    for elem in root.iter():
        tag = elem.tag.split("}")[-1].lower()
        testcase.assertNotEqual(tag, "script")
        font_family = elem.attrib.get("font-family")
        if font_family is not None:
            testcase.assertIn(font_family, ALLOWED_FONT_STACKS)
        for attr_val in elem.attrib.values():
            cleaned = attr_val.replace("http://www.w3.org/2000/svg", "").lower()
            testcase.assertNotIn("http://", cleaned)
            testcase.assertNotIn("https://", cleaned)
            testcase.assertNotIn("@import", cleaned)
    return root


def _extract_sparkline_paths(root: ET.Element) -> list[str]:
    """Return stroke path `d` attributes for sparkline lines (fill='none')."""
    paths: list[str] = []
    for elem in root.iter():
        if elem.tag.split("}")[-1] != "path":
            continue
        if elem.attrib.get("fill", "").lower() == "none" and elem.attrib.get("d"):
            paths.append(elem.attrib["d"])
    return paths


class TestUpdateStatsRender(unittest.TestCase):
    """Test SVG rendering, edge cases, and XML escaping."""

    def test_render_normal_snapshot(self) -> None:
        import update_stats  # noqa: PLC0415

        snapshot = update_stats.StatsSnapshot(
            username="sushil930",
            contributions_year=1284,
            pull_requests=47,
            public_repos=24,
            total_stars=86,
            languages=[
                ("TypeScript", 45000, "#3178c6"),
                ("Python", 30000, "#3572A5"),
                ("JavaScript", 15000, "#f1e05a"),
                ("HTML", 6000, "#e34c26"),
                ("CSS", 4000, "#563d7c"),
            ],
            weekly_counts=[12, 18, 9, 25, 31, 14, 22, 42, 19, 28, 35, 29],
        )
        svg = update_stats.render_stats_svg(snapshot)
        root = _assert_camo_safe_svg(self, svg)
        self.assertEqual(root.attrib.get("viewBox"), "0 0 880 196")
        self.assertTrue(_has_bg_rect(root, "#0d1117"))

        lowered = svg.lower()
        self.assertIn("#161b22", lowered)
        self.assertIn("#30363d", lowered)
        self.assertIn("#21262d", lowered)
        self.assertIn("#4ecdc4", lowered)

        text = _collect_text(root)
        for label in (
            "OVERVIEW",
            "LANGUAGES",
            "12-WEEK RHYTHM",
            "Contributions",
            "Pull Requests",
            "Repositories",
            "Stars",
            "1,284",
            "47",
            "24",
            "86",
            "TypeScript",
            "Python",
            "JavaScript",
            "HTML",
            "CSS",
        ):
            self.assertIn(label, text)

        pct_matches = [int(m) for m in re.findall(r"(?<!\S)(\d+)%", text)]
        self.assertEqual(len(pct_matches), 5)
        self.assertEqual(sum(pct_matches), 100)

        spark_paths = _extract_sparkline_paths(root)
        self.assertTrue(spark_paths, "Expected a sparkline <path fill='none' d='...'>")
        self.assertTrue(any(d.startswith("M ") and " L " in d for d in spark_paths))

    def test_more_than_five_languages_aggregates_other_to_100_percent(self) -> None:
        import update_stats  # noqa: PLC0415

        snapshot = update_stats.StatsSnapshot(
            username="sushil930",
            contributions_year=100,
            pull_requests=10,
            public_repos=8,
            total_stars=15,
            languages=[
                ("TypeScript", 4000, "#3178c6"),
                ("Python", 2500, "#3572A5"),
                ("JavaScript", 1500, "#f1e05a"),
                ("HTML", 900, "#e34c26"),
                ("CSS", 600, "#563d7c"),
                ("Shell", 300, "#89e051"),
                ("Dockerfile", 200, "#384d54"),
            ],
            weekly_counts=[2, 4, 6, 8],
        )
        svg = update_stats.render_stats_svg(snapshot)
        root = _assert_camo_safe_svg(self, svg)
        text = _collect_text(root)
        for expected in ("TypeScript", "Python", "JavaScript", "HTML", "Other"):
            self.assertIn(expected, text)
        self.assertNotIn("Shell", text)
        pct_matches = [int(m) for m in re.findall(r"(?<!\S)(\d+)%", text)]
        self.assertEqual(len(pct_matches), 5)
        self.assertEqual(sum(pct_matches), 100)

    def test_zero_and_empty_fields(self) -> None:
        import update_stats  # noqa: PLC0415

        cases = [
            (
                "all_empty",
                update_stats.StatsSnapshot(
                    username="emptyuser",
                    contributions_year=0,
                    pull_requests=0,
                    public_repos=0,
                    total_stars=0,
                    languages=[],
                    weekly_counts=[],
                ),
            ),
            (
                "zero_bytes_and_zero_weeks",
                update_stats.StatsSnapshot(
                    username="zerouser",
                    contributions_year=0,
                    pull_requests=0,
                    public_repos=2,
                    total_stars=0,
                    languages=[("Python", 0, "#3572A5")],
                    weekly_counts=[0] * 12,
                ),
            ),
            (
                "single_week_point",
                update_stats.StatsSnapshot(
                    username="singleweek",
                    contributions_year=5,
                    pull_requests=1,
                    public_repos=1,
                    total_stars=0,
                    languages=[("Go", 500, "#00ADD8")],
                    weekly_counts=[5],
                ),
            ),
        ]

        for label, snapshot in cases:
            with self.subTest(case=label):
                svg = update_stats.render_stats_svg(snapshot)
                root = _assert_camo_safe_svg(self, svg)
                text = _collect_text(root)
                if label != "single_week_point":
                    self.assertIn("No language data", text)
                    self.assertIn("0", text)

                spark_paths = _extract_sparkline_paths(root)
                self.assertTrue(spark_paths)
                coords = re.findall(r"([0-9]+(?:\.[0-9]+)?)\s+([0-9]+(?:\.[0-9]+)?)", spark_paths[0])
                self.assertGreaterEqual(len(coords), 2)
                ys = {y for _, y in coords}
                self.assertEqual(len(ys), 1, f"Expected flat sparkline for {label}, got {spark_paths[0]}")

    def test_xml_escaping_special_chars(self) -> None:
        import update_stats  # noqa: PLC0415

        snapshot = update_stats.StatsSnapshot(
            username='dev<&>"\'1',
            contributions_year=10,
            pull_requests=2,
            public_repos=3,
            total_stars=4,
            languages=[
                ("C++ & <Experimental>", 700, "#4ecdc4"),
                ('"Quoted" <Tag>', 300, "#8b949e"),
            ],
            weekly_counts=[1, 2, 0, 3],
        )
        svg = update_stats.render_stats_svg(snapshot)
        self.assertIn("C++ &amp; &lt;Experimental&gt;", svg)
        self.assertIn("&quot;Quoted&quot; &lt;Tag&gt;", svg)
        root = _assert_camo_safe_svg(self, svg)
        text = _collect_text(root)
        self.assertIn("C++ & <Experimental>", text)
        self.assertIn('"Quoted" <Tag>', text)


class TestFetchAndCLI(unittest.TestCase):
    """Test GraphQL aggregation, error handling, CLI, and workflow contract."""

    def test_fetch_github_stats_aggregates_languages_and_stars(self) -> None:
        import update_stats  # noqa: PLC0415

        calls: list[tuple[dict, dict[str, str]]] = []
        weeks_14 = [
            {"contributionDays": [{"contributionCount": idx + 1}, {"contributionCount": 1}]}
            for idx in range(14)
        ]

        page1 = {
            "data": {
                "user": {
                    "contributionsCollection": {
                        "totalCommitContributions": 410,
                        "totalIssueContributions": 15,
                        "totalPullRequestContributions": 28,
                        "totalPullRequestReviewContributions": 9,
                        "contributionCalendar": {
                            "totalContributions": 999,
                            "weeks": weeks_14,
                        },
                    },
                    "pullRequests": {"totalCount": 31},
                    "repositories": {
                        "totalCount": 3,
                        "pageInfo": {"hasNextPage": True, "endCursor": "cursor-1"},
                        "nodes": [
                            {
                                "stargazerCount": 12,
                                "primaryLanguage": {"name": "TypeScript", "color": "#3178c6"},
                                "languages": {
                                    "edges": [
                                        {"size": 3000, "node": {"name": "TypeScript", "color": "#3178c6"}},
                                        {"size": 1000, "node": {"name": "CSS", "color": "#563d7c"}},
                                    ]
                                },
                            },
                            {
                                "stargazerCount": 5,
                                "primaryLanguage": None,
                                "languages": {"edges": []},
                            },
                        ],
                    },
                }
            }
        }
        page2 = {
            "data": {
                "user": {
                    "contributionsCollection": page1["data"]["user"]["contributionsCollection"],
                    "pullRequests": {"totalCount": 31},
                    "repositories": {
                        "totalCount": 3,
                        "pageInfo": {"hasNextPage": False, "endCursor": None},
                        "nodes": [
                            {
                                "stargazerCount": 3,
                                "primaryLanguage": {"name": "Python", "color": None},
                                "languages": {
                                    "edges": [
                                        {"size": 2000, "node": {"name": "TypeScript", "color": "#3178c6"}},
                                        {"size": 2500, "node": {"name": "Python", "color": None}},
                                    ]
                                },
                            }
                        ],
                    },
                }
            }
        }

        def fake_transport(payload: bytes, headers: dict[str, str]) -> dict:
            body = json.loads(payload.decode("utf-8"))
            calls.append((body, headers))
            if body.get("variables", {}).get("after") == "cursor-1":
                return page2
            return page1

        stats = update_stats.fetch_github_stats("sushil930", "tok-123", transport=fake_transport)
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0][1].get("Authorization"), "Bearer tok-123")
        self.assertEqual(stats.username, "sushil930")
        self.assertEqual(stats.contributions_year, 410 + 15 + 28 + 9)
        self.assertEqual(stats.pull_requests, 31)
        self.assertEqual(stats.public_repos, 3)
        self.assertEqual(stats.total_stars, 20)
        self.assertEqual(
            stats.languages,
            [
                ("TypeScript", 5000, "#3178c6"),
                ("Python", 2500, "#8b949e"),
                ("CSS", 1000, "#563d7c"),
            ],
        )
        # Last 12 weeks from weeks_14 (indices 2..13 -> counts (idx+1)+1 = 4..15)
        self.assertEqual(stats.weekly_counts, list(range(4, 16)))

    def test_api_error_fails_nonzero_without_overwriting_output(self) -> None:
        import update_stats  # noqa: PLC0415

        sentinel = "<svg><!-- sentinel --></svg>\n"

        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "stats.svg"
            out_path.write_text(sentinel, encoding="utf-8")

            # 1. Missing token in non-sample mode
            with mock.patch.dict(os.environ, {}, clear=True):
                rc = update_stats.main(["--username", "sushil930", "--output", str(out_path)])
            self.assertNotEqual(rc, 0)
            self.assertEqual(out_path.read_text(encoding="utf-8"), sentinel)

            # 2. GraphQL error payload
            class _FakeResp:
                def __init__(self, payload: bytes) -> None:
                    self._payload = payload

                def read(self) -> bytes:
                    return self._payload

                def __enter__(self) -> _FakeResp:
                    return self

                def __exit__(self, *args: object) -> None:
                    return None

            gql_err = json.dumps({"errors": [{"message": "Bad credentials"}]}).encode("utf-8")
            with mock.patch.dict(os.environ, {"GH_STATS_TOKEN": "bad-tok"}, clear=True):
                with mock.patch("urllib.request.urlopen", return_value=_FakeResp(gql_err)):
                    rc = update_stats.main(["--username", "sushil930", "--output", str(out_path)])
            self.assertNotEqual(rc, 0)
            self.assertEqual(out_path.read_text(encoding="utf-8"), sentinel)

            # 3. HTTP failure
            http_err = urllib.error.HTTPError(
                url="https://api.github.com/graphql",
                code=503,
                msg="Service Unavailable",
                hdrs=None,  # type: ignore[arg-type]
                fp=io.BytesIO(b"upstream down"),
            )
            with mock.patch.dict(os.environ, {"GITHUB_TOKEN": "tok"}, clear=True):
                with mock.patch("urllib.request.urlopen", side_effect=http_err):
                    rc = update_stats.main(["--username", "sushil930", "--output", str(out_path)])
            self.assertNotEqual(rc, 0)
            self.assertEqual(out_path.read_text(encoding="utf-8"), sentinel)

    def test_http_client_exception_wrapped_without_overwriting_output(self) -> None:
        import update_stats  # noqa: PLC0415

        def failing_transport(_payload: bytes, _headers: dict[str, str]) -> dict:
            raise http.client.IncompleteRead(b"partial")

        with self.assertRaises(update_stats.GitHubStatsError):
            update_stats.fetch_github_stats("sushil930", "tok-123", transport=failing_transport)

        sentinel = "<svg><!-- sentinel --></svg>\n"
        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "stats.svg"
            out_path.write_text(sentinel, encoding="utf-8")

            stderr_buf = io.StringIO()
            with mock.patch.dict(os.environ, {"GH_STATS_TOKEN": "tok"}, clear=True):
                with mock.patch(
                    "urllib.request.urlopen",
                    side_effect=http.client.IncompleteRead(b"partial"),
                ):
                    with contextlib.redirect_stderr(stderr_buf):
                        rc = update_stats.main(["--username", "sushil930", "--output", str(out_path)])
            self.assertNotEqual(rc, 0)
            self.assertIn("GitHub stats", stderr_buf.getvalue())
            self.assertEqual(out_path.read_text(encoding="utf-8"), sentinel)

    def test_whitespace_token_falls_back_cleanly(self) -> None:
        import update_stats  # noqa: PLC0415

        seen_auth: list[str] = []
        valid_payload = json.dumps(
            {
                "data": {
                    "user": {
                        "contributionsCollection": {
                            "totalCommitContributions": 10,
                            "totalIssueContributions": 1,
                            "totalPullRequestContributions": 2,
                            "totalPullRequestReviewContributions": 3,
                            "contributionCalendar": {"totalContributions": 16, "weeks": []},
                        },
                        "pullRequests": {"totalCount": 2},
                        "repositories": {
                            "totalCount": 1,
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [],
                        },
                    }
                }
            }
        ).encode("utf-8")

        class _FakeResp:
            def read(self) -> bytes:
                return valid_payload

            def __enter__(self) -> _FakeResp:
                return self

            def __exit__(self, *args: object) -> None:
                return None

        def fake_urlopen(req: object, timeout: int = 30) -> _FakeResp:
            del timeout
            seen_auth.append(req.get_header("Authorization"))  # type: ignore[attr-defined]
            return _FakeResp()

        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "stats.svg"

            # Whitespace-only GH_STATS_TOKEN falls back to trimmed GITHUB_TOKEN
            with mock.patch.dict(
                os.environ,
                {
                    "GH_STATS_TOKEN": "   \t\n",
                    "GITHUB_TOKEN": "  gh-fallback-token  ",
                    "GH_TOKEN": "gh-third-token",
                },
                clear=True,
            ):
                with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
                    rc = update_stats.main(["--username", "sushil930", "--output", str(out_path)])
            self.assertEqual(rc, 0)
            self.assertEqual(seen_auth[-1], "Bearer gh-fallback-token")
            _assert_camo_safe_svg(self, out_path.read_text(encoding="utf-8"))

            # Whitespace-only GH_STATS_TOKEN & GITHUB_TOKEN falls back to GH_TOKEN
            with mock.patch.dict(
                os.environ,
                {
                    "GH_STATS_TOKEN": "   ",
                    "GITHUB_TOKEN": "\n\t",
                    "GH_TOKEN": "  gh-third-token ",
                },
                clear=True,
            ):
                with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
                    rc = update_stats.main(["--username", "sushil930", "--output", str(out_path)])
            self.assertEqual(rc, 0)
            self.assertEqual(seen_auth[-1], "Bearer gh-third-token")

            # All whitespace tokens still fail cleanly without touching output
            sentinel = "<svg><!-- keep --></svg>\n"
            out_path.write_text(sentinel, encoding="utf-8")
            stderr_buf = io.StringIO()
            with mock.patch.dict(
                os.environ,
                {"GH_STATS_TOKEN": " ", "GITHUB_TOKEN": "\t", "GH_TOKEN": "\n"},
                clear=True,
            ):
                with contextlib.redirect_stderr(stderr_buf):
                    rc = update_stats.main(["--username", "sushil930", "--output", str(out_path)])
            self.assertNotEqual(rc, 0)
            self.assertEqual(out_path.read_text(encoding="utf-8"), sentinel)

    def test_cli_sample_and_workflow_contract(self) -> None:
        import update_stats  # noqa: PLC0415

        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "stats.svg"
            rc = update_stats.main(["--sample", "--output", str(out_path)])
            self.assertEqual(rc, 0)
            self.assertTrue(out_path.is_file())
            raw = out_path.read_text(encoding="utf-8")
            root = _assert_camo_safe_svg(self, raw)
            self.assertEqual(root.attrib.get("viewBox"), "0 0 880 196")
            self.assertTrue(_has_bg_rect(root, "#0d1117"))

        wf_path = REPO_ROOT / ".github" / "workflows" / "update-stats.yml"
        self.assertTrue(wf_path.is_file(), f"Missing workflow: {wf_path}")
        wf_text = wf_path.read_text(encoding="utf-8")
        for needle in (
            "0 0 * * *",
            "workflow_dispatch",
            "paths-ignore",
            "assets/stats.svg",
            "assets/streak.svg",
            "--streak-output assets/streak.svg",
            "contents: write",
            "concurrency:",
            "group: update-stats",
            "cancel-in-progress: false",
            "secrets.GH_STATS_TOKEN || github.token",
            "[skip ci]",
            'git fetch origin "$GITHUB_REF_NAME"',
            'git rebase --strategy-option=theirs "origin/$GITHUB_REF_NAME"',
            "for attempt in 1 2 3; do",
        ):
            self.assertIn(needle, wf_text)

    def test_committed_stats_svg_is_valid_and_camo_safe(self) -> None:
        stats_svg_path = REPO_ROOT / "assets" / "stats.svg"
        self.assertTrue(stats_svg_path.is_file(), f"Missing SVG: {stats_svg_path}")
        raw = stats_svg_path.read_text(encoding="utf-8")
        root = _assert_camo_safe_svg(self, raw)
        self.assertEqual(root.attrib.get("viewBox"), "0 0 880 196")
        self.assertTrue(_has_bg_rect(root, "#0d1117"))
        text = _collect_text(root)
        for label in ("OVERVIEW", "LANGUAGES", "12-WEEK RHYTHM", "Contributions", "Pull Requests", "Repositories", "Stars"):
            self.assertIn(label, text)


class TestStreakStats(unittest.TestCase):
    """Validate lifetime contribution totals, streak calculations, and streak SVG."""

    def test_compute_streak_stats_active_yesterday_and_cross_year_longest(self) -> None:
        from datetime import date
        import update_stats  # noqa: PLC0415

        days = {
            "2025-12-30": 2,
            "2025-12-31": 4,
            "2026-01-01": 1,
            "2026-01-02": 3,
            "2026-01-03": 2,
            "2026-06-08": 5,
            "2026-06-09": 1,
            "2026-06-10": 0,
        }
        stats = update_stats.compute_streak_stats(
            days,
            created_at="2023-04-22T10:15:00Z",
            today=date(2026, 6, 10),
            username="sushil930",
        )
        self.assertEqual(stats.total_contributions, 18)
        self.assertEqual(stats.started_label, "22 Apr 2023 - Present")
        self.assertEqual(stats.current_streak, 2)
        self.assertEqual(stats.current_range, "8 Jun - 9 Jun")
        self.assertEqual(stats.longest_streak, 5)
        self.assertEqual(stats.longest_range, "30 Dec 2025 - 3 Jan 2026")

    def test_compute_streak_stats_zero_and_broken_streak(self) -> None:
        from datetime import date
        import update_stats  # noqa: PLC0415

        empty = update_stats.compute_streak_stats({}, "2024-01-10T00:00:00Z", today=date(2026, 1, 1))
        self.assertEqual(empty.total_contributions, 0)
        self.assertEqual(empty.current_streak, 0)
        self.assertEqual(empty.longest_streak, 0)
        self.assertEqual(empty.current_range, "No active streak")

        broken = update_stats.compute_streak_stats(
            {"2025-12-28": 3, "2025-12-29": 2},
            "2024-01-10T00:00:00Z",
            today=date(2026, 1, 1),
        )
        self.assertEqual(broken.current_streak, 0)
        self.assertEqual(broken.longest_streak, 2)
        self.assertEqual(broken.longest_range, "28 Dec 2025 - 29 Dec 2025")

    def test_fetch_streak_stats_batches_years(self) -> None:
        from datetime import date
        import update_stats  # noqa: PLC0415

        calls = []

        def fake_transport(payload: bytes, headers: dict[str, str]) -> dict:
            del headers
            body = json.loads(payload.decode("utf-8"))
            calls.append(body["query"])
            if "contributionYears" in body["query"]:
                return {
                    "data": {
                        "user": {
                            "createdAt": "2024-03-01T00:00:00Z",
                            "contributionsCollection": {"contributionYears": [2024, 2025]},
                        }
                    }
                }
            return {
                "data": {
                    "user": {
                        "y2024": {
                            "contributionCalendar": {
                                "weeks": [
                                    {"contributionDays": [{"date": "2024-12-31", "contributionCount": 3}]}
                                ]
                            }
                        },
                        "y2025": {
                            "contributionCalendar": {
                                "weeks": [
                                    {
                                        "contributionDays": [
                                            {"date": "2025-01-01", "contributionCount": 4},
                                            {"date": "2025-01-02", "contributionCount": 2},
                                        ]
                                    }
                                ]
                            }
                        },
                    }
                }
            }

        res = update_stats.fetch_streak_stats(
            "sushil930",
            "test-token",
            transport=fake_transport,
            today=date(2025, 1, 2),
        )
        self.assertEqual(len(calls), 2)
        self.assertEqual(res.total_contributions, 9)
        self.assertEqual(res.current_streak, 3)
        self.assertEqual(res.longest_streak, 3)
        self.assertEqual(res.started_label, "1 Mar 2024 - Present")

    def test_render_streak_svg_and_cli_flag(self) -> None:
        import update_stats  # noqa: PLC0415

        with tempfile.TemporaryDirectory() as tmpdir:
            stats_out = Path(tmpdir) / "stats.svg"
            streak_out = Path(tmpdir) / "streak.svg"
            rc = update_stats.main(
                ["--sample", "--output", str(stats_out), "--streak-output", str(streak_out)]
            )
            self.assertEqual(rc, 0)
            self.assertTrue(streak_out.is_file())
            raw = streak_out.read_text(encoding="utf-8")
            root = _assert_camo_safe_svg(self, raw)
            self.assertEqual(root.attrib.get("viewBox"), "0 0 880 184")
            self.assertTrue(_has_bg_rect(root, "#0d1117"))
            text = _collect_text(root)
            for expected in ("Total Contributions", "Current Streak", "Longest Streak"):
                self.assertIn(expected, text)

    def test_committed_streak_svg_is_valid_and_camo_safe(self) -> None:
        streak_svg_path = REPO_ROOT / "assets" / "streak.svg"
        self.assertTrue(streak_svg_path.is_file(), f"Missing SVG: {streak_svg_path}")
        raw = streak_svg_path.read_text(encoding="utf-8")
        root = _assert_camo_safe_svg(self, raw)
        self.assertEqual(root.attrib.get("viewBox"), "0 0 880 184")
        self.assertTrue(_has_bg_rect(root, "#0d1117"))
        text = _collect_text(root)
        for label in ("Total Contributions", "Current Streak", "Longest Streak"):
            self.assertIn(label, text)


if __name__ == "__main__":
    unittest.main()
