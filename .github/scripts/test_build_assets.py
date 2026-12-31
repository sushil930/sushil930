"""Tests for editorial SVG assets, 16:10 project placeholders, and build_assets.py."""

from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


SVG_FILES = [
    REPO_ROOT / "assets" / "masthead.svg",
    REPO_ROOT / "assets" / "rule-projects.svg",
    REPO_ROOT / "assets" / "rule-stack.svg",
    REPO_ROOT / "assets" / "rule-stats.svg",
    REPO_ROOT / "assets" / "stack.svg",
]

PROJECT_MEDIA_SPECS = [
    ("ai-career-forge.png", "PNG"),
    ("ggv-pyq-hub.png", "PNG"),
    ("ai-document-risk-classifier.png", "PNG"),
    ("susi.png", "PNG"),
    ("neural-network-simulator.webp", "WEBP"),
]

EXPECTED_STACK_ROWS = {
    "FRONTEND": "HTML · CSS · JavaScript · TypeScript · React · Next.js · Tailwind CSS · Vite",
    "BACKEND & DATA": "Node.js · Express · Python · Django · PostgreSQL · MySQL · Firebase · Supabase",
    "DATA SCIENCE & AI": "Pandas · NumPy · scikit-learn · Jupyter · Streamlit · Google Generative AI",
    "TOOLS": "Git · GitHub · Vercel · Figma · VS Code",
}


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
    """Return True if an SVG contains a full-canvas background <rect> with given fill."""
    view_box = root.attrib.get("viewBox", "").split()
    vb_w = view_box[2] if len(view_box) == 4 else None
    vb_h = view_box[3] if len(view_box) == 4 else None
    for elem in root.iter():
        tag = elem.tag.split("}")[-1]
        if tag != "rect":
            continue
        if elem.attrib.get("fill", "").lower() != fill.lower():
            continue
        w = elem.attrib.get("width", "")
        h = elem.attrib.get("height", "")
        if (w == "100%" and h == "100%") or (vb_w and vb_h and w == vb_w and h == vb_h):
            return True
    return False


class TestCommittedAssets(unittest.TestCase):
    """Validate all generated Task 2 static assets on disk (read-only)."""

    def test_svgs_exist_parse_and_are_camo_safe(self) -> None:
        for path in SVG_FILES:
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), f"Missing SVG: {path}")
                raw = path.read_text(encoding="utf-8")
                root = ET.fromstring(raw)
                self.assertTrue(root.tag.endswith("svg"))

                lowered = raw.lower()
                self.assertNotIn("<script", lowered)
                self.assertNotIn("@import", lowered)

                without_ns = _strip_svg_ns(raw).lower()
                self.assertNotIn("http://", without_ns)
                self.assertNotIn("https://", without_ns)

                for elem in root.iter():
                    tag = elem.tag.split("}")[-1].lower()
                    self.assertNotEqual(tag, "script")
                    font_family = elem.attrib.get("font-family")
                    if font_family is not None:
                        self.assertIn(font_family, ALLOWED_FONT_STACKS)
                    for attr_val in elem.attrib.values():
                        cleaned = attr_val.replace("http://www.w3.org/2000/svg", "").lower()
                        self.assertNotIn("http://", cleaned)
                        self.assertNotIn("https://", cleaned)
                        self.assertNotIn("@import", cleaned)

    def test_masthead_svg_surface_and_copy(self) -> None:
        path = REPO_ROOT / "assets" / "masthead.svg"
        self.assertTrue(path.is_file(), f"Missing SVG: {path}")
        root = ET.fromstring(path.read_text(encoding="utf-8"))
        self.assertEqual(root.attrib.get("viewBox"), "0 0 880 116")
        self.assertTrue(_has_bg_rect(root, "#0d1117"), "masthead.svg must paint #0d1117 background rect")
        text = _collect_text(root)
        self.assertIn("Sushil Patel", text)
        self.assertIn("FRONTEND-FOCUSED FULL-STACK DEVELOPER", text)

    def test_stack_svg_surface_dimensions_and_exact_copy(self) -> None:
        path = REPO_ROOT / "assets" / "stack.svg"
        self.assertTrue(path.is_file(), f"Missing SVG: {path}")
        root = ET.fromstring(path.read_text(encoding="utf-8"))
        vb = (root.attrib.get("viewBox") or "").split()
        self.assertEqual(len(vb), 4)
        self.assertEqual(vb[:3], ["0", "0", "880"])
        self.assertTrue(_has_bg_rect(root, "#0d1117"), "stack.svg must paint #0d1117 background rect")
        text = _collect_text(root)
        for category, items in EXPECTED_STACK_ROWS.items():
            self.assertIn(category, text)
            for item in items.split("·"):
                self.assertIn(item.strip(), text)

    def test_rule_svgs_indices_labels_and_ornament(self) -> None:
        expected = [
            ("rule-projects.svg", "01", "HIGHLIGHTED PROJECTS"),
            ("rule-stack.svg", "02", "STACK"),
            ("rule-stats.svg", "03", "GITHUB STATS"),
        ]
        for filename, index, label in expected:
            with self.subTest(filename=filename):
                path = REPO_ROOT / "assets" / filename
                self.assertTrue(path.is_file(), f"Missing SVG: {path}")
                raw = path.read_text(encoding="utf-8")
                root = ET.fromstring(raw)
                self.assertEqual(root.attrib.get("viewBox"), "0 0 880 42")
                text = _collect_text(root)
                self.assertIn(index, text)
                self.assertIn(label, text)
                self.assertIn("✦", text)
                self.assertRegex(raw.lower(), r'fill="#0d1117"')

    def test_project_thumbnails_exist_and_decode(self) -> None:
        for filename, expected_format in PROJECT_MEDIA_SPECS:
            with self.subTest(filename=filename):
                path = REPO_ROOT / "assets" / "projects" / filename
                self.assertTrue(path.is_file(), f"Missing project thumbnail: {path}")
                with Image.open(path) as im:
                    self.assertEqual(im.format, expected_format)
                    width, height = im.size
                    self.assertGreater(width, 0)
                    self.assertGreater(height, 0)
                    if expected_format == "WEBP":
                        self.assertTrue(getattr(im, "is_animated", False))


