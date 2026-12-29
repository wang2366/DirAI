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
        self.assertIn('localStorage.setItem("dirai-agent-sort-2"', self.page)
        self.assertIn('localStorage.getItem("dirai-agent-sort-2")', self.page)

    def test_pinned_rows_stay_on_top(self):
        self.assertIn("r.dataset.pin", self.page)

    def test_last_chat_is_the_first_sort_column(self):
        self.assertRegex(self.page, r'<th data-col="1"[^>]*>Last chat</th>\s*<th data-col="2"[^>]*>Modified</th>')


class LastChatTest(unittest.TestCase):
    """The Last chat column: the thread's last message time, the index.html time (marked) without a thread."""

    def test_last_chat_reads_the_thread(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "www"))
            with open(os.path.join(d, "www", "agents.json"), "w") as f:
                json.dump({"a": {"thread": [{"time": "2026-10-24 09:00:00"}, {"time": "2026-10-24 14:13:55"}]},
                           "b": {"thread": []}, "c": {}, "d": {"thread": [{"time": "bad"}]}}, f)
            got = agent_list.last_chat(d)
        self.assertEqual(list(got), ["a"])
        self.assertEqual(got["a"], time.mktime((2026, 10, 24, 14, 13, 55, 0, 0, -1)))

    def test_rows_show_chat_or_marked_file_time(self):
        mt = time.mktime((2026, 12, 1, 8, 0, 0, 0, 0, -1))
        ct = time.mktime((2026, 10, 24, 14, 13, 55, 0, 0, -1))
        agents = [dict(dir="a", title="", mtime=mt), dict(dir="b", title="", mtime=mt)]
        rows = agent_list.render(agents, {}, {}, {"a": ct}).split("\n")
        a = next(r for r in rows if 'href="../a/' in r)
        b = next(r for r in rows if 'href="../b/' in r)
        self.assertIn('<td class="num chat" data-v="%d" title="last chat message; index.html changed 2026-12-01 08:00">'
                      '2026-10-24 14:13</td><td class="num" data-v="%d">2026-12-01 08:00</td>' % (ct, mt), a)
        self.assertIn('<td class="num chat nochat" data-v="%d" title="no chat yet: the time of index.html">'
                      '2026-12-01 08:00 (file)</td>' % mt, b)

    def test_remote_row_parser_skips_the_chat_cell(self):
        import remotes
        mt = 1796112000.0
        agents = [dict(dir="a", title="T", mtime=mt)]
        page = agent_list.render(agents, {}, {}, {"a": mt - 5})
        got = remotes.agent_rows(page, {"a": {"status": "read", "chat": mt - 5, "updated": "x"}})
        self.assertEqual((got[0]["dir"], got[0]["mtime"], got[0]["chat"]), ("a", mt, mt - 5))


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
