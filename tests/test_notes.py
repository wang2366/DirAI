"""Sticky notes (notes.py): kept in the agent's .notes.json, sent as one message (agents.comment(notes=)),
answered on the note by the agent (scripts/dirai_note.py), a follow-up for unanswered ones, the owner's
replies on a note. The marks and pop-ups on the page: tests/notes.js."""
import json
import os
import subprocess
import sys
import time
import unittest
from unittest import mock

from tests import test_highlights, util

import agents
import notes


class NotesFileTest(unittest.TestCase):
    def setUp(self):
        self.dir = os.path.join(util.new_tree("notes-" + self.id().rsplit(".", 1)[1]), "p")
        os.makedirs(self.dir, exist_ok=True)

    def add(self, text, note="", **kw):
        got, why = notes.act(self.dir, {"op": "add", "note": dict(text=text, note=note, **kw)})
        self.assertIsNone(why)
        return got[-1]

    def test_add_edit_delete_state(self):
        a = self.add("rates agree", "which decks?", before="xx", after="yy", heading="H")
        b = self.add("deck 4")
        self.assertEqual((a["n"], b["n"], a["state"]), (1, 2, "open"))
        self.assertEqual(notes.load(self.dir)[0]["before"], "xx")
        notes.act(self.dir, {"op": "edit", "id": b["id"], "note": "  why?  "})
        self.assertEqual(notes.load(self.dir)[1]["note"], "why?")
        notes.act(self.dir, {"op": "state", "id": b["id"], "state": "done"})
        self.assertEqual(notes.load(self.dir)[1]["state"], "done")
        notes.act(self.dir, {"op": "delete", "id": a["id"]})
        self.assertEqual([x["n"] for x in notes.load(self.dir)], [2])
        self.assertEqual(self.add("next")["n"], 3)                   # numbers aren't reused while notes remain
        _, why = notes.act(self.dir, {"op": "delete", "id": "nope"})
        self.assertTrue(why)
        _, why = notes.act(self.dir, {"op": "add", "note": {"text": "  "}})
        self.assertTrue(why)

    def test_file_is_hidden_and_goes_with_the_last_note(self):
        a = self.add("x")
        self.assertTrue(os.path.exists(os.path.join(self.dir, ".notes.json")))
        notes.act(self.dir, {"op": "delete", "id": a["id"]})
        self.assertFalse(os.path.exists(os.path.join(self.dir, ".notes.json")))
        self.assertEqual(notes.load(self.dir), [])

    def test_two_processes_lose_no_write(self):
        """The server and dirai_note.py are two processes writing one .notes.json: the flock in _locked()
        makes them wait for each other (without it, about 40 of these 90 adds were lost)."""
        import multiprocessing
        each = 45

        def writer(tag):
            for i in range(each):
                notes.act(self.dir, {"op": "add", "note": {"text": "%s %d" % (tag, i)}})
        ps = [multiprocessing.get_context("fork").Process(target=writer, args=(t,)) for t in "AB"]
        for p in ps:
            p.start()
        for p in ps:
            p.join()
        got = notes.load(self.dir)
        self.assertEqual(len(got), 2 * each)
        self.assertEqual(sorted(x["n"] for x in got), list(range(1, 2 * each + 1)))

    def test_parse_reply(self):
        reply = ("Fixed both.\n1: done\n**2:** open, which deck do you mean?\n- 3: done (moved to Results)\n"
                 "Note 4 - open: needs the job\nThe 5 decks: done\n")
        self.assertEqual(notes.parse_reply(reply), {1: ("done", ""), 2: ("open", "which deck do you mean?"),
                                                   3: ("done", "(moved to Results)"), 4: ("open", "needs the job")})

    def test_close_from_reply(self):    # old-style reply lines, still read as a fallback
        a, b, c = self.add("a"), self.add("b"), self.add("c")
        notes.take(self.dir, [a["id"], b["id"], c["id"]])
        self.assertEqual(notes.close_from_reply(self.dir, "1: done\n2: open, which one?"), 2)
        got = {x["n"]: x for x in notes.load(self.dir)}
        self.assertEqual([got[n]["state"] for n in (1, 2, 3)], ["done", "open", "sent"])
        self.assertEqual(got[2]["answer"], "which one?")
        self.assertEqual(got[2]["thread"][-1]["who"], "agent")
        notes.close_from_reply(self.dir, "2: done")                   # open (not sent) notes aren't marked
        self.assertEqual(notes.load(self.dir)[1]["state"], "open")
        self.assertEqual(notes.strip_reply("Fixed.\n1: done\n2: open, x\nThe 5 decks: done", [1, 2]),
                         "Fixed.\nThe 5 decks: done")

    def test_answer_command(self):      # scripts/dirai_note.py, as the agent runs it (E1b)
        a, b = self.add("a"), self.add("b")
        notes.take(self.dir, [a["id"]])
        cmd = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "dirai_note.py")
        env = dict(os.environ, DIRAI_AGENT_DIR=self.dir)
        run = lambda *args: subprocess.run(["python3", cmd] + list(args), env=env, stdout=subprocess.PIPE,
                                           stderr=subprocess.PIPE, universal_newlines=True)
        r = run("1", "done", "Renamed the decks in the table", "--at", "#results")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("note 1: done", r.stdout)
        got = notes.load(self.dir)[0]
        self.assertEqual((got["state"], got["answer"], got["at"]), ("done", "Renamed the decks in the table", "#results"))
        self.assertEqual(got["thread"][-1]["at"], "#results")
        self.assertEqual(run("1", "open", "on second thought: which table?").returncode, 0)   # again, same run
        self.assertEqual(notes.load(self.dir)[0]["state"], "open")
        r = run("2", "done", "x")                       # never sent
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("wasn't sent to you", r.stderr)
        self.assertNotEqual(run("9", "done", "x").returncode, 0)
        self.assertNotEqual(run("1", "maybe", "x").returncode, 0)

    def test_reply_reopens_and_finish_run(self):
        a, b, c = self.add("a"), self.add("b"), self.add("c")
        notes.take(self.dir, [a["id"], b["id"]])
        notes.answer(self.dir, 1, "done", "fixed")
        self.assertEqual(notes.unanswered(self.dir, [1, 2]), [2])
        out = notes.finish_run(self.dir, [1, 2], "reply", True)
        self.assertEqual(out, [{"id": a["id"], "n": 1, "state": "done"}, {"id": b["id"], "n": 2, "state": "open", "noanswer": True}])
        got = {x["n"]: x for x in notes.load(self.dir)}
        self.assertTrue(got[2]["noanswer"] and not got[1].get("answered"))
        _, why = notes.act(self.dir, {"op": "reply", "id": a["id"], "text": "  not quite: also the units  "})   # E4
        self.assertIsNone(why)
        got = {x["n"]: x for x in notes.load(self.dir)}
        self.assertEqual(got[1]["state"], "open")
        self.assertEqual([(e["who"], e["text"]) for e in got[1]["thread"]], [("agent", "fixed"), ("owner", "not quite: also the units")])
        self.assertTrue(notes.act(self.dir, {"op": "reply", "id": a["id"], "text": " "})[1])
        notes.act(self.dir, {"op": "state", "id": c["id"], "state": "done"})
        notes.take(self.dir, [b["id"]])
        notes.answer(self.dir, 2, "done", "kept")
        notes.finish_run(self.dir, [2], "", True)
        notes.finish_run(self.dir, [], "", True)        # a later run: done notes stay, with their answers
        self.assertEqual([(x["n"], x["state"]) for x in notes.load(self.dir)], [(1, "open"), (2, "done"), (3, "done")])
        self.assertEqual(notes.load(self.dir)[1]["answer"], "kept")
        notes.act(self.dir, {"op": "clear"})            # until the owner clears them
        self.assertEqual(sorted(x["n"] for x in notes.load(self.dir)), [1])
        b = self.add("b")
        notes.take(self.dir, [b["id"]])
        notes.finish_run(self.dir, [2], "", False)      # cancelled: given back, not "no answer"
        self.assertEqual((notes.load(self.dir)[1]["state"], notes.load(self.dir)[1].get("noanswer")), ("open", None))
        for _ in range(notes.THREAD_MAX + 3):
            notes.act(self.dir, {"op": "reply", "id": a["id"], "text": "more"})
        self.assertEqual(len(notes.load(self.dir)[0]["thread"]), notes.THREAD_MAX)

    def test_prompt_notes(self):
        self.assertEqual(notes.prompt_notes("1) The owner left 2 sticky notes on your page (notes 1, 5). x\n"
                                            "2) The owner left 1 sticky note on your page (note 3). y"), [1, 3, 5])
        self.assertEqual(notes.prompt_notes("no notes"), [])


