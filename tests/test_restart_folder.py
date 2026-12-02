"""DirAI restart from another DirAI folder than the one serving the tree moves the server there (stop +
start), so an update in that folder is the code that runs; an unknown POST action answers JSON."""
import json
import os
import shutil
import subprocess
import urllib.error
import unittest
import urllib.request

from tests import util
from tests.test_server import free_port

SHIP = ("bin", "lib", "web", "scripts", "install.sh", "AGENT_RULE.md", "LICENSE")


def post(port, key, action, body):
    req = urllib.request.Request("http://127.0.0.1:%d/_review/%s" % (port, action), data=json.dumps(body).encode(),
                                 headers={"Cookie": "review_key=" + key, "X-Review": "1", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


class RestartMoves(unittest.TestCase):
    def test_restart_from_the_updated_folder(self):
        w = os.path.join(util.TMP, "restart_move")
        home = os.path.join(w, "home")
        tree = os.path.join(w, "tree")
        for c in "AB":
            for d in SHIP:
                src = os.path.join(util.TOOL, d)
                dst = os.path.join(w, c, d)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                if os.path.isdir(src):
                    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
                else:
                    shutil.copy2(src, dst)
        os.makedirs(os.path.join(tree, "www"))
        os.makedirs(os.path.join(tree, "p1"))
        os.makedirs(home)
        util.write(os.path.join(tree, "p1", "index.html"), "<html><body>x</body></html>")
        port = free_port()
        util.write(os.path.join(tree, "www", "dirai.json"), json.dumps({"port": port, "bind": "127.0.0.1"}))
        env = dict(os.environ, HOME=home, DIRAI_CONFIG_DIR=os.path.join(w, "config"))
        env.pop("SLURM_JOB_ID", None)

        def dirai(c, *args):
            return subprocess.run([os.path.join(w, c, "bin", "DirAI"), *args, "--no-open"], cwd=tree, env=env,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=200)
        subprocess.run(["git", "init", "-q", tree], check=True)
        try:
            r = dirai("A", "start")
            self.assertIn("Up on", r.stdout, r.stdout)
            key = open(os.path.join(w, "config", "key")).read().strip()
            # B gets a new POST action; A's server doesn't know it
            p = os.path.join(w, "B", "lib", "server.py")
            s = open(p).read()
            a = '        elif action == "model":'
            self.assertIn(a, s)
            open(p, "w").write(s.replace(a, '        elif action == "newaction":\n            return self.send_json({"ok": True})\n' + a, 1))
            code, body = post(port, key, "newaction", {"agent": "p1"})
            self.assertEqual(code, 404)
            self.assertEqual(json.loads(body).get("stale"), True)        # JSON, not an HTML page
            r = dirai("B", "restart")
            self.assertIn("moving from", r.stdout, r.stdout)
            self.assertEqual(post(port, key, "newaction", {"agent": "p1"}), (200, '{"ok": true}'))
            with open(os.path.join(tree, "www", "server_host.txt")) as f:
                self.assertTrue(f.read().strip())
            # a second restart from B: it serves from B now, a reload in place
            r = dirai("B", "restart")
            self.assertNotIn("moving from", r.stdout, r.stdout)
            self.assertIn("Back up", r.stdout, r.stdout)
        finally:
            dirai("B", "stop")
            dirai("A", "stop")


if __name__ == "__main__":
    unittest.main()
