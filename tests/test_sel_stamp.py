"""Which copy a selection is (proposal 84): line stamps (sel_stamp.py), the copy chosen by its
neighbours and stamps (agent_prompts.selection_lines), a chart's source line (chart_line), what a
note keeps (notes._clean) and what a message carries (agents.Agents._placed)."""
import os
import re
import types
import unittest

from tests import util

import agent_prompts
import agents
import notes
import sel_stamp

PAGE = ("<!DOCTYPE html>\n<html><head><title>t</title><script>var a = '<p>';</script></head>\n<body>\n"
        "<h2 id=\"a\">One</h2>\n<p>the rate is high</p>\n"
        "<h2 id=\"b\">Two</h2>\n<p>but the rate is low</p>\n"
        "<svg viewBox=\"0 0 9 9\"><g><path d=\"M0 0\"/><text>rate</text></g></svg>\n</body></html>\n")


def stamps(text):
    """{tag: [lines]} of the stamped elements."""
    out = {}
    for tag, line in re.findall(r'<([\w:]+) data-dirai-l="(\d+)"', text):
        out.setdefault(tag, []).append(int(line))
    return out


class Stamp(unittest.TestCase):
    def test_page(self):
        s = sel_stamp.stamp(PAGE)
        self.assertEqual(re.sub(r' data-dirai-l="\d+"', "", s), PAGE)    # nothing else changes
        self.assertEqual(s.count("\n"), PAGE.count("\n"))
        got = stamps(s)
        self.assertEqual(got["h2"], [4, 6])
        self.assertEqual(got["p"], [5, 7])
        self.assertEqual(got["svg"], [8])
        self.assertEqual(got["text"], [8])
        for tag in ("html", "head", "body", "title", "script", "path"):
            self.assertNotIn(tag, got)
        self.assertIn("var a = '<p>';", s)      # a tag inside a script isn't one

    def test_svg_and_twice(self):
        svg = '<?xml version="1.0"?>\n<svg>\n<g>\n<path d="M0"/>\n<text>x<tspan>y</tspan></text>\n</g>\n</svg>\n'
        got = stamps(sel_stamp.stamp(svg, svg=True))
        self.assertEqual(got, {"svg": [2], "g": [3], "text": [5], "tspan": [5]})
        once = sel_stamp.stamp(svg, svg=True)
        self.assertEqual(sel_stamp.stamp(once, svg=True), once)      # stamped tags aren't stamped again

    def test_version(self):
        p = os.path.join(util.TMP, "sel_stamp_v.txt")
        util.write(p, "abc")
        v = sel_stamp.version(p)
        self.assertTrue(v.startswith("3-"))
        self.assertEqual(sel_stamp.version(p + ".gone"), "")
        self.assertEqual(sel_stamp.version(None), "")


class Lines(unittest.TestCase):
    def setUp(self):
        self.p = os.path.join(util.TMP, "sel_lines.html")
        util.write(self.p, PAGE)

    def test_copy(self):
        sl = agent_prompts.selection_lines
        self.assertEqual(sl(self.p, "rate"), (5, 5))                         # no context: the first copy
        self.assertEqual(sl(self.p, "rate", before="but the", after="is low"), (7, 7))
        self.assertEqual(sl(self.p, "rate", before="THE", after="IS HIGH"), (5, 5))   # case as the page shows it
        self.assertEqual(sl(self.p, "rate", at=(7, 8)), (7, 7))              # the stamps rule out line 5
        self.assertEqual(sl(self.p, "rate", at=(8, 0)), (8, 8))              # in the diagram
        self.assertIsNone(sl(self.p, "rate", at=(6, 6)))                     # not there: drawn by a script
        self.assertIsNone(sl(self.p, "nowhere"))