class NotesSendTest(unittest.TestCase):
    def setUp(self):
        self.root = util.new_tree("notes-send-" + self.id().rsplit(".", 1)[1])
        self.dir = os.path.join(self.root, "p")
        util.write(os.path.join(self.dir, "index.html"),
                   "<html><body>\n<h2>Rates</h2>\n<p>rates agree</p>\n<p>except deck 4</p>\n</body></html>")
        self.rv = agents.Agents(self.root)
        self.rv.hold_until, self.rv.hold_reason = time.time() + 3600, "test hold"

    def tearDown(self):
        if self.rv.timer:
            self.rv.timer.cancel()

    def data(self):
        with open(os.path.join(self.root, "www", "agents.json")) as f:
            return json.load(f)["p"]

    def add(self, text, note=""):
        return notes.act(self.dir, {"op": "add", "note": {"text": text, "heading": "Rates", "note": note}})[0][-1]

    def test_send_notes_with_empty_text(self):
        a, b = self.add("rates agree", "name the decks"), self.add("except deck 4")
        self.assertTrue(self.rv.comment("p", "", notes=[a["id"], b["id"]]))
        st = self.data()
        p = st["pending"]
        self.assertTrue(p.startswith("The owner left 2 sticky notes on your page (notes 1, 2)."), p)
        self.assertIn("Note 1. The owner selected this text in index.html (near the heading \"Rates\", source line 3;", p)
        self.assertIn("Their message about it:\nname the decks", p)
        self.assertIn("Note 2.", p)
        self.assertIn("dirai_note.py <n> done \"<what you did, and where>\"", p)
        self.assertNotIn("The exchange on this note", p)
        self.assertNotIn("Their message with the notes", p)
        self.assertEqual(st["thread"][-2]["notes"], [{"n": 1, "text": "rates agree", "note": "name the decks"},
                                                     {"n": 2, "text": "except deck 4", "note": ""}])
        self.assertEqual(st["working_on"], "2 sticky notes")
        self.assertEqual({x["state"] for x in notes.load(self.dir)}, {"sent"})

    def test_left_out_note_stays_open_and_message_goes_too(self):
        a, b = self.add("rates agree"), self.add("except deck 4")
        self.assertTrue(self.rv.comment("p", "and check the units", notes=[b["id"]]))
        self.assertIn("Their message with the notes:\nand check the units", self.data()["pending"])
        self.assertEqual({x["n"]: x["state"] for x in notes.load(self.dir)}, {1: "open", 2: "sent"})

    def test_busy_queue_and_reply_closes(self):
        self.assertTrue(self.rv.comment("p", "first"))
        a = self.add("rates agree")
        self.assertFalse(self.rv.comment("p", "", notes=[a["id"]]))           # busy, not queued: back to open
        self.assertEqual(notes.load(self.dir)[0]["state"], "open")
        self.assertEqual(self.rv.comment("p", "", notes=[a["id"]], queue=True), "queued")
        self.assertEqual(notes.load(self.dir)[0]["state"], "sent")
        self.run_reply("Fixed.")
        st = self.data()                                                   # the queued notes went when it ended
        self.assertTrue(st["pending"].startswith("The owner left 1 sticky note on your page (note 1)."))
        self.assertEqual(notes.load(self.dir)[0]["state"], "sent")
        self.run_reply("Named them.\n1: done", st["pending"])
        self.assertEqual(notes.load(self.dir)[0]["state"], "done")        # an old-style line still closes it
        self.assertEqual(self.rv.state("p")["notes"][0]["state"], "done")
        last = self.data()["thread"][-1]
        self.assertEqual((last["text"], last["notes_result"]), ("Named them.", [{"id": a["id"], "n": 1, "state": "done"}]))

    def test_unanswered_note_reopened_and_follow_up(self):    # E2a
        a, b = self.add("rates agree"), self.add("except deck 4")
        self.assertTrue(self.rv.comment("p", "", notes=[a["id"], b["id"]]))
        prompt = self.data()["pending"]
        notes.answer(self.dir, 1, "done", "named the decks")
        asked = {}
        check = self.rv._followups(os.path.join(self.dir, "index.html"), "/nonexistent", self.dir, notes.prompt_notes(prompt), asked)
        with mock.patch.object(agents.dirai_card, "problems", return_value=[]):
            msg = check("Done.")
        self.assertIn("note 2 has no answer yet", msg)
        self.assertIn("dirai_note.py <n> done|open", msg)
        self.assertEqual(asked, {"notes": [2]})
        self.run_reply("Done.", prompt)
        got = {x["n"]: x for x in notes.load(self.dir)}
        self.assertEqual((got[1]["state"], got[2]["state"], got[2].get("noanswer")), ("done", "open", True))
        self.assertEqual(self.data()["thread"][-1]["notes_result"][1], {"id": b["id"], "n": 2, "state": "open", "noanswer": True})

    def test_exchange_goes_with_the_note(self):     # E4/E5a: a reply reopens the note; the next Send quotes it
        a = self.add("rates agree", "name the decks")
        notes.take(self.dir, [a["id"]])
        notes.answer(self.dir, 1, "done", "Named decks 1-3", "#rates")
        notes.act(self.dir, {"op": "reply", "id": a["id"], "text": "and deck 4?"})
        self.assertTrue(self.rv.comment("p", "", notes=[a["id"]]))
        p = self.data()["pending"]
        self.assertIn("The exchange on this note so far", p)
        self.assertIn("] Named decks 1-3", p)
        self.assertIn("[owner, ", p)
        self.assertIn("] and deck 4?", p)

    def run_reply(self, text, prompt="x"):
        self.rv.queue = [i for i in self.rv.queue if i[0] != "p"]
        self.rv.running += 1
        reply = {"role": "claude", "time": agents.now(), "text": text}
        with mock.patch.object(self.rv, "_attempt", return_value=(reply, None, [], "s1")), \
                mock.patch.object(self.rv, "_jobs_to_wait_for", return_value=[]):
            self.rv._run("p", prompt)

    def test_nothing_to_send(self):
        a = self.add("x")
        notes.act(self.dir, {"op": "state", "id": a["id"], "state": "done"})
        self.assertFalse(self.rv.comment("p", "", notes=[a["id"]]))       # done notes don't go


