"""Older chat from the transcripts (claude_run.history_turns, Agents.history, /_review/history):
the panel's scroll-up past what www/agents.json keeps."""
import datetime
import json
import os
import subprocess
import tempfile
import unittest
from unittest import mock

from tests import util  # noqa: F401  (puts lib/ on the path)

import claude_run


def iso(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).isoformat().replace("+00:00", "Z")


def user(t, text, cwd, **kw):
    return dict({"type": "user", "timestamp": iso(t), "cwd": cwd, "entrypoint": "sdk-cli",
                 "message": {"role": "user", "content": text}}, **kw)


def reply(t, text, mid, cwd):
    return {"type": "assistant", "timestamp": iso(t), "cwd": cwd,
            "message": {"id": mid, "content": [{"type": "text", "text": text}]}}


def tool(t, cwd):
    return [{"type": "assistant", "timestamp": iso(t), "cwd": cwd,
             "message": {"id": "tu", "content": [{"type": "tool_use", "name": "Bash", "input": {}}]}},
            {"type": "user", "timestamp": iso(t), "cwd": cwd,
             "message": {"content": [{"type": "tool_result", "content": "ok"}]}}]


T0 = 1_700_000_000


class EpochTest(unittest.TestCase):
    """Transcript timestamps without datetime.fromisoformat, which the server's Python 3.6 lacks."""
    def test_forms(self):
        e = claude_run._epoch
        self.assertEqual(e("2023-11-14T22:13:20Z"), T0)
        self.assertAlmostEqual(e("2023-11-14T22:13:20.345Z"), T0 + 0.345, places=6)
        self.assertEqual(e("2023-11-14T23:13:20+01:00"), T0)
        self.assertEqual(e("2023-11-14T20:43:20-0130"), T0)
        self.assertEqual(e("2023-11-14T22:13:20"), T0)            # no offset: UTC
        self.assertEqual(e(iso(T0 + 5)), T0 + 5)
        for bad in (None, 5, "", "yesterday", "2023-13-01T00:00:00Z", "2023-11-14 22:13:20Z"):
            self.assertIsNone(e(bad), bad)


class HistoryTurnsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.proj = os.path.join(self.tmp.name, "projects")
        self.folder = os.path.join(self.tmp.name, "tree", "a-b")
        os.makedirs(self.folder)
        os.makedirs(os.path.join(self.tmp.name, "tree", "a_b"))
        p = mock.patch.object(claude_run, "TRANSCRIPTS", self.proj)
        p.start()
        self.addCleanup(p.stop)
        claude_run._first_cwd.clear()

    def write(self, name, lines, raw_tail=""):
        d = os.path.join(self.proj, "-tree-a-b")       # a_b and a-b share this directory
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, name + ".jsonl"), "w") as f:
            f.write("".join(json.dumps(x) + "\n" for x in lines) + raw_tail)

    def test_turns_wrappers_and_skips(self):
        cwd = self.folder
        self.write("s1", [
            user(T0, "first question", cwd),
            *tool(T0 + 1, cwd),
            reply(T0 + 2, "thinking aloud", "m1", cwd),
            reply(T0 + 3, "the answer", "m2", cwd),
            reply(T0 + 3, "second block", "m2", cwd),
            user(T0 + 4, "This session is being continued...", cwd, isCompactSummary=True),
            user(T0 + 5, "<command-name>/compact</command-name>", cwd),
            user(T0 + 6, "(Scheduled run (daily), set by the owner. ... so the next run can compare.)\n\ncheck it", cwd),
            reply(T0 + 7, "checked", "m3", cwd),
            user(T0 + 8, "This is a fresh session of an agent... \n\n--- end ---\n\nNew message:\nhello again", cwd),
            user(T0 + 9, "The owner left 1 sticky note on your page (note 1). Handle each one.\n\nNote 1. x"
                         "\n\nAnswer each note on the note itself, right after you handle it", cwd),
            user(T0 + 10, "(Automatic message from the DirAI server, not the owner.) The jobs ...", cwd),
            user(T0 + 11, "typed in a terminal", cwd, entrypoint="cli"),
            user(T0 + 12, "never answered", cwd),
        ], raw_tail='{"type":"user","timestamp":"20')       # the live session's half-written line
        turns, more = claude_run.history_turns(self.folder, T0 + 100)
        self.assertFalse(more)
        self.assertEqual([(x["you"], x["kind"], x["reply"]) for x in turns], [
            ("first question", "owner", "the answer\n\nsecond block"),
            ("check it", "scheduled", "checked"),
            ("hello again", "owner", ""),
            ("The owner left 1 sticky note on your page (note 1). Handle each one.\n\nNote 1. x", "owner", ""),
            ("(Automatic message from the DirAI server, not the owner.) The jobs ...", "system", ""),
            ("typed in a terminal", "terminal", ""),
            ("never answered", "owner", "")])

    def test_selection_and_notes_folded(self):
        """As the live chat shows them: the owner's words, the selection and sticky notes apart
        (the panel folds them), the server's words to the agent gone."""
        from agent_prompts import fresh_prompt, notes_prompt, selection_prompt, QUEUED_PROMPT
        sel = {"text": "line one\n\nline three", "heading": "Why R(E) is spiky", "lines": [234, 236]}
        filesel = {"text": "echo two", "file": "run.sh", "lines": [2, 2], "near": ["a ", " b"]}
        m = claude_run.owner_message
        self.assertEqual(m("(The owner undid or redid some of your latest changes to index.html; re-read it before "
                           "editing.)\n\n" + selection_prompt(sel, "have you proved this?")),
                         {"kind": "owner", "text": "have you proved this?", "selection": sel})
        self.assertEqual(m(selection_prompt(filesel, "say three")),
                         {"kind": "owner", "text": "say three",
                          "selection": {"text": "echo two", "file": "run.sh", "lines": [2, 2]}})
        notes = notes_prompt([(1, sel, "fix this", []), (2, {"text": "Rates", "heading": "H"}, "",
                                                         [{"who": "agent", "text": "done", "time": "t"}])],
                             selection_prompt(filesel, "and this"))
        self.assertEqual(m(notes), {"kind": "owner", "text": "and this",
                                    "selection": {"text": "echo two", "file": "run.sh", "lines": [2, 2]},
                                    "notes": [{"n": 1, "text": sel["text"], "note": "fix this"},
                                              {"n": 2, "text": "Rates", "note": ""}]})
        req = notes_prompt([(3, None, {"n": 3, "from": "x/y", "note": "your rate?", "text": "R=5"}, [])], "")
        self.assertEqual(m(req)["notes"], [{"n": 3, "text": "", "note": "your rate?", "from": "x/y"}])
        thread = [{"role": "user", "time": "t", "text": "old"}, {"role": "claude", "time": "t", "text": "old reply"}]
        self.assertEqual(m(fresh_prompt(thread, selection_prompt(sel, "new")))["text"], "new")
        queued = QUEUED_PROMPT % (2, "1) " + selection_prompt(sel, "first") + "\n\n2) " + notes_prompt(
            [(4, sel, "n4", [])], "second"))
        self.assertEqual(m(queued), {"kind": "owner", "text": "1) first\n\n2) second [sticky notes 4]"})

    def test_seam_paging_and_owner(self):
        other = os.path.join(self.tmp.name, "tree", "a_b")
        self.write("s1", [x for i in range(25) for x in (user(T0 + 10 * i, "q%d" % i, self.folder),
                                                          reply(T0 + 10 * i + 5, "r%d" % i, "m%d" % i, self.folder))])
        # a New chat: a later session of the same folder; and one that started in the look-alike folder
        self.write("s2", [user(T0 + 1000, "after new chat", self.folder), reply(T0 + 1001, "r new", "n1", self.folder)])
        self.write("s3", [user(T0 + 5, "not mine", other), user(T0 + 6, "cd later", self.folder)])
        # the thread starts at turn 24's reply: its question is older, its reply already shown
        turns, more = claude_run.history_turns(self.folder, T0 + 245, known=["r24"])
        self.assertTrue(more)
        self.assertEqual([x["you"] for x in turns], ["q%d" % i for i in range(5, 25)])
        self.assertEqual((turns[-1]["reply"], turns[-1]["shown"]), ("", True))
        turns2, more2 = claude_run.history_turns(self.folder, turns[0]["t"])
        self.assertFalse(more2)
        self.assertEqual([x["you"] for x in turns2], ["q%d" % i for i in range(5)])
        self.assertEqual([x["you"] for x in claude_run.history_turns(self.folder, T0 + 2000)[0]][-1], "after new chat")
        self.assertEqual(claude_run.history_turns(os.path.join(self.tmp.name, "nowhere"), T0 + 2000), ([], False))


class HistoryEndpointTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = util.new_tree("history-" + self.id().rsplit(".", 1)[1])
        self.proj = os.path.join(self.tmp.name, "projects")
        util.write(os.path.join(self.root, "p", "index.html"), "<html><body>p</body></html>")
        p = mock.patch.object(claude_run, "TRANSCRIPTS", self.proj)
        p.start()
        self.addCleanup(p.stop)
        claude_run._first_cwd.clear()
        import agents
        self.rv = agents.Agents(self.root)
        self.rv.hold_until, self.rv.hold_reason = 4e9, "test hold"
        self.addCleanup(lambda: self.rv.timer and self.rv.timer.cancel())

    def test_page_before_the_thread(self):
        folder = os.path.realpath(os.path.join(self.root, "p"))
        os.makedirs(os.path.join(self.proj, "x"))
        with open(os.path.join(self.proj, "x", "s.jsonl"), "w") as f:
            for i in range(3):
                f.write(json.dumps(user(T0 + 10 * i, "q%d" % i, folder)) + "\n")
                f.write(json.dumps(reply(T0 + 10 * i + 1, "r%d" % i, "m%d" % i, folder)) + "\n")
        seam = datetime.datetime.fromtimestamp(T0 + 20).strftime("%Y-%m-%d %H:%M:%S")   # q2's time: shown already
        with open(os.path.join(self.root, "www", "agents.json"), "w") as f:
            json.dump({"p": {"thread": [{"role": "user", "time": seam, "text": "q2"},
                                        {"role": "claude", "time": seam, "text": "r2"}]}}, f)
        got = self.rv.history("p")
        self.assertEqual([(x["you"], x["reply"]) for x in got["turns"]], [("q0", "r0"), ("q1", "r1")])
        self.assertEqual((got["more"], got["before"]), (False, T0))
        self.assertEqual(self.rv.history("p", T0 + 5)["turns"][0]["you"], "q0")
        self.assertEqual(self.rv.history("nobody")["turns"], [])


class HistoryBrowserTest(unittest.TestCase):
    def test_scroll_up(self):
        from tests.test_highlights import node_path
        np = node_path()
        if np is None:
            self.skipTest("needs node and playwright")
        run = subprocess.run(["node", os.path.join(os.path.dirname(os.path.abspath(__file__)), "history.js")],
                             env=dict(os.environ, NODE_PATH=np), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             universal_newlines=True, timeout=120)
        if "Executable doesn't exist" in run.stdout + run.stderr:
            self.skipTest("needs Playwright's chromium")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
