"""agent_list.TEMPLATE: the page opens sorted by Modified, newest first, and keeps the owner's sort."""
import json
import os
import tempfile
import time
import unittest
from unittest import mock

from tests import util  # noqa: F401  (puts lib/ on the path)

import agent_list


class DefaultSortTest(unittest.TestCase):
    def setUp(self):
        self.page = agent_list.TEMPLATE.format(title="t", count=0, generated="g", rows="")

    def test_modified_is_the_default_column(self):
        self.assertIn("let sortCol = 1, sortDir = -1;", self.page)
        self.assertIn("resort();\n</script>", self.page)

    def test_sort_is_kept(self):
        self.assertIn('localStorage.setItem("dirai-agent-sort"', self.page)
        self.assertIn('localStorage.getItem("dirai-agent-sort")', self.page)

    def test_pinned_rows_stay_on_top(self):
        self.assertIn("r.dataset.pin", self.page)


class RecentTokensTest(unittest.TestCase):
    """The Tokens column: the last 5 hours, rolling; a cached transcript's buckets age out unread."""

    def line(self, mid, t, n, cwd):
        return json.dumps({"cwd": cwd, "type": "assistant",
                           "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(t)),
                           "message": {"id": mid, "usage": {"input_tokens": n, "output_tokens": 1}}}) + "\n"

    def test_last_five_hours(self):
        with tempfile.TemporaryDirectory() as d:
            root, tr = os.path.join(d, "tree"), os.path.join(d, "projects", "x")
            os.makedirs(os.path.join(root, "a"))
            os.makedirs(tr)
            now = time.time()
            with open(os.path.join(tr, "s.jsonl"), "w") as f:
                f.write(self.line("m1", now - 6 * 3600, 100, os.path.join(root, "a")))   # outside the window
                f.write(self.line("m2", now - 3600, 20, os.path.join(root, "a")))
                f.write(self.line("m2", now - 3600, 20, os.path.join(root, "a")))         # same message: once
            with mock.patch.multiple(agent_list, ROOT=root, TRANSCRIPTS=os.path.join(d, "projects"),
                                     TOKENS=os.path.join(d, "tokens.json")):
                t = agent_list.session_tokens([{"dir": "a"}], now=now)["a"]
                self.assertEqual((t["recent"], sum(t["tok"]), t["sessions"]), (21, 122, 1))
                stats = {}     # 5 hours later, unchanged: from the cache, and out of the window
                t = agent_list.session_tokens([{"dir": "a"}], stats, now=now + 5 * 3600)["a"]
                self.assertEqual((t["recent"], sum(t["tok"]), stats.get("read", 0)), (0, 122, 0))
                row = agent_list.render([dict(dir="a", title="", mtime=now)], {}, {"a": t})
                self.assertIn('data-v="0" title="last 5 hours: 0&#10;all time: 122 in 1 session', row)


if __name__ == "__main__":
    unittest.main()