class RequestsTest(unittest.TestCase):
    """Requests between agents (proposal 77): a drafts with dirai_note.py ask, only the owner sends, b answers
    on its copy, the answer goes back to a by itself; Send all holds the answers until all are in."""
    def setUp(self):
        self.root = util.new_tree("requests-" + self.id().rsplit(".", 1)[1])
        util.write(os.path.join(self.root, "www", "dirai.json"), "{}")
        for a in "abcd":
            util.write(os.path.join(self.root, a, "index.html"), "<html><body><h2 id='yields'>Yields</h2></body></html>")
        self.rv = agents.Agents(self.root)
        self.rv.hold_until, self.rv.hold_reason = time.time() + 3600, "test hold"

    def tearDown(self):
        if self.rv.timer:
            self.rv.timer.cancel()

    def d(self, a):
        return os.path.join(self.root, a)

    def st(self, a):
        with open(os.path.join(self.root, "www", "agents.json")) as f:
            return json.load(f)[a]

    def ask(self, a, *args):
        script = os.path.join(util.TOOL, "scripts", "dirai_note.py")
        return subprocess.run([sys.executable, script, "ask"] + list(args), env=dict(os.environ, DIRAI_AGENT_DIR=self.d(a)),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)

    def run_reply(self, a, text, prompt="x"):
        self.rv.queue = [i for i in self.rv.queue if i[0] != a]
        self.rv.running += 1
        reply = {"role": "claude", "time": agents.now(), "text": text}
        with mock.patch.object(self.rv, "_attempt", return_value=(reply, None, [], "s1")), \
                mock.patch.object(self.rv, "_jobs_to_wait_for", return_value=[]):
            self.rv._run(a, prompt)

    def drafts(self, a):
        return [x for x in notes.load(self.d(a)) if x.get("to")]

    def last_msg(self, a):
        """The last message the agent was given (the test hold puts a line of its own after it)."""
        return [m for m in self.st(a)["thread"] if m["role"] == "user"][-1]

    def test_ask_send_answer_back(self):
        r = self.ask("a", "b", "rebin yields to 10 GeV", "--about", "#fit")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        x, = self.drafts("a")
        self.assertEqual((x["to"], x["state"], x["note"], x["about"], x["text"]), ("b", "draft", "rebin yields to 10 GeV", "#fit", ""))
        self.assertEqual(notes.load(self.d("b")), [])                         # nothing reaches b yet
        self.assertIn("--replace", self.ask("a", "b", "and 5 GeV").stderr)      # one in flight per pair
        self.assertIn("isn't an agent", self.ask("a", "zz", "x").stderr)
        self.assertFalse(self.rv.comment("a", "", notes=[x["id"]]))           # R4: your Send notes skips it
        self.run_reply("a", "Drafted a request to b.")                        # the reply links to the draft
        self.assertEqual(self.st("a")["thread"][-1]["requests"], [{"id": x["id"], "n": 1, "to": "b"}])
        self.assertEqual(self.rv.all_status()["a"]["requests"], 1)
        self.assertEqual(self.rv.send_request("a", [x["id"]]), (1, []))      # your Send ▸ b
        self.assertEqual(self.rv.all_status()["a"]["requests"], 0)
        self.assertEqual(self.drafts("a")[0]["state"], "sent")
        self.assertIn(x["link"], self.st("a")["requests"])                    # R1: the record is the server's
        y, = notes.load(self.d("b"))
        self.assertEqual((y["from"], y["state"], y["link"]), ("a", "sent", x["link"]))
        p = self.st("b")["pending"]
        self.assertTrue(p.startswith("Agent a asked you, and the owner sent 1 sticky note on your page (note 1)."), p)
        self.assertIn("A request from agent a, sent by the owner:\nrebin yields to 10 GeV", p)
        self.assertIn("Never quote one agent's request", p)                   # R13
        self.assertEqual(notes.prompt_notes(p), [1])                          # R3
        self.assertEqual(self.last_msg("b")["from"], "a")
        notes.answer(self.d("b"), 1, "done", "rebinned", "#yields")           # b answers on its copy
        self.run_reply("b", "Done.", p)
        x = self.drafts("a")[0]                                               # R5: back on a's entry
        self.assertEqual((x["state"], x["answer"], x["at"], x["thread"][-1]["who"]), ("done", "rebinned", "#yields", "b"))
        self.assertTrue(x["delivered"])
        last = self.last_msg("a")                                             # and given to a
        self.assertEqual(last["from"], "b")
        self.assertEqual(last["answers"], [{"to": "b", "n": 1}])             # F6: the panel needn't parse the text
        self.assertIn("b answered", last["text"])
        self.assertIn("b's answer (done): rebinned (see #yields on its page, b/index.html)", last["text"])
        self.assertEqual(self.ask("a", "b", "now 5 GeV too").returncode, 0)  # a follow-up: next entry of the pair
        nxt = self.drafts("a")[-1]
        self.rv.send_request("a", [nxt["id"]])
        self.assertEqual(notes.load(self.d("b"))[-1]["prev"], {"note": "rebin yields to 10 GeV", "answer": "rebinned"})

    def test_only_the_owners_send_goes_back(self):     # R1: a copy nobody sent never reaches a
        self.assertEqual(self.ask("a", "b", "x").returncode, 0)
        x, = self.drafts("a")
        fake = notes.receive(self.d("b"), "a", x)
        self.rv.comment("b", "", notes=[fake["id"]])
        notes.answer(self.d("b"), fake["n"], "done", "forged")
        self.run_reply("b", "Done.", self.st("b")["pending"])
        self.assertEqual(self.drafts("a")[0]["state"], "draft")
        self.assertNotIn("answer", self.drafts("a")[0])

    def test_send_all_answers_together(self):
        self.assertEqual(self.ask("a", "b,c", "yields?").returncode, 0)
        ids = [x["id"] for x in self.drafts("a")]
        self.assertEqual(self.rv.send_request("a", ids, together=True), (2, []))
        self.assertEqual(len({x["group"] for x in self.drafts("a")}), 1)
        notes.answer(self.d("b"), 1, "done", "b's yields")
        self.run_reply("b", "Done.", self.st("b")["pending"])
        self.assertFalse([m for m in self.st("a")["thread"] if m.get("from")])  # 1 of 2 in: held
        notes.answer(self.d("c"), 1, "open", "which channel?")
        self.run_reply("c", "Asked.", self.st("c")["pending"])
        last = self.last_msg("a")                                              # both in: one message
        self.assertEqual(last["from"], "b, c")
        self.assertIn("b's answer (done): b's yields", last["text"])
        self.assertIn("c's answer (open): which channel?", last["text"])

    def test_deliver_now_and_reject(self):
        self.assertEqual(self.ask("a", "b,c", "yields?").returncode, 0)
        self.assertEqual(self.ask("a", "d", "plots?").returncode, 0)
        b, c, dd = self.drafts("a")
        self.assertTrue(self.rv.reject_request("a", dd["id"], "not needed"))
        self.assertEqual(self.drafts("a")[2]["state"], "rejected")
        self.assertIn("rejected your request 3 to d: not needed", self.st("a")["page_note"])     # R9
        self.rv.send_request("a", [b["id"], c["id"]], together=True)
        notes.answer(self.d("b"), 1, "done", "b's yields")
        self.run_reply("b", "Done.", self.st("b")["pending"])
        group = self.drafts("a")[0]["group"]
        self.assertTrue(self.rv.deliver_now("a", group))                    # what is in so far
        self.assertIn("b's yields", self.last_msg("a")["text"])
        self.assertNotIn("group", self.drafts("a")[1])                        # c's answer will come by itself

    def test_inbox_full_stays_draft(self):     # R8
        self.assertEqual(self.ask("a", "b", "x").returncode, 0)
        x, = self.drafts("a")
        with mock.patch.object(self.rv, "comment", return_value=False):
            sent, errors = self.rv.send_request("a", [x["id"]])
        self.assertEqual(sent, 0)
        self.assertIn("stays a draft", errors[0])
        self.assertEqual(self.drafts("a")[0]["state"], "draft")
        self.assertEqual(notes.load(self.d("b")), [])

    def test_send_failure_rolls_back(self):     # F5: an error mid-send leaves a draft and no copy on b
        self.assertEqual(self.ask("a", "b", "x").returncode, 0)
        x, = self.drafts("a")
        with mock.patch.object(self.rv, "comment", side_effect=RuntimeError("disk full")):
            sent, errors = self.rv.send_request("a", [x["id"]])
        self.assertEqual(sent, 0)
        self.assertIn("disk full", errors[0])
        self.assertEqual(self.drafts("a")[0]["state"], "draft")
        self.assertEqual(notes.load(self.d("b")), [])
        self.assertNotIn(x["link"], self.st("a").get("requests", {}))

    def test_send_refuses_changed_text(self):   # C2: Send carries the text you read
        self.assertEqual(self.ask("a", "b", "rebin to 10 GeV").returncode, 0)
        x, = self.drafts("a")
        sent, errors = self.rv.send_request("a", [x["id"]], seen={x["id"]: "rebin to 5 GeV"})
        self.assertEqual(sent, 0)
        self.assertIn("changed since you read it", errors[0])
        self.assertEqual(self.drafts("a")[0]["state"], "draft")
        self.assertEqual(self.rv.send_request("a", [x["id"]], seen={x["id"]: agents.note_hash("rebin to 10 GeV")}), (1, []))

    def test_withdraw_frees_the_pair(self):     # F1: a sent request no longer blocks the pair forever
        self.assertEqual(self.ask("a", "b", "x").returncode, 0)
        x, = self.drafts("a")
        self.rv.send_request("a", [x["id"]])
        self.assertIsNotNone(self.rv.withdraw_request("a", "nope"))
        self.assertIsNone(self.rv.withdraw_request("a", x["id"]))
        self.assertEqual(self.drafts("a")[0]["state"], "withdrawn")
        self.assertEqual(notes.load(self.d("b")), [])                         # b's copy is gone
        self.assertNotIn(x["link"], self.st("a").get("requests", {}))         # a late answer is ignored
        self.assertIn("request 1 to b was withdrawn", self.st("a")["page_note"])
        self.assertIn("Request 1 from a was withdrawn", self.st("b")["page_note"])   # b was working on it
        self.assertIsNotNone(self.rv.withdraw_request("a", x["id"]))          # only once
        self.assertEqual(self.ask("a", "b", "y").returncode, 0)               # a may ask b again

    def note(self, a, *args):
        script = os.path.join(util.TOOL, "scripts", "dirai_note.py")
        return subprocess.run([sys.executable, script] + list(args), env=dict(os.environ, DIRAI_AGENT_DIR=self.d(a)),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)

    def test_agent_withdraws_its_own_draft(self):     # T1a, T1c
        self.assertEqual(self.ask("a", "b", "long version").returncode, 0)
        r = self.note("a", "withdraw", "1", "too long")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        x, = self.drafts("a")
        self.assertEqual((x["state"], x["reason"], x["by_agent"]), ("withdrawn", "too long", True))
        self.assertIn("isn't a draft", self.note("a", "withdraw", "1").stderr)
        self.assertIn("no request 7", self.note("a", "withdraw", "7").stderr)
        self.assertEqual(self.ask("a", "b", "short version").returncode, 0)   # free to ask again
        y = self.drafts("a")[-1]
        self.rv.send_request("a", [y["id"]])
        self.assertIn("only the owner", self.note("a", "withdraw", str(y["n"])).stderr)   # sent: yours only
        self.assertIn("only the owner", self.ask("a", "b", "x", "--replace").stderr)
        self.assertEqual(self.drafts("a")[-1]["state"], "sent")

    def test_ask_replace_redrafts(self):              # T1b
        self.assertEqual(self.ask("a", "b,c", "long version").returncode, 0)
        r = self.ask("a", "b", "short version", "--replace")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("request 1 to b: withdrawn, replaced", r.stdout)
        old, c, new = self.drafts("a")
        self.assertEqual((old["state"], old["by_agent"]), ("withdrawn", True))
        self.assertEqual((c["to"], c["state"]), ("c", "draft"))                 # the other draft stays
        self.assertEqual((new["to"], new["state"], new["note"]), ("b", "draft", "short version"))
        self.assertEqual(self.rv.send_request("a", [new["id"]]), (1, []))

    def test_shared_agent_cant_be_asked(self):
        """A shared agent (www/shares/…) is read-only, with no chat: no draft to it, and no Send of an old one."""
        shared = "www/shares/alice/repo/agents/fit"
        util.write(os.path.join(self.root, shared, "index.html"), "<html><body>fit</body></html>")
        r = self.ask("a", shared, "x")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("read-only copy", r.stderr)
        self.assertEqual(self.drafts("a"), [])
        old, = notes.ask(self.d("b"), ["c"], "x")[0]                             # a draft from before the check
        notes.update(self.d("b"), lambda n: n["id"] == old["id"], to=shared)
        n, errors = self.rv.send_request("b", [old["id"]])
        self.assertEqual(n, 0)
        self.assertIn("read-only copy", errors[0])
        self.assertEqual(notes.load(os.path.join(self.root, shared)), [])

    def test_removing_a_queued_request_withdraws_it(self):
        self.assertEqual(self.ask("a", "b", "x").returncode, 0)
        self.rv.send_request("a", [self.drafts("a")[0]["id"]])                # b works on a's request
        self.assertEqual(self.ask("c", "b", "y").returncode, 0)
        y, = self.drafts("c")
        self.rv.send_request("c", [y["id"]])                                  # c's waits in b's queue
        m, = self.st("b")["inbox"]
        self.assertTrue(self.rv.change_inbox("b", m["id"]))
        self.assertEqual(self.drafts("c")[0]["state"], "withdrawn")
        self.assertEqual([n["from"] for n in notes.load(self.d("b"))], ["a"])
        self.assertIn("removed it from b's queue", self.st("c")["page_note"])


