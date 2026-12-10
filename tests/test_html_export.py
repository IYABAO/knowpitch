#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""`knowpitch html` 的端到端验收测试（标准库 unittest，零第三方依赖）。"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "knowpitch_cli.py"
EXAMPLES = ROOT / "examples"
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def run_cli(args):
    return subprocess.run(
        [sys.executable, str(CLI), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )


class TestHtmlExport(unittest.TestCase):
    def test_example_creates_self_contained_handout(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "handout.html"
            proc = run_cli(["html", str(EXAMPLES / "machine_learning.json"), str(out)])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(out.is_file())
            page = out.read_text(encoding="utf-8")
            self.assertTrue(page.lstrip().startswith("<!DOCTYPE html>"))
            self.assertIn('<meta charset="utf-8">', page)
            self.assertIn("机器学习", page)
            self.assertIn("<svg", page)
            self.assertIn("主教练", page)
            self.assertIn("首发阵容", page)
            self.assertIn("梯度下降", page)
            self.assertIn("替补席", page)
            self.assertIn("学习路径", page)
            self.assertNotIn("<link", page.lower())
            self.assertNotIn("<script src", page.lower())
            self.assertNotIn("src=", page.lower())

    def test_custom_title_is_escaped_and_visible(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "handout.html"
            proc = run_cli([
                "html",
                str(EXAMPLES / "inflation.json"),
                str(out),
                "--title",
                "讲义 <A&B>",
            ])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            page = out.read_text(encoding="utf-8")
            self.assertIn("讲义 &lt;A&amp;B&gt;", page)
            self.assertNotIn("<A&B>", page)

    def test_user_content_is_html_escaped(self):
        team = {
            "topic": "<script>alert(1)</script>",
            "formation": "4-3-3",
            "coach": {"name": "<b>核心</b>", "desc": "desc"},
            "players": [
                {"pos": "GK", "name": "<img src=x onerror=alert(2)>", "desc": ""},
            ],
            "bench": [],
        }
        with tempfile.TemporaryDirectory() as tmp:
            inp = Path(tmp) / "team.json"
            out = Path(tmp) / "handout.html"
            inp.write_text(json.dumps(team, ensure_ascii=False), encoding="utf-8")
            proc = run_cli(["html", str(inp), str(out)])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            page = out.read_text(encoding="utf-8")
            self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", page)
            self.assertNotIn("<script>alert(1)</script>", page)
            self.assertNotIn("<img src=x", page)
            self.assertIn("&lt;img src=x onerror=alert(2)&gt;", page)

    def test_broken_json_returns_2_without_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            inp = FIXTURES / "broken.json"
            out = Path(tmp) / "handout.html"
            proc = run_cli(["html", str(inp), str(out)])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("JSON", proc.stderr)
            self.assertFalse(out.exists())

    def test_missing_input_returns_2_without_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "handout.html"
            proc = run_cli(["html", str(Path(tmp) / "missing.json"), str(out)])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("找不到", proc.stderr)
            self.assertFalse(out.exists())

    def test_strict_warning_returns_3_but_still_writes_html(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "handout.html"
            proc = run_cli([
                "html",
                str(FIXTURES / "overflow_cb.json"),
                str(out),
                "--strict",
            ])
            self.assertEqual(proc.returncode, 3, proc.stdout)
            self.assertTrue(out.is_file())
            self.assertIn("中后卫丙超额", out.read_text(encoding="utf-8"))

    def test_b_team_is_rendered_in_handout(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "handout.html"
            proc = run_cli(["html", str(FIXTURES / "b_team_flow.json"), str(out)])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            page = out.read_text(encoding="utf-8")
            self.assertIn("B 队", page)
            self.assertIn("B队", page)
            self.assertIn("<svg", page)


if __name__ == "__main__":
    unittest.main(verbosity=2)
