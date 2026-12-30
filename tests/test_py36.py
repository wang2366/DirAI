"""DirAI's own code runs on Python 3.6 (/usr/libexec/platform-python3.6 on RHEL 8 clusters), while the
tests and CI run 3.8. So calls that newer Pythons added are banned here: one of them (fromisoformat)
once made "Earlier messages" silently empty on such a server. The tests themselves may use anything."""
import os
import re
import unittest

from tests import util

# (pattern, what it is, added in)
NEWER = [
    (r"\.fromisoformat\(", "datetime/date fromisoformat", "3.7"),
    (r"\bshlex\.join\(", "shlex.join", "3.8"),
    (r"\bcapture_output\s*=", "subprocess capture_output=", "3.7"),
    (r"\bsubprocess\.\w+\([^)]*\btext\s*=\s*True", "subprocess text=True", "3.7"),
    (r"\bfrom dataclasses\b|\bimport dataclasses\b", "dataclasses", "3.7"),
    (r"\bnullcontext\b", "contextlib.nullcontext", "3.7"),
    (r"\btime_ns\(", "time.time_ns", "3.7"),
    (r"\basyncio\.run\(", "asyncio.run", "3.7"),
    (r"\bfrom __future__ import annotations\b", "postponed annotations", "3.7"),
    (r"\.removeprefix\(|\.removesuffix\(", "str.removeprefix/removesuffix", "3.9"),
    (r"\bfunctools\.cache\b|@cache\b", "functools.cache", "3.9"),
    (r"\bmath\.(prod|isqrt|dist)\(", "math.prod/isqrt/dist", "3.8"),
    (r"\bThreadingHTTPServer\b", "http.server.ThreadingHTTPServer", "3.7"),
    (r"\.reconfigure\(", "TextIOWrapper.reconfigure", "3.7"),
    (r":=", "assignment expression", "3.8"),
    (r"\badd_subparsers\([^)]*\brequired\s*=", "add_subparsers(required=)", "3.7"),
]


def shipped_python():
    """The Python files a server or an agent's run uses: lib/, scripts/, and bin/ scripts in Python."""
    for top in ("lib", "scripts", "bin"):
        for dirpath, dirnames, filenames in os.walk(os.path.join(util.TOOL, top)):
            dirnames[:] = [d for d in dirnames if d != "__pycache__"]
            for n in filenames:
                p = os.path.join(dirpath, n)
                if n.endswith(".py"):
                    yield p
                elif top == "bin":
                    with open(p, errors="replace") as f:
                        if "python" in f.readline():
                            yield p


def code_lines(path):
    """(line number, line) without comments and the text of one-line strings, roughly: enough that a
    mention in a docstring or comment doesn't count."""
    with open(path, errors="replace") as f:
        for i, line in enumerate(f, 1):
            s = re.sub(r"\"(\\.|[^\"\\])*\"|'(\\.|[^'\\])*'", '""', line)
            yield i, s.split("#", 1)[0]


class RunsOnPython36(unittest.TestCase):
    def test_no_newer_calls(self):
        found = []
        for p in shipped_python():
            for i, s in code_lines(p):
                for pat, what, ver in NEWER:
                    if re.search(pat, s):
                        found.append("%s:%d: %s (Python %s)" % (os.path.relpath(p, util.TOOL), i, what, ver))
        self.assertEqual(found, [], "calls Python 3.6 lacks:\n" + "\n".join(found))

    def test_it_catches_one(self):
        s = 'return datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))'
        self.assertTrue(any(re.search(p, s) for p, _, _ in NEWER))
