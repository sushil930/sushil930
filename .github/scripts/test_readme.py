"""Tests for storyboard README.md structure, links, asset paths, and embed hygiene."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parent.parent
README_PATH = REPO_ROOT / "README.md"

FORBIDDEN_EMBEDS = (
    "<video",
    ".webm",
    "shields.io",
    "skillicons.dev",
    "github-readme-stats",
    "github-readme-streak-stats",
    "github-readme-activity-graph",
    "readme-typing-svg",
    "komarev",
    "andromeda_ascii_16x9_animated.svg",
)

SINGLE_COLUMN_ASSETS = (
    "assets/banner.webp",
    "assets/masthead.svg",
    "assets/rule-projects.svg",
    "assets/rule-stack.svg",
    "assets/stack.svg",
    "assets/rule-stats.svg",
    "assets/stats.svg",
    "assets/streak.svg",
)

ORDERED_SECTION_ASSETS = (
    "assets/banner.webp",
    "assets/masthead.svg",
    "assets/rule-projects.svg",
    "assets/projects/ai-career-forge.png",
    "assets/projects/ggv-pyq-hub.png",
    "assets/projects/ai-document-risk-classifier.png",
    "assets/projects/susi.png",
    "assets/projects/neural-network-simulator.webp",
    "assets/rule-stack.svg",
    "assets/stack.svg",
    "assets/rule-stats.svg",
    "assets/stats.svg",
    "assets/streak.svg",
)

CONFIRMED_MASTHEAD_LINKS = (
    "https://sushil930.github.io",
    "https://www.linkedin.com/in/devsushil/",
    "mailto:sushilpatel5113@gmail.com",
    "https://github.com/sushil930?tab=repositories",
)

PROJECTS = (
    {
        "num": "01",
        "title": "AI-Career-Forge",
        "url": "https://github.com/sushil930/AI-Career-Forge",
        "stack": "React · TypeScript · Express · Firebase · Google Generative AI",
        "image": "assets/projects/ai-career-forge.png",
    },
    {
        "num": "02",
        "title": "GGV PYQ Hub",
        "url": "https://github.com/sushil930/ggv-pyq-hub",
        "stack": "TypeScript · JavaScript · CSS",
        "image": "assets/projects/ggv-pyq-hub.png",
    },
    {
        "num": "03",
        "title": "DocuGuard AI",
        "url": "https://github.com/sushil930/AI_Document_Risk_Classifier",
        "stack": "Python · FastAPI · TypeScript · Docker · LLM",
        "image": "assets/projects/ai-document-risk-classifier.png",
    },
    {
        "num": "04",
        "title": "Susi",
        "url": "https://github.com/sushil930/susi",
        "stack": "Rust · GTK4 · libmpv",
        "image": "assets/projects/susi.png",
    },
    {
        "num": "05",
        "title": "Neural Network Simulator",
        "url": "https://github.com/sushil930/Neural-Network-simulators",
        "stack": "React · TypeScript · Vite · Tailwind CSS",
        "image": "assets/projects/neural-network-simulator.webp",
    },
)

ALLOWED_LINK_URLS = frozenset(CONFIRMED_MASTHEAD_LINKS) | frozenset(
    p["url"] for p in PROJECTS
)

VOID_TAGS = frozenset({"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"})


def _normalize_rel_path(raw: str) -> str:
    """Normalize a relative asset path by stripping leading './'."""
    cleaned = raw.strip()
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    return cleaned


class _ReadmeHTMLInspector(HTMLParser):
    """Inspect HTML tags, links, images, and table structure inside README.md."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tag_stack: list[str] = []
        self.unmatched_ends: list[str] = []
        self.img_records: list[tuple[str, int, str | None]] = []
        self.source_srcsets: list[str] = []
        self.href_links: list[str] = []
        self.tables: list[list[list[dict[str, object]]]] = []
        self._table_stack: list[list[list[dict[str, object]]]] = []
        self._current_row: list[dict[str, object]] | None = None
        self._current_cell: dict[str, object] | None = None
        self._anchor_href_stack: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        self._handle_element_open(t, attr_map, self_closing=t in VOID_TAGS)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        self._handle_element_open(t, attr_map, self_closing=True)

    def _handle_element_open(
        self, tag: str, attrs: dict[str, str], *, self_closing: bool
    ) -> None:
        if not self_closing:
            self.tag_stack.append(tag)

        if tag == "a" and "href" in attrs:
            href = attrs["href"]
            self.href_links.append(href)
            if not self_closing:
                self._anchor_href_stack.append(href)
        elif tag == "source" and "srcset" in attrs:
            self.source_srcsets.append(attrs["srcset"])
        elif tag == "img":
            src = attrs.get("src", "")
            table_depth = len(self._table_stack)
            parent_href = self._anchor_href_stack[-1] if self._anchor_href_stack else None
            self.img_records.append((src, table_depth, parent_href))
            if self._current_cell is not None:
                imgs = self._current_cell["imgs"]
                assert isinstance(imgs, list)
                imgs.append(src)
        elif tag == "table" and not self_closing:
            rows: list[list[dict[str, object]]] = []
            self._table_stack.append(rows)
            self.tables.append(rows)
        elif tag == "tr" and self._table_stack:
            self._current_row = []
            self._table_stack[-1].append(self._current_row)
        elif tag == "td" and self._current_row is not None:
            cell: dict[str, object] = {
                "width": attrs.get("width", ""),
                "valign": attrs.get("valign", ""),
                "imgs": [],
                "text": [],
            }
            self._current_row.append(cell)
            self._current_cell = cell

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in VOID_TAGS:
            return
        if self.tag_stack and self.tag_stack[-1] == t:
            self.tag_stack.pop()
        else:
            self.unmatched_ends.append(t)

        if t == "a" and self._anchor_href_stack:
            self._anchor_href_stack.pop()
        elif t == "td":
            self._current_cell = None
        elif t == "tr":
            self._current_row = None
        elif t == "table" and self._table_stack:
            self._table_stack.pop()

    def handle_data(self, data: str) -> None:
        if self._current_cell is not None:
            text_parts = self._current_cell["text"]
            assert isinstance(text_parts, list)
            text_parts.append(data)


