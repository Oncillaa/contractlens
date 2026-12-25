import base64
import hashlib
from html.parser import HTMLParser
from pathlib import Path
import re
import subprocess
import sys
import unittest

from contractlens.html_report import render_html

ROOT = Path(__file__).resolve().parents[1]
ARGS = ["examples/catalog-v1.json","examples/catalog-v2.json"]
LEVELS = ("breaking","review","info")


class ReportParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.levels = []
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        attrs = dict(attrs)
        if "finding" in attrs.get("class", "").split():
            self.levels.append(attrs.get("data-level"))


class HTMLReport(unittest.TestCase):
    def command(self, *args):
        return subprocess.run([sys.executable, "-m", "contractlens", *ARGS, *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")

    def test_cli_counts_example_and_exit_gates(self):
        default = self.command("--format", "html")
        self.assertEqual(default.returncode, 1)
        report = self.command("--format", "html", "--fail-on", "never")
        self.assertEqual(report.returncode, 0)
        self.assertEqual(default.stdout, report.stdout)
        self.assertEqual(report.stdout, (ROOT / "examples/report.html").read_text(encoding="utf-8"))
        p = ReportParser()
        p.feed(report.stdout)
        self.assertEqual(p.levels, ["breaking","breaking","review"])
        self.assertIn("Offline", report.stdout)
        self.assertEqual(p.tags.count("script"), 1)

    def test_hostile_report_values_are_only_escaped_text(self):
        payload = '<img src="https://invalid.example/" onerror="alert(1)">\u001b[0m\u202e'
        finding = {"level":"review", "rule":payload, "message":payload, "operation":payload, "location":payload}
        counts = {level: int(level == "review") for level in LEVELS}
        html = render_html({"summary":counts, "findings":[finding]})
        p = ReportParser()
        p.feed(html)
        self.assertEqual(p.levels, ["review"])
        self.assertNotIn("img", p.tags)
        self.assertNotIn(payload, html)
        self.assertNotIn("\u001b", html)
        self.assertNotIn("\u202e", html)
        self.assertIn('&lt;img src=&quot;https://invalid.example/', html)
        self.assertIn("default-src 'none'", html)
        script = re.search(r'<script>(.*?)</script>', html, re.S).group(1)
        digest = base64.b64encode(hashlib.sha256(script.encode("utf-8")).digest()).decode("ascii")
        self.assertIn("script-src 'sha256-" + digest + "'", html)
        html.encode("ascii")

    def test_empty_report_uses_neutral_copy(self):
        html = render_html({"summary":{level:0 for level in LEVELS}, "findings":[]})
        self.assertIn("0 of 0 findings", html)
        self.assertIn("not a compatibility guarantee", html)


if __name__ == "__main__":
    unittest.main()