class Chart(unittest.TestCase):
    def test_chart_line(self):
        p = os.path.join(util.TMP, "chart.mmd")
        util.write(p, "flowchart TD\n  subgraph grp [Group]\n  a_1[Start] --> b-2[End]\n  end\n"
                      "  a_1 -.-> c\n%% tip a_1 the start box\n  c[Other]\n")
        cl = agent_prompts.chart_line
        self.assertEqual(cl(p, "grp"), 2)
        self.assertEqual(cl(p, "c"), 7)
        self.assertEqual(cl(p, "a_1", tip=True), 6)
        self.assertEqual(cl(p, "L_a_1_b-2_0"), 3)       # an edge: from and to on one line
        self.assertEqual(cl(p, "L-a_1-c-0"), 5)
        self.assertIsNone(cl(p, "zzz"))
        self.assertEqual(agent_prompts.literal_lines(p, "Start"), [3])


class Kept(unittest.TestCase):
    def test_clean(self):
        raw = {"text": "rate", "before": "but the", "after": "is low", "heading": "Two",
               "at": [7, 8, "12-34"], "near": ["x" * 100, "y" * 100], "oid": "b", "key": "n1",
               "caption": "Script: c.mmd", "cont": "p", "box": "fig1", "tip": 1, "diagram": "yes"}
        c = notes._clean(raw)
        self.assertEqual(c["at"], [7, 8, "12-34"])
        self.assertEqual(c["near"], ["x" * 80, "y" * 80])
        self.assertEqual((c["oid"], c["key"], c["caption"], c["cont"], c["box"]), ("b", "n1", "Script: c.mmd", "p", "fig1"))
        self.assertIs(c["tip"], True)
        self.assertIs(c["diagram"], True)
        bad = notes._clean({"text": "x", "at": [True, 1, "v"], "near": ["a"]})
        self.assertNotIn("at", bad)
        self.assertNotIn("near", bad)


class Placed(unittest.TestCase):
    def setUp(self):
        self.root = util.new_tree("sel_placed")
        self.page = os.path.join(self.root, "p", "index.html")
        util.write(self.page, PAGE)
        util.write(os.path.join(self.root, "p", "chart.mmd"), "flowchart TD\n  n1[rate box] --> n2\n")
        self.a = types.SimpleNamespace(root=self.root)

    def place(self, sel):
        return agents.Agents._placed(self.a, "p", sel, self.page, {})

    def test_index(self):
        v = sel_stamp.version(self.page)
        out = self.place({"text": "rate", "at": [7, 8, v], "oid": "b", "near": ["but the ", " is low"]})
        self.assertEqual(out["lines"], (7, 7))
        self.assertEqual(out["oid"], "b")
        prompt = agent_prompts.selection_prompt(out, "why?")
        self.assertIn("element id b", prompt)
        self.assertIn("In: …but the [rate] is low…", prompt)
        stale = self.place({"text": "rate", "at": [7, 8, "0-0"]})      # file changed since: stamps not used
        self.assertEqual(stale["lines"], (5, 5))

    def test_chart(self):
        out = self.place({"text": "rate box", "key": "n1", "caption": "Script: chart.mmd"})
        self.assertTrue(out["chart"])
        self.assertEqual(out["found"], ["chart.mmd line 2: where node n1 is defined."])
        self.assertIn("in a chart a script on the page draws", agent_prompts.selection_prompt(out, "?"))


class GhEnv(unittest.TestCase):
    def test_no_dbus_autolaunch(self):
        import shares   # here, not at the top: test_shares sets the env shares.py reads on import
        old = os.environ.pop("DBUS_SESSION_BUS_ADDRESS", None)
        try:
            self.assertEqual(shares.bare_env()["DBUS_SESSION_BUS_ADDRESS"], "disabled:")
            os.environ["DBUS_SESSION_BUS_ADDRESS"] = "unix:path=/run/user/1/bus"   # a real session bus stays
            self.assertEqual(shares.bare_env()["DBUS_SESSION_BUS_ADDRESS"], "unix:path=/run/user/1/bus")
        finally:
            os.environ.pop("DBUS_SESSION_BUS_ADDRESS", None)
            if old is not None:
                os.environ["DBUS_SESSION_BUS_ADDRESS"] = old


if __name__ == "__main__":
    unittest.main()
