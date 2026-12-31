"""Tests for the isolated bounty-code runner."""
import unittest

import code_runner


class CodeRunnerTests(unittest.TestCase):
    def test_passed_solution(self):
        got = code_runner.run_python("print('ok')", "assert True",
                                     runner=lambda solution, check: (True, "all checks passed"))
        self.assertEqual(got["status"], "PASSED")
        self.assertTrue(got["passed"])

    def test_failed_solution_is_not_ready(self):
        got = code_runner.run_python("raise Exception()", "assert False",
                                     runner=lambda solution, check: (False, "assertion failed"))
        self.assertEqual(got["status"], "FAILED")
        self.assertFalse(got["passed"])

    def test_missing_docker_is_unavailable(self):
        got = code_runner.run_python("print(1)", "assert 1 == 1",
                                     runner=lambda solution, check: (None, "no container runtime"))
        self.assertEqual(got["status"], "UNAVAILABLE")

    def test_limits_reject_oversized_input(self):
        got = code_runner.run_python("x" * (code_runner.MAX_SOURCE_CHARS + 1), "assert True",
                                     runner=lambda *_: self.fail("must not run"))
        self.assertEqual(got["status"], "NOT_RUN")


if __name__ == "__main__":
    unittest.main()
