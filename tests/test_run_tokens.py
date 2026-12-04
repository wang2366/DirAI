"""claude_run.run_tokens: an answer's tokens from its part of the session transcript."""
import json
import os
import tempfile
import unittest
from unittest import mock

from tests import util  # noqa: F401  (puts lib/ on the path)

import claude_run


def line(mid, i, cr, o):
    return json.dumps({"type": "assistant", "message": {"id": mid, "usage": {
        "input_tokens": i, "cache_creation_input_tokens": 0, "cache_read_input_tokens": cr, "output_tokens": o}}}) + "\n"


class RunTokensTest(unittest.TestCase):
    def test_from_the_offset_each_message_once(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "proj"))
            path = os.path.join(d, "proj", "s1.jsonl")
            with open(path, "w") as f:
                f.write(line("m1", 100, 1000, 10))          # an earlier answer
            offset = os.path.getsize(path)
            with open(path, "a") as f:
                f.write(json.dumps({"type": "user", "message": {"content": "hi"}}) + "\n")
                f.write(line("m2", 5, 2000, 20))
                f.write(line("m2", 5, 2000, 20))            # the same message, another content block
                f.write(line("m3", 1, 3000, 30))
            with mock.patch.object(claude_run, "TRANSCRIPTS", d):
                self.assertEqual(claude_run.run_tokens("s1", offset), {
                    "input_tokens": 6, "cache_creation_input_tokens": 0,
                    "cache_read_input_tokens": 5000, "output_tokens": 50})
                self.assertEqual(sum(claude_run.run_tokens("s1").values()), 1110 + 2025 + 3031)
                self.assertEqual(claude_run.run_tokens("nope"), {})
                self.assertEqual(claude_run.run_tokens("s1", os.path.getsize(path)), {})


if __name__ == "__main__":
    unittest.main()