def _extract_markdown_images(text: str) -> list[str]:
    return re.findall(r"!\[[^\]]*\]\(([^)\s]+)(?:\s+[\"'][^\"']*[\"'])?\)", text)


def _extract_markdown_links(text: str) -> list[str]:
    # Exclude image embeds ![...](...)
    return re.findall(r"(?<!!)\[[^\]]+\]\(([^)\s]+)\)", text)


class TestReadme(unittest.TestCase):
    """Validate storyboard README.md assembly, links, paths, and layout structure."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.content = README_PATH.read_text(encoding="utf-8")
        cls.inspector = _ReadmeHTMLInspector()
        cls.inspector.feed(cls.content)
        cls.inspector.close()

    def test_no_forbidden_embeds(self) -> None:
        lowered = self.content.lower()
        for token in FORBIDDEN_EMBEDS:
            with self.subTest(token=token):
                self.assertNotIn(token, lowered, f"Forbidden embed token found: {token}")

    def test_all_required_assets_referenced_and_all_paths_exist(self) -> None:
        html_srcs = [src for src, _, _ in self.inspector.img_records]
        md_imgs = _extract_markdown_images(self.content)
        all_imgs = html_srcs + md_imgs
        self.assertGreaterEqual(len(all_imgs), len(ORDERED_SECTION_ASSETS))

        normalized_imgs = {_normalize_rel_path(src) for src in all_imgs}
        for required in ORDERED_SECTION_ASSETS:
            with self.subTest(required=required):
                self.assertIn(
                    required,
                    normalized_imgs,
                    f"Missing required asset reference: {required}",
                )

        repo_resolved = REPO_ROOT.resolve()
        for raw_src in all_imgs + self.inspector.source_srcsets:
            with self.subTest(src=raw_src):
                lower = raw_src.lower()
                self.assertFalse(
                    lower.startswith(("http://", "https://", "//")),
                    f"External image embed not allowed: {raw_src}",
                )
                rel = _normalize_rel_path(raw_src)
                target = (REPO_ROOT / rel).resolve()
                self.assertTrue(
                    target == repo_resolved or repo_resolved in target.parents,
                    f"Image path escapes repository root: {raw_src}",
                )
                self.assertTrue(target.is_file(), f"Referenced image missing on disk: {raw_src}")

    def test_exact_section_order(self) -> None:
        norm_content = self.content.replace("./assets/", "assets/")
        positions: list[tuple[str, int]] = []
        for asset in ORDERED_SECTION_ASSETS:
            idx = norm_content.find(asset)
            self.assertNotEqual(idx, -1, f"Asset not found in README.md: {asset}")
            positions.append((asset, idx))

        for (prev_asset, prev_idx), (curr_asset, curr_idx) in zip(positions, positions[1:]):
            self.assertLess(
                prev_idx,
                curr_idx,
                f"Expected {prev_asset} before {curr_asset}",
            )

    def test_confirmed_masthead_links_and_allowlist(self) -> None:
        all_links = set(self.inspector.href_links) | set(_extract_markdown_links(self.content))
        for url in CONFIRMED_MASTHEAD_LINKS:
            with self.subTest(url=url):
                self.assertIn(url, all_links, f"Missing confirmed link: {url}")

        for url in all_links:
            with self.subTest(checked_url=url):
                self.assertIn(
                    url,
                    ALLOWED_LINK_URLS,
                    f"Unconfirmed or unexpected link in README.md: {url}",
                )

        self.assertRegex(
            self.content,
            r'href="https://github\.com/sushil930\?tab=repositories"[^>]*>Browse all repositories',
        )

    def test_all_five_projects_have_click_wrapped_images_and_metadata(self) -> None:
        img_to_href = {
            _normalize_rel_path(src): href
            for src, _, href in self.inspector.img_records
        }
        for project in PROJECTS:
            with self.subTest(project=project["title"]):
                self.assertEqual(
                    img_to_href.get(project["image"]),
                    project["url"],
                    f"Image {project['image']} must be wrapped in <a href=\"{project['url']}\">",
                )
                self.assertIn(project["num"], self.content)
                self.assertIn(project["title"], self.content)
                self.assertIn(project["stack"], self.content)

    def test_html_balance_single_column_isolation_and_2x2_grid(self) -> None:
        self.assertEqual(
            self.inspector.tag_stack,
            [],
            f"Unclosed HTML tags: {self.inspector.tag_stack}",
        )
        self.assertEqual(
            self.inspector.unmatched_ends,
            [],
            f"Unexpected closing HTML tags: {self.inspector.unmatched_ends}",
        )

        # Single-column sections must never live inside <table>
        for src, table_depth, _ in self.inspector.img_records:
            norm = _normalize_rel_path(src)
            if norm in SINGLE_COLUMN_ASSETS:
                self.assertEqual(
                    table_depth,
                    0,
                    f"Single-column asset {norm} must remain outside <table>",
                )

        # Find the 2x2 project grid table containing PROJECTS[1]..PROJECTS[4]
        grid_projects = PROJECTS[1:]
        grid_tables = [
            tbl
            for tbl in self.inspector.tables
            if any(
                _normalize_rel_path(str(img)) == grid_projects[0]["image"]
                for row in tbl
                for cell in row
                for img in cell["imgs"]  # type: ignore[attr-defined]
            )
        ]
        self.assertEqual(len(grid_tables), 1, "Expected exactly one 2x2 project <table>")
        grid = grid_tables[0]
        self.assertEqual(len(grid), 2, "2x2 project grid must have exactly 2 rows")
        for row_idx, row in enumerate(grid):
            self.assertEqual(len(row), 2, f"Row {row_idx} must have exactly 2 cells")
            for col_idx, cell in enumerate(row):
                self.assertEqual(cell["width"], "50%", f"Cell ({row_idx},{col_idx}) missing width=\"50%\"")
                self.assertEqual(cell["valign"], "top", f"Cell ({row_idx},{col_idx}) missing valign=\"top\"")

        expected_grid = [
            [grid_projects[0]["image"], grid_projects[1]["image"]],
            [grid_projects[2]["image"], grid_projects[3]["image"]],
        ]
        actual_grid = [
            [_normalize_rel_path(str(cell["imgs"][0])) for cell in row]  # type: ignore[index]
            for row in grid
        ]
        self.assertEqual(actual_grid, expected_grid)

        # Verify each 2x2 cell pairs the right image with its matching metadata
        flat_cells = [cell for row in grid for cell in row]
        for project, cell in zip(grid_projects, flat_cells):
            cell_text = "".join(cell["text"])  # type: ignore[arg-type]
            self.assertIn(project["num"], cell_text)
            self.assertIn(project["title"], cell_text)
            self.assertIn(project["stack"], cell_text)

        # CommonMark type-6 HTML blocks must not contain blank lines inside <table> or <p>
        for block in re.findall(r"<table\b.*?</table>", self.content, flags=re.DOTALL | re.IGNORECASE):
            self.assertNotRegex(block, r"\n\s*\n", "Blank line inside <table> breaks CommonMark rendering")


if __name__ == "__main__":
    unittest.main()
