"""A `claude -p` run as agents.py drives it: LiveRun (its stream-json stdin and the permission
prompts waiting for the owner), stopping it with the commands it started, and reading what it
left behind (its transcript: context size, SLURM jobs it submitted; a usage-limit reply).
"""
import datetime
import glob
import json
import os
import re
import signal
import threading
import time

import dirai_config

TRANSCRIPTS = dirai_config.TRANSCRIPTS


# "You've hit your session limit · resets 10:20pm (America/Indiana/Indianapolis)"
LIMIT_RE = re.compile(r"(?i)\b(hit|reached) your\b.*\blimit\b|\busage limit\b")


RESET_RE = re.compile(r"(?i)resets?\s+(?:at\s+)?(?:([A-Z][a-z]{2})\s+(\d{1,2}),?\s+(?:at\s+)?)?"
                      r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)")


LIMIT_MARGIN_S = 120        # send this long after the stated reset time


LIMIT_FALLBACK_S = 1800     # retry after this when the reset time can't be read


SUBMITTED_RE = re.compile(r"Submitted batch job (\d+)|Submitted local job (L\d+)|\b(fc-[0-9A-Za-z]{26})\b")


def job_ids(text):
    """Ids of the jobs a run's output names: sbatch's, dirai_job's (L<n>) and Modal calls' (fc-...)."""
    return list(dict.fromkeys(next(g for g in m if g) for m in SUBMITTED_RE.findall(text)))


# Claude Code's replies for a login that only /login fixes (2.1.308): "Failed to authenticate: OAuth
# session expired and could not be refreshed", "Login expired · Please run /login", "OAuth token
# revoked · Please run /login", "Not logged in · Please run /login", "API Error: 401 Invalid API key
# · Please run /login". Not "Failed to refresh OAuth token: another Claude Code process is
# refreshing it": two refreshes at once, which a retry fixes.
AUTH_RE = re.compile(r"^(?:API Error: 401\b|Failed to authenticate\b|Please run /login\b|"
                     r"(?:Login expired|OAuth token revoked|Not logged in) \xb7 Please run /login)")