class TestBuildAssetsModule(unittest.TestCase):
    """Test generator functions in isolation without mutating repo assets/."""

    def test_module_renders_and_writes_to_temp_dir(self) -> None:
        import build_assets  # noqa: PLC0415

        masthead = build_assets.render_masthead_svg()
        ET.fromstring(masthead)
        self.assertIn("Sushil Patel", masthead)
        self.assertEqual(masthead, (REPO_ROOT / "assets" / "masthead.svg").read_text(encoding="utf-8"))

        rule = build_assets.render_rule_svg("01", "HIGHLIGHTED PROJECTS")
        ET.fromstring(rule)
        self.assertIn("01", rule)
        self.assertIn("HIGHLIGHTED PROJECTS", rule)
        self.assertIn("✦", rule)
        self.assertEqual(rule, (REPO_ROOT / "assets" / "rule-projects.svg").read_text(encoding="utf-8"))

        escaped_rule = build_assets.render_rule_svg("04", "A & <B>")
        escaped_root = ET.fromstring(escaped_rule)
        self.assertIn("A & <B>", _collect_text(escaped_root))

        stack = build_assets.render_stack_svg()
        ET.fromstring(stack)
        self.assertIn("BACKEND &amp; DATA", stack)
        self.assertEqual(stack, (REPO_ROOT / "assets" / "stack.svg").read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = Path(tmpdir)
            out_png = tmp_root / "frame-test.png"
            build_assets.generate_placeholder_png(
                str(out_png),
                (800, 500),
                "FRAME 99",
                "Test & Title",
                "Python · Pillow",
            )
            self.assertTrue(out_png.is_file())
            with Image.open(out_png) as im:
                self.assertEqual(im.size, (800, 500))

            exit_code = build_assets.main(["--output-dir", str(tmp_root)])
            self.assertEqual(exit_code, 0)
            self.assertTrue((tmp_root / "masthead.svg").is_file())
            self.assertTrue((tmp_root / "rule-projects.svg").is_file())
            self.assertTrue((tmp_root / "rule-stack.svg").is_file())
            self.assertTrue((tmp_root / "rule-stats.svg").is_file())
            self.assertTrue((tmp_root / "stack.svg").is_file())
            self.assertTrue((tmp_root / "projects" / "frame-01-lead.png").is_file())


if __name__ == "__main__":
    unittest.main()
