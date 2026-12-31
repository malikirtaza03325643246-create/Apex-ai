"""Tests for the fail-closed paid-task preparation pipeline."""
import tempfile
import unittest
from pathlib import Path

import execution


class ExecutionTests(unittest.TestCase):
    def test_ineligible_task_never_calls_solver(self):
        calls = []
        with tempfile.TemporaryDirectory() as d:
            got = execution.prepare(url="https://example.com/task", task_text="Build it",
                eligibility={"eligible": "UNKNOWN"},
                deliver=lambda text: calls.append(text) or {"deliverable": "unsafe"},
                output_dir=d)
        self.assertEqual(calls, [])
        self.assertEqual(got["status"], "blocked")
        self.assertIn("not explicitly YES", got["reason"])

    def test_ready_deliverable_is_saved_with_fingerprint(self):
        with tempfile.TemporaryDirectory() as d:
            got = execution.prepare(url="https://example.com/task/1", task_text="Write parser",
                eligibility={"eligible": "YES"},
                deliver=lambda text: {"status": "ready", "deliverable": "# Parser", "model": "test"},
                output_dir=d)
            saved = (Path(d) / got["file"]).read_text(encoding="utf-8")
        self.assertEqual(got["status"], "ready_for_review")
        self.assertEqual(saved, "# Parser\n")
        self.assertEqual(len(got["sha256"]), 64)
        self.assertEqual(got["model"], "test")

    def test_invalid_url_and_empty_brief_are_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            bad_url = execution.prepare(url="http://example.com", task_text="x",
                eligibility={"eligible": "YES"}, deliver=lambda _: {"deliverable": "x"}, output_dir=d)
            empty = execution.prepare(url="https://example.com", task_text=" ",
                eligibility={"eligible": "YES"}, deliver=lambda _: {"deliverable": "x"}, output_dir=d)
        self.assertEqual(bad_url["status"], "blocked")
        self.assertEqual(empty["status"], "blocked")

    def test_solver_error_is_reported_not_raised(self):
        def fail(_):
            raise RuntimeError("provider down")
        with tempfile.TemporaryDirectory() as d:
            got = execution.prepare(url="https://example.com/task", task_text="Build",
                eligibility={"eligible": "YES"}, deliver=fail, output_dir=d)
        self.assertEqual(got["status"], "blocked")
        self.assertIn("RuntimeError", got["reason"])

    def test_no_deliverable_is_not_marked_ready(self):
        with tempfile.TemporaryDirectory() as d:
            got = execution.prepare(url="https://example.com/task", task_text="Build",
                eligibility={"eligible": "YES"}, deliver=lambda _: {"deliverable": ""},
                output_dir=d)
        self.assertEqual(got["status"], "blocked")


if __name__ == "__main__":
    unittest.main()