LOGIN_URL_RE = re.compile(r"(?:visit|Sign in at):\s*(https://\S+)")
# any sign-in link, for other wordings (the URL alone on its line, "Open this link:", ...)
LOGIN_ANY_URL_RE = re.compile(r"(https://\S*(?:oauth|authorize|login)\S*)", re.I)
# terminal escapes: 2.1.322 wraps the link as an OSC 8 hyperlink ("\x1b]8;;URL\x07" + coloured URL +
# "\x1b]8;;\x07") when it thinks the terminal supports them, which hid it from LOGIN_URL_RE
ANSI_RE = re.compile(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b\[[0-9;?]*[A-Za-z]")


def limit_reset(reply):
    """Epoch time the usage limit resets, if reply is Claude's usage-limit message, else None.
    The stated clock time is taken as server-local time, at its next occurrence."""
    if not reply or len(reply) > 300 or not LIMIT_RE.search(reply):
        return None
    m = RESET_RE.search(reply)
    if not m:
        return time.time() + LIMIT_FALLBACK_S
    mon, day, hour, minute, ampm = m.groups()
    hour = int(hour) % 12 + (12 if ampm.lower() == "pm" else 0)
    nowdt = datetime.datetime.now()
    at = nowdt.replace(hour=hour, minute=int(minute or 0), second=0, microsecond=0)
    if mon:
        try:
            at = at.replace(month=datetime.datetime.strptime(mon, "%b").month, day=int(day))
        except ValueError:
            return time.time() + LIMIT_FALLBACK_S
        if at < nowdt - datetime.timedelta(days=180):
            at = at.replace(year=at.year + 1)
    elif at <= nowdt:
        at += datetime.timedelta(days=1)
    return time.mktime(at.timetuple()) + LIMIT_MARGIN_S


def auth_error(reply, error=None):
    """True if the run failed because Claude Code's login must be renewed (/login): its message
    carried error "authentication_failed", or reply is one of the texts in AUTH_RE."""
    if error == "authentication_failed":
        return True
    return bool(reply) and len(reply) <= 300 and bool(AUTH_RE.search(reply.strip()))


class Login:
    """`claude auth login` driven from the browser: it needs no terminal. It prints "If the browser
    didn't open, visit: <url>" (or "Sign in at: <url>") and reads the code the sign-in page shows
    ("code#state") from stdin, one line per try; it also finishes by itself if a browser on this
    machine completes the sign-in. state: "starting", "waiting" (url known), "ok" or "failed".
    done(state) is called once it has exited."""
    def __init__(self, cmd, env=None, done=None):
        import subprocess
        self.state, self.url, self.message, self.lines, self.done = "starting", None, "", [], done
        # no OSC 8 hyperlinks or colours: the link is read from plain text (ANSI_RE strips them anyway)
        env = dict(os.environ if env is None else env, FORCE_HYPERLINK="0", NO_COLOR="1")
        self.proc = subprocess.Popen(cmd + ["auth", "login"], env=env, stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
        self.lock = threading.Lock()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        # the URL line ends in a newline; the "Paste code here" prompt after it doesn't, and is
        # read as the start of the next line ("Paste code here if prompted > Login successful.")
        for raw in iter(self.proc.stdout.readline, b""):
            self._line(raw.decode("utf-8", "replace").split("> ", 1)[-1].strip()
                       if raw.startswith(b"Paste code") else raw.decode("utf-8", "replace").strip())
        code = self.proc.wait()
        with self.lock:
            if code == 0:
                self.state, self.message = "ok", self.message or "Login successful."
            else:
                self.state = "failed"
                self.message = self.message or "\n".join(self.lines[-5:]) or "claude auth login exited %d" % code
        if self.done:
            self.done(self.state)

    def running(self):
        with self.lock:
            return self.state in ("starting", "waiting")

    def _line(self, line):
        line = ANSI_RE.sub("", line).strip()
        if not line:
            return
        with self.lock:
            self.lines.append(line)
            m = LOGIN_URL_RE.search(line) or LOGIN_ANY_URL_RE.search(line)
            if m and not self.url:
                self.url, self.state = m.group(1), "waiting"
            elif line.startswith(("Login failed", "Invalid code", "Login successful")):
                self.message = line

    def send_code(self, code):
        """Pass the code the sign-in page showed; False if it doesn't look like "code#state"."""
        code = (code or "").strip()
        if "#" not in code or "\n" in code:
            return False
        try:
            self.proc.stdin.write(code.encode() + b"\n")
            self.proc.stdin.flush()
        except (OSError, ValueError):
            return False
        return True

    def cancel(self):
        """Closing stdin makes claude give up; stop it if it doesn't within 10 s."""
        try:
            self.proc.stdin.close()
        except OSError:
            pass
        t = threading.Timer(10, signal_group, args=(self.proc, signal.SIGTERM))
        t.daemon = True
        t.start()

    def status(self):
        with self.lock:
            return {"state": self.state, "url": self.url, "message": self.message,
                    "output": "\n".join(self.lines[-4:])}


_ctx_cache = {}
TOKEN_KEYS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")


def run_tokens(session_id, offset=0):
    """Tokens of the API requests a run made, from its part of the session's transcript (from byte
    offset, the file's size when the run started): {TOKEN_KEYS: n}, or {} if none. A message split
    over several lines repeats its usage, so each message id counts once."""
    path = transcript(session_id)
    if not path:
        return {}
    tok, seen = dict.fromkeys(TOKEN_KEYS, 0), set()
    try:
        with open(path, "rb") as f:
            f.seek(offset)
            for raw in f:
                line = raw.decode("utf-8", "replace")
                if '"usage"' not in line:
                    continue
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                m = d.get("message")
                u = m.get("usage") if d.get("type") == "assistant" and isinstance(m, dict) else None
                if not isinstance(u, dict) or m.get("id") in seen:
                    continue
                seen.add(m.get("id"))
                for k in TOKEN_KEYS:
                    tok[k] += u.get(k) or 0
    except OSError:
        return {}
    return tok if any(tok.values()) else {}


def context_tokens(session_id):
    """Tokens in the session's context: the last request's input (uncached + cache write +
    cache read), or the size recorded by a later compaction. None if unknown."""
    path = transcript(session_id)
    if not path:
        return None
    try:
        mtime = os.path.getmtime(path)
        if _ctx_cache.get(path, (None,))[0] == mtime:
            return _ctx_cache[path][1]
        ctx = None
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                if '"usage"' not in line and "compact_boundary" not in line:
                    continue
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if d.get("subtype") == "compact_boundary":
                    ctx = (d.get("compactMetadata") or {}).get("postTokens", ctx)
                m = d.get("message")
                u = m.get("usage") if d.get("type") == "assistant" and isinstance(m, dict) else None
                if isinstance(u, dict):
                    n = sum(u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens",
                                                    "cache_read_input_tokens"))
                    if n:       # synthetic replies (e.g. the usage-limit message) carry 0
                        ctx = n
    except OSError:
        return None
    _ctx_cache[path] = (mtime, ctx)
    return ctx


def transcript(session_id):
    """Path of the session's transcript, or None. The newest if there are two: an agent moved with
    Move… (agent_move.py) has its old copy until its first run in the new place."""
    paths = glob.glob(os.path.join(TRANSCRIPTS, "*", session_id + ".jsonl")) if session_id else []
    if len(paths) > 1:
        return max(paths, key=lambda p: os.path.getmtime(p) if os.path.exists(p) else 0)
    return paths[0] if paths else None


# --- older chat, from the transcripts (the panel's scroll-up; agents.Agents.history) ----------------
# www/agents.json keeps a month of a thread (prune_threads); the sessions' transcripts keep it all. The
# panel asks for a page of turns older than what it shows: each turn is one message sent to Claude
# and the last text Claude wrote in reply. Read on each request, never copied or cached.
HISTORY_PAGE = 20
_NOT_SENT = ("<local-command", "<command-name>", "<command-message>", "Base directory for this skill:")
_SYSTEM = ("(Automatic message from the DirAI server", "Before you finish:", "The owner granted these permissions:")
_FRESH = "\n--- end ---\n\nNew message:\n"             # agent_prompts.fresh_prompt
_SCHEDULED_END = "so the next run can compare.)\n\n"   # agents.SCHEDULED_PROMPT
_LIMIT_RETRY = "cut off by the Claude usage limit. Check what is already done before continuing.)\n\n"
_NOTES_TAIL = "\n\nAnswer each note on the note itself"  # agent_prompts.notes_prompt's instructions
# agents.py's page_note: what the server tells the agent in front of the owner's message
_PAGE_NOTE = re.compile(r"\((?:The owner undid or redid|Request \d+ from|Your request \d+ to|"
                        r"The owner rejected your request)[^\n]*\)\n\n")
# agent_prompts.selection_prompt; notes_prompt; request_part; QUEUED_PROMPT
_SEL_HEAD = re.compile(r"The owner selected this text in ([^\n]*?):\n")
_SEL_MSG = "\nTheir message about it:\n"
_NOTES_HEAD = re.compile(r"(?:The owner left|Agents? .+? asked you, and the owner sent) \d+ sticky notes? on your page "
                         r"\(notes? [\d, ]+\)\. Handle each one\.\n\n")
_NOTE_START = re.compile(r"(?:^|\n\n)Note (\d+)\. (?=The owner selected this text in |A request from agent )")
_NOTES_MSG = "\n\nTheir message with the notes:\n"
_NO_NOTE = "(no note: just this selection;"
_QUEUED = re.compile(r"The owner sent these (\d+) messages while you were working on the previous one\. "
                     r"Handle them together, in order:\n\n")
_first_cwd = {}


def session_cwd(path):
    """The folder a transcript's session started in (its first "cwd"), or None. A session may cd
    elsewhere later, and two folders can map to one projects directory, so this decides whose it is."""
    if path in _first_cwd:
        return _first_cwd[path]
    cwd = None
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for i, line in enumerate(f):
                if '"cwd"' in line:
                    try:
                        cwd = json.loads(line).get("cwd")
                    except ValueError:
                        continue
                    if cwd:
                        break
                if i > 200:
                    break
    except OSError:
        return None
    _first_cwd[path] = cwd
    return cwd


def owner_text(text):
    """(what the owner wrote, kind) for a message DirAI sent: its wrappers taken off. kind: "owner",
    "scheduled" or "system" (a message from the server, not the owner)."""
    m = owner_message(text)
    return m["text"], m["kind"]


def owner_message(text):
    """A message DirAI sent, as the chat showed it when it went: {"text", "kind"}, plus "selection"
    ({"text", "heading", "file", "lines"}) and "notes" ([{"n", "text", "note", "from"}]) when it had
    them, which the panel shows folded (📎 Selected text, 📌 Sticky notes) as in the live chat, with
    the server's own words to the agent (page notes, the notes' instructions, the earlier thread of a
    new chat) taken off. kind: "owner", "scheduled" or "system" (from the server, not the owner)."""
    if text.startswith(_SYSTEM):
        return {"text": text.strip(), "kind": "system"}
    kind = "owner"
    while True:       # the wrappers around it, outermost first
        i = text.find(_LIMIT_RETRY)
        m = _PAGE_NOTE.match(text)
        if text.startswith("(Your previous attempt") and i >= 0:
            text = text[i + len(_LIMIT_RETRY):]
        elif m:
            text = text[m.end():]
        elif text.startswith("(Scheduled run (") and _SCHEDULED_END in text:
            text, kind = text.split(_SCHEDULED_END, 1)[1], "scheduled"
        elif text.startswith("This is a fresh session") and _FRESH in text:
            text = text.split(_FRESH, 1)[1]
        else:
            break
    out = {"kind": kind}
    q = _QUEUED.match(text)
    if q:             # agents.send_inbox: shown as "1) text\n\n2) text [sticky notes 3]"
        parts = re.split(r"\n\n(?=\d+\) )", text[q.end():])
        shown = []
        for k, p in enumerate(parts, 1):
            p = re.sub(r"^\d+\) ", "", p)
            x = _notes_part(p)
            shown.append("%d) %s" % (k, x["text"] + (" [sticky notes %s]" % ", ".join(str(n["n"]) for n in x["notes"])
                                                     if x.get("notes") else "")))
        out["text"] = "\n\n".join(shown)
        return out
    out.update(_notes_part(text))
    return out


def _notes_part(text):
    """{"text"} of one message, with its "notes" and "selection" when it has them (owner_message)."""
    out = {}
    if _NOTES_HEAD.match(text):
        body = text.split(_NOTES_TAIL, 1)[0]
        text = ""
        if _NOTES_MSG in body:
            body, text = body.split(_NOTES_MSG, 1)
        starts = list(_NOTE_START.finditer(body))
        notes = []
        for k, s in enumerate(starts):
            part = body[s.end():starts[k + 1].start() if k + 1 < len(starts) else len(body)]
            part = part.split("\n\nThe exchange on this note so far", 1)[0]
            n = int(s.group(1))
            if part.startswith("A request from agent "):
                who, _, note = part[len("A request from agent "):].partition(", sent by the owner:\n")
                notes.append({"n": n, "text": "", "note": note.split("\n\nIt is about ", 1)[0]
                              .split("\n\nThe previous request from ", 1)[0].strip(), "from": who})
                continue
            sel = _selection(part)
            if sel:
                note = sel[1].strip()
                notes.append({"n": n, "text": sel[0]["text"][:300], "note": "" if note.startswith(_NO_NOTE) else note})
        if notes:
            out["notes"] = notes
        else:          # not a form this knows: the message as sent, but for the instructions
            text = body + (_NOTES_MSG + text if text else "")
    sel = _selection(text)
    if sel:
        out["selection"], text = sel
    out["text"] = text.strip()
    return out


def _selection(text):
    """(selection, the owner's message) of a selection_prompt() text, or None."""
    m = _SEL_HEAD.match(text)
    if not m:
        return None
    lines, rest = [], text[m.end():].split("\n")
    while rest and (rest[0].startswith("> ") or rest[0] == ">"):
        lines.append(rest.pop(0)[2:])
    after = "\n" + "\n".join(rest)
    if _SEL_MSG not in after:
        return None
    head = m.group(1)
    name = re.split(r", a diagram in index\.html|, in a chart a script| \((?:near the heading|source line|element id)",
                    head, 1)[0]
    sel = {"text": "\n".join(lines)}
    h = re.search(r'near the heading "(.*?)"(?:, source line|, element id|\)$)', head)
    if h:
        sel["heading"] = h.group(1)
    ln = re.search(r"source lines? (\d+)(?:-(\d+))?", head[len(name):])
    if ln:
        sel["lines"] = [int(ln.group(1)), int(ln.group(2) or ln.group(1))]
    if name != "index.html":
        sel["file"] = name
    return sel, after.split(_SEL_MSG, 1)[1]


_ISO = re.compile(r"(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d):(\d\d)(\.\d+)?(Z|[+-]\d\d:?\d\d)?$")


def _epoch(ts):
    """'2026-10-28T09:01:02.345Z' -> epoch seconds, or None. Not fromisoformat, which Python 3.6 (the
    server's on RHEL 8) lacks: there every turn of the history was dropped. No offset counts as UTC."""
    m = _ISO.match(ts) if isinstance(ts, str) else None
    if not m:
        return None
    try:
        t = datetime.datetime(*(int(x) for x in m.groups()[:6]), tzinfo=datetime.timezone.utc).timestamp()
    except ValueError:   # e.g. month 13
        return None
    z = m.group(8)
    if z and z != "Z":
        off = z[1:].replace(":", "")
        t -= (1 if z[0] == "+" else -1) * (int(off[:2]) * 3600 + int(off[2:]) * 60)
    return t + float(m.group(7) or 0)


def _text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list) and all(isinstance(b, dict) for b in content):
        if any(b.get("type") == "tool_result" for b in content):
            return None
        return "\n".join(b.get("text", "") for b in content if b.get("type") == "text")
    return None


def session_turns(path):
    """The turns of one transcript, oldest first: [{"t", "you", "kind", "reply", "reply_t"}]. A turn
    starts at a message sent to Claude (not a tool result, a compact summary, a slash command or a
    skill's text); its reply is the last assistant message with text before the next one. A line
    that doesn't parse (the live session's last, half written) is skipped."""
    turns, cur, last_id = [], None, None
    try:
        f = open(path, encoding="utf-8", errors="replace")
    except OSError:
        return []
    with f:
        for line in f:
            if '"user"' not in line and not ('"assistant"' in line and '"text"' in line):
                continue     # most lines (tool calls, API records) skip the JSON parse
            try:
                d = json.loads(line)
            except ValueError:
                continue
            m = d.get("message") if isinstance(d.get("message"), dict) else {}
            if d.get("type") == "user":
                text = _text_of(m.get("content"))
                if (text is None or not text.strip() or d.get("isMeta") or d.get("isCompactSummary")
                        or d.get("isSidechain") or text.lstrip().startswith(_NOT_SENT)):
                    continue
                t = _epoch(d.get("timestamp"))
                if t is None:
                    continue
                msg = owner_message(text)
                kind = msg["kind"]
                if d.get("entrypoint") == "cli" and kind == "owner":
                    kind = "terminal"
                cur, last_id = dict({"t": t, "you": msg["text"], "kind": kind, "reply": "", "reply_t": None},
                                    **{k: msg[k] for k in ("selection", "notes") if k in msg}), None
                turns.append(cur)
            elif d.get("type") == "assistant" and cur is not None and not d.get("isSidechain"):
                text = _text_of(m.get("content"))
                if not text:
                    continue
                # one message may come as several lines (one per block): join those, else the last wins
                cur["reply"] = cur["reply"] + "\n\n" + text if m.get("id") and m.get("id") == last_id else text
                cur["reply_t"], last_id = _epoch(d.get("timestamp")), m.get("id")
    return turns


def history_turns(folder, before, n=HISTORY_PAGE, known=()):
    """The n turns of the agent in folder that started before epoch `before`, oldest first, from every
    transcript whose session started there (also those a New chat ended), and whether older ones
    remain: (turns, more). known: reply texts the panel already shows (agents.json), dropped from a
    turn at the seam so it isn't shown twice."""
    folder = os.path.realpath(folder)
    found = []
    for path in glob.glob(os.path.join(TRANSCRIPTS, "*", "*.jsonl")):
        cwd = session_cwd(path)
        if cwd and os.path.realpath(cwd) == folder:
            found.extend(session_turns(path))
    known = {k.strip() for k in known if k}
    older = sorted((x for x in found if x["t"] < before), key=lambda x: x["t"])
    page = older[-n:] if n > 0 else []
    out = []
    for x in page:
        reply = "" if x["reply"].strip() in known else x["reply"]
        out.append(dict({"t": x["t"], "time": _local(x["t"]), "you": x["you"], "kind": x["kind"],
                         "reply": reply, "reply_time": _local(x["reply_t"]) if x["reply_t"] else "",
                         "shown": bool(x["reply"]) and not reply},
                        **{k: x[k] for k in ("selection", "notes") if k in x}))
    return out, len(older) > len(page)


def _local(t):
    return datetime.datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M:%S")


def command_output(text):
    """The output of the shell commands (Bash tool) in transcript lines text: only what a command printed.
    Not the prompt or an automatic message (a "Jobs finished: <id>" message would start a wait on that
    id again, a loop), nor the agent's own words, nor files it read."""
    bash, out = set(), []
    for line in text.splitlines():
        try:
            e = json.loads(line)
            content = e["message"]["content"]
        except (ValueError, KeyError, TypeError):
            continue
        if not isinstance(content, list):
            continue
        for c in content:
            if not isinstance(c, dict):
                continue
            if c.get("type") == "tool_use" and c.get("name") == "Bash":
                bash.add(c.get("id"))
            elif c.get("type") == "tool_result" and c.get("tool_use_id") in bash:
                r = c.get("content")
                if isinstance(r, list):
                    r = "\n".join(x.get("text", "") for x in r if isinstance(x, dict))
                if isinstance(r, str):
                    out.append(r)
    return "\n".join(out)


def submitted_jobs(session_id, offset):
    """Job ids (job_ids) printed by the commands of the session's transcript after byte offset (this
    run's part; command_output)."""
    path = transcript(session_id)
    if not path:
        return []
    try:
        with open(path, "rb") as f:
            f.seek(offset)
            text = f.read().decode("utf-8", "replace")
    except OSError:
        return []
    return job_ids(command_output(text))


class RunCancelled(Exception):
    pass


def signal_group(p, sig):
    """Send sig to the run's process group (it may have exited already)."""
    try:
        os.killpg(p.pid, sig)
    except OSError:
        pass


def stop_process(p):
    """SIGTERM a claude run and the commands it started (its own process group), SIGKILL
    whatever is left after 10 s."""
    signal_group(p, signal.SIGTERM)
    t = threading.Timer(10, signal_group, args=(p, signal.SIGKILL))
    t.daemon = True
    t.start()


class LiveRun:
    """A running claude driven over stream-json: its stdin, and (ask mode) its permission prompts
    waiting for the owner. Agents.lock guards pending, granted and the waiting clock."""
    def __init__(self, proc):
        self.proc, self.lock = proc, threading.Lock()
        self.pending = {}       # request_id -> its can_use_tool request
        self.granted = set()    # rules the owner answered "Always allow" during this run
        self.waited, self.since = 0.0, None
        self.timed_out, self.err = False, ""
        self.error = None       # an assistant message's "error" (e.g. "authentication_failed")

    def send(self, msg):
        with self.lock:
            try:
                self.proc.stdin.write(json.dumps(msg).encode() + b"\n")
                self.proc.stdin.flush()
            except (OSError, ValueError):
                pass    # the run has ended

    def close(self):
        with self.lock:
            try:
                self.proc.stdin.close()
            except OSError:
                pass

    def waiting(self):
        """Total time this run has spent waiting for the owner's answers."""
        return self.waited + (time.time() - self.since if self.since else 0)

    def hold(self, rid, req):
        self.pending[rid] = req
        self.since = self.since or time.time()

    def release(self, rid):
        req = self.pending.pop(rid, None)
        if req is not None and not self.pending and self.since:
            self.waited += time.time() - self.since
            self.since = None
        return req
