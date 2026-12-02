"""Proposal 80: links to other agents drawn as status buttons (tests/link_status.js, in the browser), and
a never-run agent is unread (agents.py). The browser part needs node and Playwright's chromium."""
import os
import subprocess
import unittest

from tests.test_highlights import node_path

HERE = os.path.dirname(os.path.abspath(__file__))


class LinkStatusBrowserTest(unittest.TestCase):
    def test_buttons(self):
        np = node_path()
        if np is None:
            self.skipTest("needs node and playwright")
        run = subprocess.run(["node", os.path.join(HERE, "link_status.js")], env=dict(os.environ, NODE_PATH=np),
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=120)
        if "Executable doesn't exist" in run.stdout + run.stderr:
            self.skipTest("needs Playwright's chromium")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
