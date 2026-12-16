"""Tests for fetch_donor.py. FETCH_DONOR names the script under test, so the same tests run on a broken copy."""
import contextlib
import importlib.util
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
TARGET = Path(os.environ.get("FETCH_DONOR", HERE.parent / "scripts" / "fetch_donor.py"))
spec = importlib.util.spec_from_file_location("fetch_donor_under_test", TARGET)
fd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fd)


def small_file(count=187):
    body = [f"export function step{i}(tx) {{ return tx.update(budget{i}) }}" for i in range(count)]
    return ("\n".join(body) + "\n").encode()


def large_file(count=400):
    body = []
    for i in range(count):
        body.append(f"export function claim{i}() {{" if i % 40 == 0 else f"  const value{i} = compute({i})")
    return ("\n".join(body) + "\n").encode()


class RenderTests(unittest.TestCase):
    def test_small_file_is_whole_even_when_a_range_is_asked(self):
        text, printed, total, mode = fd.render("batch-store.ts", small_file(), [(1, 50)])
        self.assertEqual((printed, total, mode), (187, 187, "whole"))
        self.assertIn("  187: export function step186", text)
        self.assertIn("COVERAGE batch-store.ts: printed 187 of 187 lines (whole)", text)

    def test_line_numbers_match_the_file(self):
        text = fd.render("a.ts", small_file(5), [])[0]
        self.assertIn("    3: export function step2(", text)

    def test_large_file_gives_outline_and_ranges(self):
        text, printed, total, mode = fd.render("collect.ts", large_file(), [(100, 110)])
        self.assertEqual((total, mode), (400, "outline+ranges"))
        self.assertIn("  105:   const value104", text)
        self.assertIn("  121: export function claim120() {", text)
        self.assertNotIn("  130:", text)
        self.assertEqual(printed, 10 + 11)
        self.assertIn("   ...", text)

    def test_byte_limit_makes_a_short_wide_file_partial(self):
        data = ("\n".join("x" * 400 for _ in range(100)) + "\n").encode()
        self.assertEqual(fd.render("wide.txt", data, [])[3], "outline+ranges")

    def test_parse_spec(self):
        self.assertEqual(fd.parse_spec("src/a.ts:1-50,80-99"), ("src/a.ts", [(1, 50), (80, 99)]))
        self.assertEqual(fd.parse_spec("src/a.ts"), ("src/a.ts", []))
        self.assertEqual(fd.parse_spec("C:\\x\\a.ts"), ("C:\\x\\a.ts", []))

    def test_parse_spec_odd_paths(self):
        self.assertEqual(fd.parse_spec("C:1-50"), ("C:1-50", []))
        self.assertEqual(fd.parse_spec("backup:2026-01"), ("backup:2026-01", []))
        self.assertEqual(fd.parse_spec("a.ts:0-5"), ("a.ts:0-5", []))
        self.assertEqual(fd.parse_spec("dir/a:b.ts:10-20"), ("dir/a:b.ts", [(10, 20)]))

    def test_exact_limits_and_line_endings(self):
        # Exact 250 lines and exact 16000 bytes: 250 lines of 63 'a' + '\n' = 16000 bytes
        exact = ("\n".join("a" * 63 for _ in range(250)) + "\n").encode()
        self.assertEqual(len(exact), 16000)
        self.assertEqual(fd.render("exact.ts", exact, [(1, 5)])[1:], (250, 250, "whole"))

        # 251 lines under 16000 bytes -> outline+ranges
        over_lines = ("\n".join("x = 1" for _ in range(251)) + "\n").encode()
        self.assertEqual(fd.render("over.ts", over_lines, [])[2:], (251, "outline+ranges"))

        # 16001 bytes under 250 lines -> outline+ranges
        over_bytes = exact[:-1] + b"bb"
        self.assertEqual(len(over_bytes), 16001)
        self.assertEqual(fd.render("wide.ts", over_bytes, [])[3], "outline+ranges")

        # No trailing newline
        no_nl = b"first()\nsecond()"
        text, printed, total, mode = fd.render("nonl.ts", no_nl, [])
        self.assertEqual((printed, total, mode), (2, 2, "whole"))
        self.assertIn("    2: second()", text)

        # CRLF file
        crlf = b"first()\r\nsecond()\r\n"
        text, printed, total, mode = fd.render("crlf.ts", crlf, [])
        self.assertEqual((printed, total, mode), (2, 2, "whole"))
        self.assertNotIn("\r", text)

    def test_line_numbering_not_shifted_by_form_feed_or_unicode_line_sep(self):
        data = ("line1\fstill1\nline2\u2028still2\nline3\n").encode("utf-8")
        text, printed, total, _ = fd.render("special.ts", data, [])
        self.assertEqual((printed, total), (3, 3))
        self.assertIn("    3: line3", text)

    def test_outline_ignores_python_comments_and_keeps_defs(self):
        lines = ["# top-level comment", "def alpha():", "    async def beta(self):", "class Gamma:"]
        lines += ["    x = 1"] * 260
        text, _, _, mode = fd.render("mod.py", ("\n".join(lines) + "\n").encode(), [])
        self.assertEqual(mode, "outline+ranges")
        self.assertNotIn("# top-level comment", text)
        self.assertIn("    2: def alpha():", text)
        self.assertIn("    3:     async def beta(self):", text)
        self.assertIn("    4: class Gamma:", text)

    def test_outline_ignores_markdown_fenced_code_comments(self):
        lines = ["# Real Title", "```sh", "# shell comment inside fence", "```", "## Real Section"]
        lines += ["body text"] * 260
        text, _, _, _ = fd.render("operations.md", ("\n".join(lines) + "\n").encode(), [])
        self.assertIn("    1: # Real Title", text)
        self.assertNotIn("# shell comment inside fence", text)
        self.assertIn("    5: ## Real Section", text)

    def test_outline_ignores_control_flow_blocks(self):
        lines = [
            "export function realFn() {",
            "  if (cond) {",
            "  for (const x of xs) {",
            "  while (ok) {",
            "  switch (v) {",
            "  catch (err) {",
            "  realMethod(a: number): void {",
        ] + ["  const x = 1;"] * 260
        text, _, _, _ = fd.render("flow.ts", ("\n".join(lines) + "\n").encode(), [])
        self.assertIn("    1: export function realFn() {", text)
        self.assertIn("    7:   realMethod(a: number): void {", text)
        for kw in ("if (cond)", "for (const", "while (ok)", "switch (v)", "catch (err)"):
            self.assertNotIn(kw, text)

    def test_outline_typescript_generic_types_and_arrows(self):
        lines = [
            "export type Result<T> = { ok: T };",
            "export const handler: Fn = (req) => req;",
            "export const run = async <T>(x: T) => x;",
            "export const plainNumber: number = 42;",
        ] + ["  let y = 0;"] * 260
        text, _, _, _ = fd.render("types.ts", ("\n".join(lines) + "\n").encode(), [])
        self.assertIn("    1: export type Result<T>", text)
        self.assertIn("    2: export const handler: Fn", text)
        self.assertIn("    3: export const run = async <T>", text)
        self.assertNotIn("plainNumber", text)

    def test_outline_rust_visibility_unsafe_const_and_generic_impl(self):
        lines = [
            "pub(crate) fn internal() {",
            "pub const fn size() -> usize {",
            "unsafe fn raw() {",
            "impl<T> Store<T> {",
            "pub mod sub;",
            "type Res<T> = Result<T, Err>;",
        ] + ["    let x = 1;"] * 260
        text, _, _, _ = fd.render("lib.rs", ("\n".join(lines) + "\n").encode(), [])
        for i in range(1, 7):
            self.assertIn(f"    {i}: ", text)

    def test_load_quotes_url_and_normalizes_backslashes(self):
        fake_resp = mock.MagicMock()
        fake_resp.__enter__.return_value.read.return_value = b"ok\n"
        with mock.patch.object(fd.urllib.request, "urlopen", return_value=fake_resp) as m:
            fd.load({"root": None, "repo": "o/r", "sha": "abc"}, r"docs\my file#1.md")
        called_url = m.call_args[0][0]
        self.assertEqual(called_url, "https://raw.githubusercontent.com/o/r/abc/docs/my%20file%231.md")


class MainTests(unittest.TestCase):
    def run_main(self, argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = fd.main(argv)
        return code, out.getvalue()

    def test_root_source_and_missing_file(self):
        with tempfile.TemporaryDirectory() as root:
            (Path(root) / "ok.ts").write_bytes(small_file(10))
            code, text = self.run_main(["--root", root, "ok.ts:1-2", "gone.ts"])
        self.assertEqual(code, 2)
        self.assertIn("COVERAGE ok.ts: printed 10 of 10 lines (whole)", text)
        self.assertIn("FETCH-FAIL gone.ts", text)

    def test_all_found_exits_zero(self):
        with tempfile.TemporaryDirectory() as root:
            (Path(root) / "ok.ts").write_bytes(small_file(3))
            self.assertEqual(self.run_main(["--root", root, "ok.ts"])[0], 0)


if __name__ == "__main__":
    unittest.main()
