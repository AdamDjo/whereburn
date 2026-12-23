import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from whereburn import claude, codex
from whereburn.analysis import find_causes, fmt, link_families
from whereburn.cli import long_path, main

FIXTURES = Path(__file__).parent / "fixtures"
CODEX = FIXTURES / "codex"
CLAUDE = FIXTURES / "claude"


def run(*argv):
    out = io.StringIO()
    with redirect_stdout(out):
        main(list(argv))
    return out.getvalue()


class CodexTests(unittest.TestCase):
    def setUp(self):
        self.roots = link_families(codex.read_all(CODEX))
        self.main = self.roots[0]
        self.sub = self.main.children[0]

    def test_links_subagent_to_parent(self):
        self.assertEqual(len(self.roots), 1)
        self.assertEqual(self.sub.agent_name, "Scout")
        self.assertEqual(self.sub.label, "subagent Scout")

    def test_totals_ignore_repeated_events(self):
        self.assertEqual(self.main.model_calls, 9)
        self.assertEqual(self.main.input_tokens, 1_097_500)
        self.assertEqual(self.main.peak_context, 152_500)
        self.assertEqual(self.main.family_input(), 1_237_500)

    def test_subagent_skips_copied_parent_history(self):
        self.assertEqual(self.sub.actions, 1)
        self.assertEqual(self.sub.peak_context, 90_000)

    def test_polling_and_images(self):
        self.assertEqual(self.main.polling_calls, 6)
        self.assertEqual(self.main.polling_context, 757_500)
        self.assertEqual(self.main.images, 1)
        self.assertEqual(self.main.full_size_images, 1)

    def test_big_output_is_reread_by_later_calls(self):
        big = max(self.main.outputs, key=lambda o: o.chars)
        self.assertEqual(big.tokens, 20_000)
        self.assertEqual(big.later_calls, 8)

    def test_causes(self):
        keys = [c.key for c in find_causes(self.main)]
        self.assertEqual(keys[0], "history")
        self.assertIn("polling", keys)
        self.assertIn("outputs", keys)
        self.assertIn("images", keys)
        self.assertNotIn("subagents", keys)  # only 11% of the total


class ClaudeTests(unittest.TestCase):
    def setUp(self):
        self.roots = link_families(claude.read_all(CLAUDE))
        self.main = self.roots[0]

    def test_dedupes_split_replies(self):
        self.assertEqual(self.main.model_calls, 4)
        self.assertEqual(self.main.input_tokens, 39_140)
        self.assertEqual(self.main.cached_tokens, 25_000)
        self.assertEqual(self.main.output_tokens, 260)

    def test_actions_polling_outputs_images(self):
        self.assertEqual(self.main.actions, 3)
        self.assertEqual(self.main.polling_calls, 1)
        self.assertEqual(self.main.polling_context, 6_010)
        read = next(o for o in self.main.outputs if o.tool == "Read")
        self.assertEqual((read.tokens, read.later_calls), (7_500, 2))
        self.assertEqual(self.main.images, 1)

    def test_subagent_from_folder(self):
        self.assertEqual(len(self.roots), 1)
        sub = self.main.children[0]
        self.assertEqual(sub.agent_name, "researcher")
        self.assertEqual(sub.input_tokens, 3_005)


class ReportTests(unittest.TestCase):
    def test_fmt(self):
        self.assertEqual(fmt(64_100_000), "64.1 M")
        self.assertEqual(fmt(313_401), "313 k")
        self.assertEqual(fmt(12), "12")

    def test_text_report(self):
        text = run(str(CODEX), str(CLAUDE), "--top", "2")
        self.assertIn("Long conversation", text)
        self.assertIn("Fix:", text)
        self.assertIn("Subagent Scout", text)

    def test_json_report(self):
        data = json.loads(run(str(CODEX), "--json"))
        self.assertEqual(data[0]["total_input_tokens"], 1_237_500)
        self.assertEqual(data[0]["causes"][0]["key"], "history")

    def test_rules_one_per_cause(self):
        text = run(str(CODEX), "--rules")
        self.assertTrue(text.startswith("## Token budget (from whereburn)"))
        rules = [line for line in text.splitlines() if line.startswith("- ")]
        self.assertEqual(len(rules), 4)  # history, polling, outputs, images
        self.assertIn("Never poll", text)
        self.assertNotIn("subagent", text.lower())

    def test_rules_merge_sessions_without_duplicates(self):
        text = run(str(CODEX), str(CLAUDE), "--rules", "--top", "2")
        rules = [line for line in text.splitlines() if line.startswith("- ")]
        self.assertEqual(len(rules), len(set(rules)))
        self.assertEqual(len(rules), 4)

    def test_report_lines_are_wrapped(self):
        text = run(str(CODEX), str(CLAUDE), "--top", "2")
        self.assertLessEqual(max(len(line) for line in text.splitlines()), 88)

    def test_date_filter(self):
        self.assertIn("No session found", run(str(CODEX), "--date", "1999-01-01"))


class LongPathTests(unittest.TestCase):
    def setUp(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, long_path(root))
        self.logs = root / ("a" * 120) / ("b" * 120)
        shutil.copytree(CLAUDE, long_path(self.logs))

    def test_reads_logs_over_260_characters(self):
        expected = json.loads(run(str(CLAUDE), "--json"))
        self.assertGreater(len(str(self.logs)), 240)
        for argv in (
            [str(self.logs)],
            ["--source", "claude", "--claude-dir", str(self.logs), "--days", "0"],
        ):
            self.assertEqual(json.loads(run(*argv, "--json")), expected)

    def test_reads_one_long_file(self):
        log = max(long_path(self.logs).rglob("*.jsonl"), key=lambda path: len(str(path)))
        plain = str(log).removeprefix("\\\\?\\")
        self.assertGreater(len(plain), 260)
        self.assertEqual(len(json.loads(run(plain, "--json"))), 1)


if __name__ == "__main__":
    unittest.main()
