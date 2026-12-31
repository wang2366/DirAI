"""Move… (agent_move.py, proposal 83): an agent's folder moves with its session, the agents inside it,
the references to it and the links. A small tree: agent A with a child A/c, and agent B that has A as a
colleague, a request to it and a link to it in its page; a fake ~/.claude/projects (tests/util.py)."""
import contextlib
import io
import json
import os
import time
import unittest
from unittest import mock

from tests import util

import agent_move
import agents
import claude_run
import dirai_config


def read(path):
    with open(path) as f:
        return f.read()


class MoveTest(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(util.new_tree("move-" + self.id().rsplit(".", 1)[1]))
        r = self.root
        util.write(os.path.join(r, "A", "index.html"),
                   '<a href="../B/">B</a> <a href="c/">child</a> <img src="fig.svg"> <a href="#x">here</a>')
        util.write(os.path.join(r, "A", "c", "index.html"), '<a href="../../B/index.html#top">B</a>')
        util.write(os.path.join(r, "B", "index.html"),
                   '<a href="../A/">A</a> <a href="../A/c/index.html?x=1">c</a> <a href="/A/fig.svg">abs</a> '
                   '<a href="https://example.com/A/">ext</a> <a href="../Ab/">not A</a>')
        util.write(os.path.join(r, "Ab", "index.html"), "other")
        self.state = {
            "A": {"status": "read", "thread": [{"role": "owner", "time": "t", "text": "hi"}], "session_id": "sA",
                  "denials": [], "grants": ["Bash(ls:*)"], "colleagues": ["B"], "coll_mode": {"B": "read"}},
            "A/c": {"status": "read", "thread": [], "session_id": "sC", "denials": [], "grants": []},
            "B": {"status": "read", "thread": [], "session_id": "sB", "denials": [], "grants": [],
                  "colleagues": ["A", "Ab"], "coll_mode": {"A": "own", "Ab": "read"}, "team": ["A/c"],
                  "team_hops": {"A/c": 1}, "inbox": [{"text": "x", "from": "A/c"}]},
            "Ab": {"status": "read", "thread": [], "session_id": None, "denials": [], "grants": []}}
        self.save_state()
        util.write(os.path.join(r, "B", ".notes.json"),
                   json.dumps([{"id": "n1", "n": 1, "to": "A", "link": "L1", "state": "sent", "note": "q",
                                "for": ["A/c"]}]))
        www = os.path.join(r, "www")
        util.write(os.path.join(www, "favorites.json"), json.dumps(["A", "Ab"]))
        util.write(os.path.join(www, "shares.json"), json.dumps({"targets": {"A": {"o/r": {"slug": "a"}}},
                                                                 "mode": {"A/c": "run"}, "connected": {}}))
        util.write(os.path.join(www, "before_run", "A.html"), "old A")
        util.write(os.path.join(www, "after_run", "A%2Fc.html"), "old c")
        util.write(os.path.join(www, "before_run", "Ab.html"), "old Ab")
        self.old_a = self.transcript("A", "sA", sub=True)
        self.old_c = self.transcript("A/c", "sC")
        self.rv = agents.Agents(self.root)
        self.rv.hold_until, self.rv.hold_reason = time.time() + 3600, "test hold"
        self.before = self.snapshot()

    def tearDown(self):
        if self.rv.timer:
            self.rv.timer.cancel()

    def save_state(self):
        util.write(os.path.join(self.root, "www", "agents.json"), json.dumps(self.state))

    def transcript(self, agent, sid, sub=False):
        d = agent_move.project_dir(os.path.join(self.root, agent))
        util.write(os.path.join(d, sid + ".jsonl"), '{"type": "user"}\n')
        if sub:
            util.write(os.path.join(d, sid, "subagents", "agent-1.jsonl"), "{}\n")
        return os.path.join(d, sid + ".jsonl")

    def data(self):
        return json.loads(read(os.path.join(self.root, "www", "agents.json")))

    def snapshot(self):
        """Every file of the tree (but caches) with its content, for 'nothing changed'."""
        out = {}
        for d, _, files in os.walk(self.root):
            for f in files:
                p = os.path.join(d, f)
                if not f.endswith(".lock"):     # (notes.py's lock file)
                    out[os.path.relpath(p, self.root)] = json.loads(read(p)) if f.endswith(".json") else read(p)
        return out

    def move(self, old="A", new="X/A2"):
        out = self.rv.move(old, new)
        self.assertTrue(out.get("ok"), out)
        return out

    def run_agent(self, agent, entry):
        """One run of agent to its end, claude replaced by one giving entry; returns the session it got."""
        got = {}

        def attempt(agent_, prompt, model, grants, session, *a, **k):
            got["session"], got["grants"] = session, grants
            return entry, None, [], session
        self.rv.queue = []
        self.rv.running += 1
        with mock.patch.object(self.rv, "_attempt", side_effect=attempt), \
                mock.patch.object(self.rv, "_jobs_to_wait_for", return_value=[]):
            self.rv._run(agent, "next")
        return got

    # 1
    def test_session_carried(self):
        self.move()
        st = self.data()["X/A2"]
        self.assertEqual(st["session_id"], "sA")
        self.assertEqual(st["grants"], ["Bash(ls:*)"])
        self.assertEqual(st["thread"][0]["text"], "hi")
        self.assertEqual(st["thread"][-1]["text"], "Moved from A/ to X/A2/.")
        got = self.run_agent("X/A2", {"role": "claude", "time": agents.now(), "text": "done"})
        self.assertEqual(got["session"], "sA")
        cmd = self.rv._command(os.path.join(self.root, "X/A2"), "opus", [], got["session"])
        self.assertEqual(cmd[cmd.index("--resume") + 1], "sA")
        self.assertTrue(os.path.isfile(os.path.join(self.root, "X", "A2", "index.html")))
        self.assertFalse(os.path.exists(os.path.join(self.root, "A")))

    # 2
    def test_child_too(self):
        out = self.move()
        self.assertEqual(sorted(out["agents"]), ["X/A2", "X/A2/c"])
        data = self.data()
        self.assertEqual(data["X/A2/c"]["session_id"], "sC")
        self.assertFalse([k for k in data if k == "A" or k.startswith("A/")])
        self.assertIn("Ab", data)       # a name that only starts like A is not A
        self.assertEqual(self.run_agent("X/A2/c", {"role": "claude", "time": agents.now(), "text": "ok"})["session"], "sC")

    # 3
    def test_transcript_found_under_claudes_name(self):
        self.assertEqual(agent_move.mangle("/home/kuang/work/my_assistant/copies/improvement/move-agent"),
                         "-home-kuang-work-my-assistant-copies-improvement-move-agent")
        self.assertEqual(agent_move.mangle("/a/b.c_d e"), "-a-b-c-d-e")
        self.move()
        new = os.path.join(agent_move.project_dir(os.path.join(self.root, "X", "A2")), "sA.jsonl")
        self.assertTrue(os.path.isfile(new))
        self.assertTrue(os.path.isfile(os.path.join(os.path.dirname(new), "sA", "subagents", "agent-1.jsonl")))
        self.assertTrue(os.path.isfile(os.path.join(agent_move.project_dir(os.path.join(self.root, "X/A2/c")),
                                                    "sC.jsonl")))
        os.utime(self.old_a, (1, 1))
        self.assertEqual(claude_run.transcript("sA"), new)      # two copies: the newest

    # 4
    def test_old_transcript_removed_only_after_a_good_run(self):
        self.move()
        self.assertTrue(os.path.isfile(self.old_a) and os.path.isfile(self.old_c))
        new_a = os.path.join(agent_move.project_dir(os.path.join(self.root, "X", "A2")), "sA.jsonl")
        old_t = os.stat(self.old_a).st_mtime_ns     # the copy made in the same clock tick (CI once): a tie
        os.utime(new_a, ns=(old_t, old_t))
        self.run_agent("X/A2/c", {"role": "system", "time": agents.now(), "text": "Run failed: boom"})
        self.assertTrue(os.path.isfile(self.old_c))              # failed: kept
        self.assertIn("moved_transcripts", self.data()["X/A2/c"])
        self.run_agent("X/A2", {"role": "claude", "time": agents.now(), "text": "done"})
        self.assertFalse(os.path.exists(self.old_a))             # resumed: the old copy goes
        self.assertFalse(os.path.exists(self.old_a[:-len(".jsonl")]))
        self.assertTrue(os.path.isfile(claude_run.transcript("sA")))
        self.assertNotIn("moved_transcripts", self.data()["X/A2"])
        self.assertTrue(os.path.isfile(self.old_c))              # the child's waits for its own run

    # 5
    def test_other_agents_updated(self):
        self.move()
        b = self.data()["B"]
        self.assertEqual(b["colleagues"], ["X/A2", "Ab"])
        self.assertEqual(b["coll_mode"], {"X/A2": "own", "Ab": "read"})
        self.assertEqual((b["team"], b["team_hops"], b["inbox"][0]["from"]), (["X/A2/c"], {"X/A2/c": 1}, "X/A2/c"))
        n = json.loads(read(os.path.join(self.root, "B", ".notes.json")))[0]
        self.assertEqual((n["to"], n["for"]), ("X/A2", ["X/A2/c"]))
        www = os.path.join(self.root, "www")
        self.assertEqual(json.loads(read(os.path.join(www, "favorites.json"))), ["X/A2", "Ab"])
        sh = json.loads(read(os.path.join(www, "shares.json")))
        self.assertEqual((list(sh["targets"]), list(sh["mode"])), (["X/A2"], ["X/A2/c"]))
        self.assertEqual(read(os.path.join(www, "before_run", "X%2FA2.html")), "old A")
        self.assertEqual(read(os.path.join(www, "after_run", "X%2FA2%2Fc.html")), "old c")
        self.assertEqual(read(os.path.join(www, "before_run", "Ab.html")), "old Ab")

    # 6
    def test_links_rewritten_both_ways(self):
        plan = self.rv.move("A", "X/A2", dry_run="plan")["plan"]
        self.assertEqual(sorted((p["page"], p["links"]) for p in plan["links"]["pages"]),
                         [("B/index.html", 3), ("X/A2/c/index.html", 1), ("X/A2/index.html", 1)])
        self.assertEqual(self.snapshot(), self.before)           # a dry run writes nothing
        self.move()
        self.assertEqual(read(os.path.join(self.root, "B", "index.html")),
                         '<a href="../X/A2/">A</a> <a href="../X/A2/c/index.html?x=1">c</a> <a href="/X/A2/fig.svg">abs</a> '
                         '<a href="https://example.com/A/">ext</a> <a href="../Ab/">not A</a>')
        self.assertEqual(read(os.path.join(self.root, "X", "A2", "index.html")),
                         '<a href="../../B/">B</a> <a href="c/">child</a> <img src="fig.svg"> <a href="#x">here</a>')
        self.assertEqual(read(os.path.join(self.root, "X", "A2", "c", "index.html")),
                         '<a href="../../../B/index.html#top">B</a>')

    def test_working_page_not_rewritten(self):
        self.state["B"]["status"] = "working"
        self.save_state()
        out = self.move()
        self.assertEqual(out["links"]["skipped"], ["B/index.html"])
        self.assertEqual(read(os.path.join(self.root, "B", "index.html")), self.before["B/index.html"])

    # 7
    def test_refusals_change_nothing(self):
        util.write(os.path.join(self.root, "Y", "f.txt"), "y")
        self.before = self.snapshot()
        cases = {"B": "exists already", "A/c/d": "inside the folder", "../out": "inside the tree",
                 "www/A": "inside the tree", "A": "already", "Y/f.txt/A": "a file"}
        for to, why in cases.items():
            self.assertIn(why, self.rv.move("A", to).get("error", ""), to)
        self.assertIn("not an agent", self.rv.move("", "Z").get("error", ""))
        for agent in ("A", "A/c"):
            self.state[agent]["status"] = "working"
            self.save_state()
            self.assertIn("A run is going in %s" % agent, self.rv.move("A", "Z")["error"])
            self.state[agent]["status"] = "read"
        self.save_state()
        with mock.patch.object(agent_move.jobs, "agent_jobs", return_value=[{"id": "L3"}]):
            self.assertIn("job(s) are running", self.rv.move("A", "Z")["error"])
        with mock.patch.object(agent_move, "_st_dev", return_value=-1):
            self.assertIn("another disk", self.rv.move("A", "Z")["error"])
        self.assertEqual(self.snapshot(), self.before)

    # 8
    def test_round_trip(self):
        self.move("A", "X/A2")
        self.move("X/A2", "A")
        after = self.snapshot()
        for k in ("www/agents.json", "www/index.html"):
            self.before.pop(k, None), after.pop(k, None)
        self.assertEqual(after, self.before)
        data = self.data()
        self.assertEqual(data["A"]["thread"][-2:][0]["text"], "Moved from A/ to X/A2/.")
        for a in ("A", "A/c", "B"):     # as before, but the two thread notes and the transcripts to drop
            for st in (data[a], self.state[a]):
                st.pop("moved_transcripts", None)
                st["thread"] = [m for m in st["thread"] if not m["text"].startswith("Moved from")]
            self.assertEqual(data[a], self.state[a], a)
        self.assertTrue(os.path.isfile(self.old_a))       # back where it was first: the session is there

    def test_command_line(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(agent_move.main([self.root, "A", "Q/A", "--dry-run"]), 0)
            self.assertTrue(os.path.isdir(os.path.join(self.root, "A")))
            self.assertEqual(agent_move.main([self.root, "A", "Q/A"]), 0)
            util.write(os.path.join(self.root, "www", "server_host.txt"), "node 1")
            self.assertEqual(agent_move.main([self.root, "Q/A", "A"]), 1)     # the server runs: use the page
        self.assertEqual(self.data()["Q/A"]["session_id"], "sA")
        self.assertIn("server is running", err.getvalue())


if __name__ == "__main__":
    unittest.main()
