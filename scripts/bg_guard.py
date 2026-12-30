#!/usr/bin/env python3
"""PreToolUse hook for Claude runs (agents.py passes it with --settings): an agent's Bash command may not
start background work. nohup, setsid, disown, a trailing or inner "&" (unless a later "wait" makes it
foreground), screen -d / tmux new -d, and run_in_background are refused, and the refusal names the tracked
way: python3 dirai_job.py run -- <command> (or sbatch where SLURM exists). Anything started otherwise
is invisible to the server, or dies with the run (Claude Code's own background shells).

Reads the hook's JSON on stdin; prints a deny decision, or nothing to let the command through. A command
it can't parse (unbalanced quotes) is let through: Bash would fail on it anyway."""
import json
import os
import shlex
import shutil
import sys

DIRAI_JOB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dirai_job.py")
SEPARATORS = {";", "&&", "||", "|", "|&", "&", "(", ")", "{", "}", "\n"}
PREFIXES = {"env", "exec", "nice", "time", "command", "builtin", "stdbuf", "ionice"}
DETACHERS = {"nohup", "setsid", "disown", "daemonize", "start-stop-daemon"}
SHELLS = {"bash", "sh", "zsh", "dash"}


PUNCT = ";&|()<>"
# Before Python 3.8, whitespace_split ignores punctuation_chars ("fit.py)&" stays one word, so "(x)&" got
# through on a 3.6 server): there, split on whitespace and punctuation by hand, any other character a word one
OLD_SHLEX = sys.version_info < (3, 8)
WORDCHARS = "".join(chr(c) for c in range(33, 127) if chr(c) not in PUNCT + "'\"\\")


def tokens(cmd, old=None):
    lex = shlex.shlex(cmd, posix=True, punctuation_chars=PUNCT)
    if OLD_SHLEX if old is None else old:
        lex.wordchars += WORDCHARS
    else:
        lex.whitespace_split = True
    lex.commenters = ""
    out = []
    for t in lex:
        # a run of punctuation is one token ("&;", ")&"): split off the separators, keep redirections whole
        if t and all(c in PUNCT for c in t) and t not in ("&&", "||", "|&", ">&", "&>", "&>>", "<&", ">>", "<<"):
            out.extend(t)
        else:
            out.append(t)
    return out


def background(cmd, depth=0):
    """What in cmd starts background work, e.g. "nohup" or "a trailing &"; None if nothing."""
    try:
        toks = tokens(cmd)
    except ValueError:
        return None
    amps = [i for i, t in enumerate(toks) if t == "&"]
    if amps and "wait" not in toks[amps[-1] + 1:]:
        return "\"&\""
    start = True
    for i, t in enumerate(toks):
        if t in SEPARATORS:
            start = True
            continue
        if not start:
            continue
        word = os.path.basename(t)
        if "=" in t and not t.startswith("="):      # VAR=value before the command
            continue
        if word in PREFIXES:
            continue
        start = False
        rest = toks[i + 1:]
        if word in DETACHERS:
            return word
        if word == "screen" and any(a.startswith("-d") for a in rest[:4]):
            return "screen -d"
        if word == "tmux" and any(a in ("new", "new-session") for a in rest[:2]) and "-d" in rest:
            return "tmux new -d"
        if word in SHELLS and "-c" in rest[:2] and depth < 3:
            inner = rest[rest.index("-c") + 1] if rest.index("-c") + 1 < len(rest) else ""
            found = background(inner, depth + 1)
            if found:
                return found
    return None


def plain(cmd):
    """cmd without its detaching words and trailing "&": what to hand to dirai_job."""
    words = cmd.strip().rstrip("&").strip().split(" ")
    while words and words[0] in DETACHERS:
        words.pop(0)
    return " ".join(words) or cmd


def reason(what, cmd):
    slurm = shutil.which("sbatch")
    run = "python3 %s run --name NAME --log FILE -- bash -c %s" % (DIRAI_JOB, shlex.quote(plain(cmd)))
    return ("Background jobs are not allowed here (%s): the server can't track them. %sStart it as a "
            "tracked job instead, which runs detached, survives your run, and messages you when it ends: %s"
            % (what, "Submit it with sbatch, or " if slurm else "", run))


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    if data.get("tool_name") != "Bash":
        return 0
    inp = data.get("tool_input") or {}
    cmd = inp.get("command") or ""
    what = "run_in_background" if inp.get("run_in_background") else background(cmd)
    if what:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": reason(what, cmd)}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
