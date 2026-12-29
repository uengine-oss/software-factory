"""한 change 의 폴더가 여러 작업 트리에 있을 때 어느 가지를 그 change 의 것으로 보나(2026-12-27)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from changeboard.core import _best_hit  # noqa: E402


def hit(branch, mtime, archived=None, dirty=0, name="base-change"):
    return {"name": name, "branch": branch, "mtime": mtime, "commitTime": None, "archivedInBranch": archived, "dirty": dirty}


class StackedBranch(unittest.TestCase):
    def test_own_branch_wins_over_a_later_branch_stacked_on_it(self):
        own, stacked = hit("feat/base-change", 100, "2026-12-27"), hit("feat/next-change", 900, "2026-12-27")
        self.assertIs(_best_hit([stacked, own]), own)
        self.assertIs(_best_hit([own, stacked]), own)

    def test_own_archived_branch_wins_over_an_active_dirty_copy_elsewhere(self):
        own, other = hit("feat/base-change", 100, "2026-12-27"), hit("feat/next-change", 900, None, dirty=2)
        self.assertIs(_best_hit([other, own]), own)

    def test_without_an_own_branch_the_old_order_stays(self):
        a, b = hit("integration/x", 100), hit(None, 900)
        self.assertIs(_best_hit([a, b]), b)
        self.assertIs(_best_hit([a, hit("feat/y", 900, "2026-12-27")]), a)
        self.assertIsNone(_best_hit([]))


if __name__ == "__main__":
    unittest.main()
