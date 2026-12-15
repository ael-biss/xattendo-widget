"""Repository-wide 400-line physical cap enforcement test."""

import unittest

from scripts.check_line_limits import find_violations


class TestLineLimits(unittest.TestCase):
    def test_all_python_files_under_400_lines(self):
        total, violations = find_violations(limit=400)
        self.assertGreater(total, 0)
        self.assertEqual(
            violations,
            [],
            f'Files exceeding 400 physical lines: {violations}',
        )
