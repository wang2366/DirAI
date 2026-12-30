"""Keep Claude Code's transcripts: they are the only copy of an agent's chat older than the month
www/agents.json keeps (the server reads them back for "Earlier messages"), and Claude Code deletes
transcripts older than cleanupPeriodDays, 30 days when it isn't set. Every Claude session on the
machine may run that cleanup, terminal sessions and DirAI's own runs alike, so the setting goes in the
user's settings.json, which all of them read.

`DirAI init|start|restart` run this. It adds "cleanupPeriodDays": KEEP_DAYS when the key is missing and
changes nothing else: a value already there is the owner's choice and stays, so to keep transcripts for
30 days only, write "cleanupPeriodDays": 30 there. A settings.json that isn't a JSON object is left
alone with a warning."""
import json
import os
import sys
import tempfile

KEEP_DAYS = 100000   # about 270 years; Claude Code wants a whole number >= 1 (0 is rejected)


def claude_dir():
    return os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")


def ensure(cdir=None):
    """Add cleanupPeriodDays to <cdir>/settings.json when missing. Returns a line to print, or None
    when nothing changed."""
    path = os.path.join(cdir or claude_dir(), "settings.json")
    real = os.path.realpath(path)   # a settings.json linked from a dotfiles repo: write the file itself
    try:
        with open(real) as f:
            text = f.read()
    except FileNotFoundError:
        text = ""
    except OSError as e:
        return "Warning: couldn't read %s (%s); transcripts are deleted after 30 days unless it sets cleanupPeriodDays" % (path, e)
    try:
        settings = json.loads(text) if text.strip() else {}
    except ValueError:
        settings = None
    if not isinstance(settings, dict):
        return "Warning: %s isn't a JSON object, left alone; add \"cleanupPeriodDays\": %d to it to keep transcripts" % (path, KEEP_DAYS)
    if "cleanupPeriodDays" in settings:
        return None
    settings["cleanupPeriodDays"] = KEEP_DAYS
    d = os.path.dirname(real)
    tmp = None
    try:
        os.makedirs(d, exist_ok=True)
        mode = os.stat(real).st_mode & 0o777 if os.path.exists(real) else 0o600
        fd, tmp = tempfile.mkstemp(dir=d, prefix=".settings.json.")
        with os.fdopen(fd, "w") as f:
            json.dump(settings, f, indent=2)
            f.write("\n")
        os.chmod(tmp, mode)
        os.replace(tmp, real)   # whole or not at all: a Claude session may read it meanwhile
    except OSError as e:
        if tmp and os.path.exists(tmp):
            os.unlink(tmp)
        return "Warning: couldn't write %s (%s); transcripts are deleted after 30 days unless it sets cleanupPeriodDays" % (path, e)
    return ("Set \"cleanupPeriodDays\": %d in %s, so Claude Code keeps the transcripts that hold chat history"
            " (a value of your own there is kept)" % (KEEP_DAYS, path))


if __name__ == "__main__":
    msg = ensure()
    if msg:
        print(msg, file=sys.stderr if msg.startswith("Warning") else sys.stdout)
