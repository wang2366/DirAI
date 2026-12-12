"""Holds for Claude's usage limit end once the limit is lifted (agents.Agents._recheck_limit,
_recheck_usage_hold, claude_usage.usage): F1 (a fresh reading after the refusal), F5 (the owner's pause
level), and F6 (no usable reading, e.g. an expired login token: re-read as soon as the login file
changes, else send the held message as a probe LIMIT_PROBE_S after the refusal)."""
import os
import threading
import time
import unittest

from tests import util

import agents
import claude_usage


def window(percent, resets_in=3600):
    return {"percent": percent, "resets": time.time() + resets_in}


class Held(unittest.TestCase):
    """An Agents with one queued message and no tree behind it; usage() returns self.reading."""

    def setUp(self):
        self.reading = {}
        self.started = []
        self.saved = claude_usage.usage, agents.codex_engine.engine
        claude_usage.usage = lambda: dict(self.reading)
        agents.codex_engine.engine = lambda: "claude"

    def tearDown(self):
        claude_usage.usage, agents.codex_engine.engine = self.saved

    def agents_held(self, reason, hit_ago=100):
        a = agents.Agents.__new__(agents.Agents)
        a.lock = threading.Lock()
        a.running, a.queue, a.timer, a.login = 0, [("x", "continue")], None, None
        a.genai_agent = a.genai_claim = a.genai_timer = None
        a.hold_until, a.hold_reason = time.time() + 3 * 3600, reason
        a.codex_hold_until, a.codex_hold_reason = 0, ""
        a.limit_hit_at, a.limit_released_at, a.limit_no_reading = time.time() - hit_ago, 0, False
        a._load = lambda: {}
        a._queue_on_hold = lambda *args: None
        a._run = lambda agent, prompt: self.started.append(prompt)
        return a

    def start(self, a):
        """_start_queued once; True if the message was sent, and the timer's wait."""
        del self.started[:]
        a._start_queued()
        time.sleep(0.2)
        wait = a.timer.interval if a.timer else None
        if a.timer:
            a.timer.cancel()
        return bool(self.started), wait

    def read(self, **kw):
        self.reading.clear()
        self.reading.update(kw, checked=time.time(), stop={"session": 100, "weekly": 100, "weekly_auto": None})
        self.reading.setdefault("error", None)


LIMIT = agents.LIMIT_REASON + " (You've hit your 5-hour limit · resets 2:20pm)"
LEVEL = "Claude usage at 100% of the 5-hour session limit (pause at 100%)"
EXPIRED = "OSError: Claude Code's login token here expired 88 min ago"


class LimitHit(Held):
    def test_fresh_reading_below_100_sends(self):                       # F1
        self.read(session=window(3), weekly=window(49))
        a = self.agents_held(LIMIT)
        self.assertEqual(self.start(a)[0], True)
        self.assertEqual(a.hold_until, 0)

    def test_still_100_stays_held(self):
        self.read(session=window(100), weekly=window(49))
        a = self.agents_held(LIMIT, hit_ago=2 * agents.LIMIT_PROBE_S)
        sent, wait = self.start(a)
        self.assertFalse(sent)                  # a working reading: no probe, whatever the time
        self.assertAlmostEqual(wait, agents.LIMIT_RECHECK_S, delta=2)

    def test_no_reading_rechecks_often(self):                           # F6
        self.read(error=EXPIRED)
        a = self.agents_held(LIMIT, hit_ago=100)
        sent, wait = self.start(a)
        self.assertFalse(sent)
        self.assertTrue(a.limit_no_reading)
        self.assertAlmostEqual(wait, agents.LIMIT_ERROR_RECHECK_S, delta=2)

    def test_no_reading_probe_after_probe_s(self):                      # F6
        self.read(error=EXPIRED, stale=True, session=window(100))
        a = self.agents_held(LIMIT, hit_ago=agents.LIMIT_PROBE_S + 5)
        self.assertEqual(self.start(a)[0], True)
        self.assertEqual(a.hold_until, 0)
        self.assertAlmostEqual(a.limit_released_at, time.time(), delta=2)

    def test_probe_refused_waits_probe_s_again(self):                   # F6
        self.read(error=EXPIRED)
        a = self.agents_held(LIMIT, hit_ago=30)                         # the probe was refused 30 s ago
        a.limit_released_at = time.time() - agents.LIMIT_RECHECK_S - 40
        self.assertFalse(self.start(a)[0])

    def test_level_hold_left_to_f5(self):
        self.read(error=EXPIRED)
        a = self.agents_held(LEVEL, hit_ago=2 * agents.LIMIT_PROBE_S)
        self.assertFalse(self.start(a)[0])      # F5 ignores a failed reading; no probe for the pause level
        self.assertEqual(a.hold_reason, LEVEL)

    def test_level_hold_fresh_reading_below_sends(self):                # F5
        self.read(session=window(25), weekly=window(3))
        a = self.agents_held(LEVEL)
        self.assertEqual(self.start(a)[0], True)


class RenewedLogin(unittest.TestCase):
    """claude_usage.usage() keeps a failed reading for BACKOFF_S, but reads again at once when Claude
    Code's credentials file changed after it (the owner ran `claude`, or a run renewed the token)."""

    def setUp(self):
        self.calls = []
        self.saved = claude_usage._fetch
        claude_usage._fetch = lambda: self.calls.append(1) or {"session": window(3), "weekly": window(49)}
        util.write(claude_usage.CREDENTIALS, "{}")
        old = time.time() - 600
        os.utime(claude_usage.CREDENTIALS, (old, old))
        claude_usage._cache["usage"] = None
        from dirai_config import save_json
        save_json(claude_usage.SHARED, {"error": EXPIRED, "checked": time.time() - 10})

    def tearDown(self):
        claude_usage._fetch = self.saved
        for f in (claude_usage.SHARED, claude_usage.CREDENTIALS, claude_usage.HISTORY):
            if os.path.exists(f):
                os.remove(f)

    def test_failed_reading_kept_while_login_unchanged(self):
        u = claude_usage.usage()
        self.assertEqual(self.calls, [])
        self.assertEqual(u["error"], EXPIRED)

    def test_renewed_login_read_again_at_once(self):
        os.utime(claude_usage.CREDENTIALS, None)            # Claude Code wrote a new token just now
        u = claude_usage.usage()
        self.assertEqual(self.calls, [1])
        self.assertIsNone(u["error"])
        self.assertEqual(u["session"]["percent"], 3)
        self.assertTrue(agents.limit_lifted(u, time.time() - 100))


if __name__ == "__main__":
    unittest.main()
