"""Synthetic offline HTML output fixtures, no browser/network dependencies."""
from html.parser import HTMLParser
import subprocess
import sys
import unittest

from evidence_flow import MAX_BYTES
from readable_flow import lower_readable
from evidence_flow import check_flow
from readable_page import MAX_HTML_BYTES, render_readable_html

DEMO = (b"source record is Reported\nsource missing is Unavailable\n"
        b"link idea from record\njoin page from idea and missing\nshow page\n")


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.ids = []
        self.hrefs = []
        self.attrs = []
        self.words = []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        for key, value in attrs:
            self.attrs.append((key, value))
            if key == "id":
                self.ids.append(value)
            if key == "href":
                self.hrefs.append(value)

    def handle_data(self, data):
        self.words.append(data)


class ReadablePageTests(unittest.TestCase):
    def parse(self, raw):
        status, page = render_readable_html(raw)
        self.assertLessEqual(len(page), MAX_HTML_BYTES)
        parsed = PageParser()
        parsed.feed(page.decode("utf-8"))
        return status, page, parsed

    def test_checked_graph_and_actual_checker_parity(self):
        status, page, parsed = self.parse(DEMO)
        checked = check_flow(lower_readable(DEMO))
        self.assertEqual(status, checked["status"])
        self.assertIn(checked["ir_sha256"].encode(), page)
        for name in ("record", "missing", "idea", "page"):
            self.assertIn("node-" + name, parsed.ids)
        for label in checked["outputs"][0]["source_labels"]:
            self.assertIn(f"{label} (declared)".encode(), page)
        self.assertIn(b"Contains Unavailable: yes", page)
        self.assertIn(b"Missing evidence remains visible", page)
        self.assertIn(b"not production readiness or truth", page)

    def test_local_accessible_markup(self):
        _, page, parsed = self.parse(DEMO)
        self.assertEqual(len(parsed.ids), len(set(parsed.ids)))
        self.assertTrue(parsed.hrefs)
        for href in parsed.hrefs:
            self.assertTrue(href.startswith("#"))
            self.assertIn(href[1:], parsed.ids)
        for tag in ("main", "h1", "h2", "h3", "ol", "ul", "article", "svg"):
            self.assertIn(tag, parsed.tags)
        self.assertIn(("lang", "en"), parsed.attrs)
        self.assertIn(("aria-hidden", "true"), parsed.attrs)
        for label in (b"Measurement verified:", b"Proof verified:", b"Production authority:"):
            self.assertIn(label + b" <strong>false</strong>", page)
        for tag in ("script", "iframe", "img", "object", "embed", "form", "link"):
            self.assertNotIn(tag, parsed.tags)
        for key, val in parsed.attrs:
            self.assertNotIn(key, ("src", "action", "srcset"))
            self.assertFalse(key.startswith("on"))
        self.assertIn(b"default-src 'none'", page)

    def test_show_without_unavailable_is_not_verification(self):
        _, page, _ = self.parse(b"source a is Measured\nshow a\n")
        self.assertIn(b"Contains Unavailable: no. This is not verification.", page)
        self.assertIn(b"Measured (declared)", page)
        self.assertIn(b"Measurement verified: <strong>false</strong>", page)

    def test_plain_hold_does_not_echo_invalid_input(self):
        cases = [
            (b"source private_record is Reported\n<script>secret_value</script>",
             b"INVALID_STATEMENT"),
            (b"source private_record is Reported\nshow private_future", b"UNRESOLVED_OUTPUT"),
            (b"\xff", b"INVALID_ENCODING"),
            (b"x" * (MAX_BYTES + 1), b"INVALID_DOCUMENT_SIZE"),
        ]
        for raw, reason in cases:
            with self.subTest(reason=reason):
                status, page, parsed = self.parse(raw)
                self.assertEqual(status, "HOLD")
                self.assertIn(b"<h2>HOLD</h2>", page)
                self.assertIn(reason, page)
                self.assertNotIn(b"private_", page)
                self.assertNotIn(b"secret_value", page)
                self.assertNotIn("script", parsed.tags)
                self.assertNotIn("graph", parsed.ids)
                self.assertEqual(parsed.hrefs, [])

    def test_deterministic_render(self):
        self.assertEqual(render_readable_html(DEMO), render_readable_html(DEMO))
        variant = b"\r\n" + DEMO.replace(b"\n", b" \r\n")
        self.assertEqual(render_readable_html(DEMO), render_readable_html(variant))

    def test_cardinality_render_bound(self):
        lines = [f"source s{i} is Reported" for i in range(128)]
        lines += [f"link n{i} from s{i % 128}" for i in range(256)]
        lines += [f"show n{i}" for i in range(128)]
        status, page, parsed = self.parse("\n".join(lines).encode())
        self.assertEqual(status, "STATIC_CHECKED_UNQUALIFIED")
        self.assertEqual(len([i for i in parsed.ids if i.startswith("node-")]), 384)
        self.assertEqual(parsed.tags.count("article"), 128)

    def test_cli_valid_and_held(self):
        flags = ["-O"] if not __debug__ else []
        for raw, rc in ((DEMO, 0), (b"invalid private_string", 1)):
            proc = subprocess.run([sys.executable, *flags, "-B", "readable_page.py"],
                                  input=raw, capture_output=True, timeout=5, check=False)
            self.assertEqual(proc.returncode, rc)
            self.assertEqual(proc.stdout, render_readable_html(raw)[1])
            self.assertEqual(proc.stderr, b"")


if __name__ == "__main__":
    unittest.main()
