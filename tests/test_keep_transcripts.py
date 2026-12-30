"""DirAI init/start/restart add cleanupPeriodDays to Claude's settings.json when it is missing, so Claude
Code doesn't delete the transcripts that hold chat history older than a month; nothing else changes."""
import json
import os
import shutil
import subprocess
import unittest

from tests import util
import keep_transcripts as kt


def read(path):
    with open(path) as f:
        return f.read()


class Ensure(unittest.TestCase):
    def setUp(self):
        self.d = os.path.join(util.TMP, "kt-" + self._testMethodName)
        shutil.rmtree(self.d, ignore_errors=True)
        os.makedirs(self.d)
        self.path = os.path.join(self.d, "settings.json")

    def test_adds_it_and_keeps_the_rest(self):
        util.write(self.path, '{\n  "theme": "dark",\n  "permissions": {"allow": ["Bash(ls:*)"]}\n}\n')
        os.chmod(self.path, 0o640)
        msg = kt.ensure(self.d)
        self.assertIn("cleanupPeriodDays", msg)
        s = json.loads(read(self.path))
        self.assertEqual(s, {"theme": "dark", "permissions": {"allow": ["Bash(ls:*)"]},
                             "cleanupPeriodDays": kt.KEEP_DAYS})
        self.assertEqual(os.stat(self.path).st_mode & 0o777, 0o640)
        self.assertEqual(os.listdir(self.d), ["settings.json"])   # no temp file left
        self.assertIsNone(kt.ensure(self.d))                       # a second time: nothing to do

    def test_a_value_of_the_owners_stays(self):
        text = '{"cleanupPeriodDays": 30}'
        util.write(self.path, text)
        self.assertIsNone(kt.ensure(self.d))
        self.assertEqual(read(self.path), text)

    def test_no_file_yet(self):
        d = os.path.join(self.d, "fresh")   # not even the folder
        self.assertIn("cleanupPeriodDays", kt.ensure(d))
        self.assertEqual(json.loads(read(os.path.join(d, "settings.json"))), {"cleanupPeriodDays": kt.KEEP_DAYS})
        self.assertEqual(os.stat(os.path.join(d, "settings.json")).st_mode & 0o777, 0o600)

    def test_not_json_is_left_alone(self):
        for text in ('{"theme": "dark",', '["a"]'):
            util.write(self.path, text)
            self.assertTrue(kt.ensure(self.d).startswith("Warning"))
            self.assertEqual(read(self.path), text)

    def test_a_linked_file_stays_a_link(self):
        target = os.path.join(self.d, "dotfiles", "claude-settings.json")
        util.write(target, '{"theme": "light"}')
        os.symlink(target, self.path)
        kt.ensure(self.d)
        self.assertTrue(os.path.islink(self.path))
        self.assertEqual(json.loads(read(target)), {"theme": "light", "cleanupPeriodDays": kt.KEEP_DAYS})


class InitSetsIt(unittest.TestCase):
    def test_dirai_init(self):
        tree = os.path.join(util.TMP, "kt-tree")
        cdir = os.path.join(util.TMP, "kt-claude")
        for d in (tree, cdir):
            shutil.rmtree(d, ignore_errors=True)
        os.makedirs(tree)
        home = os.path.join(util.TMP, "home")
        os.makedirs(home, exist_ok=True)
        env = dict(os.environ, HOME=home, CLAUDE_CONFIG_DIR=cdir)
        out = subprocess.run([os.path.join(util.TOOL, "bin", "DirAI"), "-C", tree, "init"], stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, universal_newlines=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn('Set "cleanupPeriodDays"', out.stdout)
        self.assertEqual(json.loads(read(os.path.join(cdir, "settings.json"))), {"cleanupPeriodDays": kt.KEEP_DAYS})


if __name__ == "__main__":
    unittest.main()