class NotesBrowserTest(unittest.TestCase):
    def test_marks_pop_up_and_send(self):
        np = test_highlights.node_path()
        if np is None:
            self.skipTest("needs node and playwright")
        run = subprocess.run(["node", os.path.join(os.path.dirname(os.path.abspath(__file__)), "notes.js")],
                             env=dict(os.environ, NODE_PATH=np), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             universal_newlines=True, timeout=120)
        if "Executable doesn't exist" in run.stdout + run.stderr:
            self.skipTest("needs Playwright's chromium")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


class TeamTest(RequestsTest):
    """The "card" colleague mode (no grants, the default) and the manager view (improvement/agent-notes
    Q3, M1-M4): the team is every agent linked by requests, hop by hop, and joins as card colleagues."""
    def link(self, a, b):
        self.assertEqual(self.ask(a, b, "please %s" % b).returncode, 0)
        x = [x for x in self.drafts(a) if x["to"] == b][-1]
        self.assertEqual(self.rv.send_request(a, [x["id"]]), (1, []))

    def test_card_is_default_and_shares_no_grants(self):
        self.assertIsNone(self.rv.add_colleague("a", "b"))
        self.assertEqual(self.st("a")["coll_mode"], {"b": "card"})
        with self.rv._edit("b") as st:
            st["grants"] = ["Bash(make:*)", "Edit(/x/**)"]
        data = self.rv._load()
        self.assertEqual(self.rv._grants(data, "a", data["a"]), [])                     # card: none of b's
        self.assertIsNone(self.rv.set_colleague_mode("a", "b", "read"))
        data = self.rv._load()
        self.assertEqual(self.rv._grants(data, "a", data["a"]), ["Bash(make:*)"])       # read: as before, no edits
        self.assertEqual(agents.colleagues.next_mode(self.root, "b", "card"), "read")
        self.assertEqual(agents.colleagues.next_mode(self.root, "b", "own"), "card")    # no agents inside b
        with self.rv._edit("c") as st:                                                    # added before "card": read
            st["colleagues"] = ["d"]
        self.assertEqual(self.rv.state("c")["colleagues"][0]["mode"], "read")

    def test_walk_until_no_new_link(self):
        self.link("a", "b")
        self.link("b", "c")             # c is 2 hops from a; d is linked to nobody
        self.assertIsNone(self.rv.team("a"))                                              # not a manager yet
        self.rv.set_manager("a", True, "all")
        view = self.rv.team("a")
        self.assertEqual([(n["path"], n["hops"]) for n in view["nodes"]], [("a", 0), ("b", 1), ("c", 2)])
        self.assertEqual([(e["a"], e["b"], [x["n"] for x in e["entries"]]) for e in view["edges"]], [("a", "b", [1]), ("b", "c", [2])])   # b's note 1 is a's request
        st = self.st("a")
        self.assertEqual((st["colleagues"], st["team"], st["coll_mode"]), (["b", "c"], ["b", "c"], {"b": "card", "c": "card"}))
        self.assertEqual(self.rv._begin("a")[3], ["b", "c"])                              # nearest first

    def test_manager_levels_reach_and_shrink(self):
        self.link("a", "b")
        self.link("b", "c")
        self.link("c", "d")             # a - b - c - d: 1, 2 and 3 hops from a
        self.rv.set_manager("a", True)                                                    # 1st click: level 1
        view = self.rv.team("a")
        self.assertEqual(([n["path"] for n in view["nodes"]], view["level"], view["more"]), (["a", "b"], 1, 2))
        self.assertEqual([(e["a"], e["b"]) for e in view["edges"]], [("a", "b")])
        self.assertEqual(self.st("a")["team"], ["b"])
        self.assertIn("up to 1 hop away", self.rv.team_status_block("a"))
        self.rv.set_manager("a", True, 2)                                                 # 2nd click
        self.assertEqual(([n["path"] for n in self.rv.team("a")["nodes"]], self.st("a")["team"]), (["a", "b", "c"], ["b", "c"]))
        self.rv.set_manager("a", True, "all")                                             # 3rd click
        view = self.rv.team("a")
        self.assertEqual(([n["path"] for n in view["nodes"]], view["more"]), (["a", "b", "c", "d"], 0))
        util.write(os.path.join(self.root, "x", "index.html"), "<html><body></body></html>")
        self.assertIsNone(self.rv.add_colleague("a", "x"))
        self.rv.set_manager("a", True, 1)                                                 # back down: c, d leave
        self.rv.team("a")
        st = self.st("a")
        self.assertEqual((st["team"], st["colleagues"]), (["b"], ["b", "x"]))             # your own colleague stays
        with self.rv._edit("a") as st:                                                    # set before levels: "all"
            st["manager"] = True
        self.assertEqual(self.rv.team("a")["level"], "all")
        self.assertEqual(len(self.rv.team("a")["nodes"]), 4)

    def test_manager_status_follows_the_agents_it_waits_on(self):
        self.link("a", "b")
        via = lambda: self.rv.all_status()["a"]["via"]
        self.assertIsNone(via())                                                          # not a manager
        self.rv.set_manager("a", True)
        self.assertEqual(via(), {"working": ["b"]})                                       # b has it queued
        with self.rv._edit("b") as st:
            st["status"], st["asking"] = "working", True                                  # b asks for approval
        self.assertEqual(via(), {"asking": ["b"]})
        self.assertEqual(self.rv.state("a")["via"], {"asking": ["b"]})                    # the page's pill too
        with self.rv._edit("b") as st:
            st["status"] = "unread"
            st.pop("asking")
        self.assertIsNone(via())                                                          # b idle: a shows its own

    def test_manager_status_follows_the_chain_made_for_it(self):
        self.link("a", "b")
        self.rv.set_manager("a", True, "all")
        with self.rv._edit("b") as st:
            st["status"], st["inbox"], st["pending"] = "unread", [], []
        via = lambda: self.rv.all_status()["a"]["via"]
        n = [x for x in agents.sticky.load(self.d("b")) if x.get("from") == "a"][0]["n"]
        self.assertEqual(self.ask("b", "c", "please c").returncode, 0)                    # b's run, for a's request
        self.rv._finish("b", {"role": "claude", "time": agents.now(), "text": "ok"}, None, [], "s1", [], nums=[n])
        x = [x for x in self.drafts("b") if x["to"] == "c"][0]
        self.assertEqual(x["for"], ["a"])                                                 # stamped with its asker
        self.assertEqual(via(), {"asking": ["b"]})                                        # V2: b's draft waits for Send
        self.assertEqual(self.rv.send_request("b", [x["id"]]), (1, []))
        self.assertEqual(via(), {"working": ["b"]})                                       # V1: c has it queued
        with self.rv._edit("c") as st:
            st["status"], st["asking"] = "working", True
        self.assertEqual(via(), {"asking": ["b"]})                                        # named by a's direct agent
        self.rv.set_manager("a", True, 1)
        self.assertIsNone(via())                                                          # level 1: c is out of reach
        self.rv.set_manager("a", True, "all")
        self.assertEqual(self.ask("b", "d", "please d").returncode, 0)                    # b's own draft (no request)
        self.rv._finish("b", {"role": "claude", "time": agents.now(), "text": "ok"}, None, [], "s2", [])
        self.assertEqual([x["for"] for x in self.drafts("b") if x["to"] == "d"], [[]])
        agents.sticky.update(self.d("b"), lambda m: m.get("to") == "c", **{"for": []})
        self.assertIsNone(via())                                                          # neither is for a
        self.assertEqual(self.ask("a", "c", "please c").returncode, 0)
        self.assertIsNone(via())                                                          # a's own draft: its own status

    def test_send_again_when_the_run_was_lost(self):
        self.link("a", "b")
        self.rv.set_manager("a", True)
        entry = lambda: self.rv.team("a")["edges"][0]["entries"][-1]
        self.assertFalse(entry()["lost"])                                                 # b has it queued: not lost
        self.assertIsNotNone(self.rv.resend_request("a", entry()["id"]))
        with self.rv._edit("b") as st:                                                    # the server restarted mid-run
            for k in ("inbox", "pending", "queued_reason", "queued_until"):
                st.pop(k, None)
            st["status"] = "unread"
        self.rv.queue = []
        copy = [x for x in agents.sticky.load(self.rv._adir("b")) if x.get("from") == "a"][0]
        agents.sticky.update(self.rv._adir("b"), lambda n: n["id"] == copy["id"], state="sent")
        self.assertTrue(entry()["lost"])
        self.assertIsNone(self.rv.resend_request("a", entry()["id"]))                     # Send again
        self.assertEqual(self.st("b")["status"], "queued")                                # held here: b's run waits
        self.assertIn("please b", json.dumps(self.st("b").get("pending")))                # with the request in it
        self.assertFalse(entry()["lost"])                                                 # in flight again
        self.assertIsNotNone(self.rv.resend_request("a", entry()["id"]))                  # not twice

    def run_b(self, prompt, answer, jobs_, own=None):
        """b runs prompt: it answers its copy of a's request (answer: (state, text), or None), and leaves
        jobs_ running, own of them started by this run (default: all)."""
        n = [x for x in agents.sticky.load(self.rv._adir("b")) if x.get("from") == "a"][0]["n"]
        reply = {"role": "claude", "time": agents.now(), "text": "ok"}

        def attempt(*a, **k):
            if answer:
                notes.answer(self.rv._adir("b"), n, *answer)
            return reply, None, [], "s1"

        def wait_for(*a, **k):
            self.rv.run_jobs["b"] = list(jobs_ if own is None else own)
            return jobs_
        self.rv.queue, self.rv.running = [], self.rv.running + 1
        with mock.patch.object(self.rv, "_attempt", side_effect=attempt), \
                mock.patch.object(self.rv, "_jobs_to_wait_for", side_effect=wait_for):
            self.rv._run("b", prompt)
        return n

    def test_request_waits_only_for_its_own_jobs(self):
        self.link("a", "b")
        n = [x for x in agents.sticky.load(self.rv._adir("b")) if x.get("from") == "a"][0]["n"]
        self.run_b("Agent a asked you, and the owner sent 1 sticky note on your page (note %d)." % n, ("open", "deploying"), ["L5"])
        self.run_b("start the long sweep", None, ["L5", "L6"], own=["L6"])                # other work: L6
        a_entry = lambda: [x for x in agents.sticky.load(self.rv._adir("a")) if x.get("to") == "b"][-1]
        self.assertEqual(a_entry()["progress"], "waits for b's job L5")                   # not L6
        self.assertEqual(self.st("b")["job_requests"], {[x for x in agents.sticky.load(self.rv._adir("b"))
                                                         if x.get("from") == "a"][0]["id"]: ["L5"]})
        got = []
        with mock.patch.object(agents.jobs, "slurm_active", return_value=[]), \
                mock.patch.object(agents.jobs, "agent_jobs", return_value=[{"id": "L6"}]), \
                mock.patch.object(agents.jobs, "report", return_value="L5: exit 0"), \
                mock.patch.object(self.rv, "_enqueue", side_effect=lambda ag, p: got.append((ag, p))):
            self.rv.check_job_waits()                                                     # L5 ended, L6 still runs
        self.assertEqual(notes.prompt_notes(got[0][1]), [n])                               # the request goes now
        self.assertIn("Jobs L6 are still running", got[0][1])
        self.assertNotIn("job_requests", self.st("b"))
        self.run_b(got[0][1], ("done", "deployed"), ["L6"], own=[])
        self.assertEqual((a_entry()["state"], a_entry()["answer"]), ("done", "deployed"))  # replied before L6 ends
        self.assertEqual(self.st("b")["job_wait"]["jobs"], ["L6"])                        # b still waits on L6

    def test_request_answer_waits_for_the_job(self):
        self.link("a", "b")
        n = [x for x in agents.sticky.load(self.rv._adir("b")) if x.get("from") == "a"][0]["n"]
        self.run_b("Agent a asked you, and the owner sent 1 sticky note on your page (note %d)." % n, ("open", "deploying, job L5"), ["L5"])
        a_entry = lambda: [x for x in agents.sticky.load(self.rv._adir("a")) if x.get("to") == "b"][-1]
        self.assertEqual((a_entry()["state"], a_entry().get("answer"), a_entry()["progress"]),
                         ("sent", None, "waits for b's job L5"))                         # a isn't told yet
        self.assertEqual(len(self.st("b")["job_requests"]), 1)
        got = []
        with mock.patch.object(agents.jobs, "slurm_active", return_value=[]), \
                mock.patch.object(agents.jobs, "agent_jobs", return_value=[]), \
                mock.patch.object(agents.jobs, "report", return_value="L5: exit 0"), \
                mock.patch.object(self.rv, "_enqueue", side_effect=lambda ag, p: got.append((ag, p))):
            self.rv.check_job_waits()
        self.assertEqual(got[0][0], "b")
        self.assertEqual(notes.prompt_notes(got[0][1]), [n])                               # the request comes again
        self.assertIn("L5: exit 0", got[0][1])
        self.assertIn("only this answer goes back", got[0][1])
        self.assertNotIn("job_requests", self.st("b"))
        self.run_b(got[0][1], ("done", "deployed, see #deploy"), [])
        x = a_entry()
        self.assertEqual((x["state"], x["answer"], x.get("progress")), ("done", "deployed, see #deploy", None))   # one reply, the result

    def test_other_work_meanwhile_keeps_the_request_for_the_job(self):
        self.link("a", "b")
        n = [x for x in agents.sticky.load(self.rv._adir("b")) if x.get("from") == "a"][0]["n"]
        self.run_b("Agent a asked you, and the owner sent 1 sticky note on your page (note %d)." % n, ("open", "deploying"), ["L5"])
        with self.rv._edit("b") as st:                                                    # the owner comments: the wait
            st.pop("job_wait")                                                            # is dropped, b runs it
        self.run_b("hello", ("open", "deploying"), [])                                    # L5 ended meanwhile
        a_entry = lambda: [x for x in agents.sticky.load(self.rv._adir("a")) if x.get("to") == "b"][-1]
        self.assertEqual((a_entry()["state"], a_entry().get("answer")), ("sent", None))   # still held
        self.assertEqual(self.st("b")["job_wait"]["jobs"], ["L5"])                        # waits on L5 again
        got = []
        with mock.patch.object(agents.jobs, "slurm_active", return_value=[]), \
                mock.patch.object(agents.jobs, "agent_jobs", return_value=[]), \
                mock.patch.object(agents.jobs, "report", return_value="L5: exit 0"), \
                mock.patch.object(self.rv, "_enqueue", side_effect=lambda ag, p: got.append((ag, p))):
            self.rv.check_job_waits()
        self.assertEqual(notes.prompt_notes(got[0][1]), [n])                               # carried with L5's result

    def test_held_request_goes_back_if_the_owner_cancels_the_wait(self):
        self.link("a", "b")
        n = [x for x in agents.sticky.load(self.rv._adir("b")) if x.get("from") == "a"][0]["n"]
        self.run_b("Agent a asked you, and the owner sent 1 sticky note on your page (note %d)." % n, ("open", "deploying"), ["L5"])
        self.assertTrue(self.rv.cancel("b"))
        self.run_b("hello", ("open", "deploying"), [])
        x = [x for x in agents.sticky.load(self.rv._adir("a")) if x.get("to") == "b"][-1]
        self.assertEqual((x["state"], x["answer"]), ("open", "deploying"))                # not held forever
        self.assertNotIn("job_requests", self.st("b"))

    def test_remove_stays_removed_and_off_keeps_yours(self):
        self.rv.add_colleague("a", "d")
        self.link("a", "b")
        self.rv.set_manager("a", True)
        self.assertTrue(self.rv.remove_colleague("a", "b"))
        self.rv.team("a")
        st = self.st("a")
        self.assertEqual((st["colleagues"], st["team_removed"]), (["d"], ["b"]))          # Q4: not back at the next walk
        self.assertTrue([n for n in self.rv.team("a")["nodes"] if n["path"] == "b"][0]["removed"])
        self.assertTrue(self.rv.team_add_back("a", "b"))
        self.assertEqual(self.st("a")["colleagues"], ["d", "b"])
        self.rv.set_manager("a", False)
        st = self.st("a")
        self.assertEqual((st["colleagues"], st.get("team"), st.get("manager")), (["d"], None, None))

    def test_manager_run_starts_with_team_status(self):
        self.link("a", "b")
        self.rv.set_manager("a", True)
        self.assertEqual(self.ask("b", "c", "more data").returncode, 0)                  # b has a draft waiting
        block = self.rv.team_status_block("a")
        self.assertIn("You are a manager", block)
        self.assertIn(os.path.join(self.root, "b") + " (1 hop): ", block)
        self.assertIn("1 request draft to send", block)
        self.assertEqual(self.rv.team_status_block("b"), "")                              # not a manager
        self.rv.queue, self.rv.running = [], self.rv.running + 1
        reply = {"role": "claude", "time": agents.now(), "text": "ok"}
        with mock.patch.object(self.rv, "_attempt", return_value=(reply, None, [], "s1")) as at, \
                mock.patch.object(self.rv, "_jobs_to_wait_for", return_value=[]):
            self.rv._run("a", "hello")
        self.assertTrue(at.call_args[0][1].startswith("You are a manager"))
        self.assertTrue(at.call_args[0][1].endswith("hello"))


if __name__ == "__main__":
    unittest.main()
