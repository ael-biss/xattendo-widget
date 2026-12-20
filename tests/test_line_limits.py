"""Repository-wide 550-line physical cap enforcement test."""

import unittest

from scripts.check_line_limits import DEFAULT_LIMIT, find_violations


class TestLineLimits(unittest.TestCase):
    def test_all_python_files_under_line_limit(self):
        total, violations = find_violations(limit=DEFAULT_LIMIT)
        self.assertGreater(total, 0)
        self.assertEqual(
            violations,
            [],
            f"Files exceeding {DEFAULT_LIMIT} physical lines: {violations}",
        )
