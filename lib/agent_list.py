#!/usr/bin/env python3
"""Regenerate the agent list, <root>/www/index.html: a link to every agent (a folder holding an
index.html) under <root>.

Usage: agent_list.py [ROOT] [--sizes]   (ROOT defaults to the top of the git repo holding the
current directory; DirAI build runs it for the tree you are in.)

Skipped folders: PRUNE_DIRS anywhere, other trees' www/ data folders, and the tree's dirai.json
"exclude" list (folder names anywhere, or tree-relative paths with a slash).

Each row shows the size of everything under the agent's folder. Sizes are cached in
www/agent_sizes.json together with the agent's index.html mtime, and a folder is measured again
only when its index.html changed (or is new): a normal run uses the cache and, if any agent needs
measuring, starts "agent_list.py ROOT --sizes" in the background, which measures just those
folders, updates the cache and rewrites the list.

Each row also shows the tokens used in the last 5 hours (rolling) by the Claude Code sessions run
in that folder (or a subfolder not holding an index.html of its own), read from the transcripts in
~/.claude/projects (input + cache writes + cache reads + output, subagents included; the all-time
total and breakdown on hover). Per-transcript sums, and the last 5 hours in 10-minute buckets, are
cached in www/agent_tokens.json, keyed by file size and mtime: an unchanged transcript isn't re-read,
its buckets just age out of the window.

Each run prints how long each step took (find agents, size cache, measure sizes, tokens,
write index.html).

Links are relative (../<path>), so they work both when the list is opened from an
rsync'd copy of the HTML files and when ROOT is served over HTTP.
"""
import calendar
import datetime
import html
import json
import os
import re
import stat
import subprocess
import sys
import time

import colleague_search
import dirai_config

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
ROOT = os.path.abspath(ARGS[0]) if ARGS else \
    subprocess.run(["git", "rev-parse", "--show-toplevel"], stdout=subprocess.PIPE,
                   universal_newlines=True, check=True).stdout.strip()
TITLE = ROOT   # agent list heading: the tree's path
OUT = os.path.join(ROOT, "www", "index.html")
SIZES = os.path.join(ROOT, "www", "agent_sizes.json")
SIZE_LOCK = SIZES + ".lock"
TOKENS = os.path.join(ROOT, "www", "agent_tokens.json")
TRANSCRIPTS = dirai_config.TRANSCRIPTS
RECENT_S = 5 * 3600     # the Tokens column: tokens of the last 5 hours, rolling
BUCKET_S = 600          # counted in 10-minute buckets (the list is rebuilt every 10 minutes too)
PRUNE_DIRS = {".git", "node_modules", "__pycache__", ".claude", ".venv", "venv", "site-packages",
              ".tox", ".mypy_cache", ".pytest_cache", ".ipynb_checkpoints"}
_EXCLUDE = dirai_config.tree_config(ROOT)["exclude"]
PRUNE_DIRS |= {e.strip("/") for e in _EXCLUDE if "/" not in e.strip("/")}
PRUNE_PATHS = {os.path.join(ROOT, e.strip("/")) for e in _EXCLUDE if "/" in e.strip("/")}


def keep_dir(dirpath, name):
    """False for folders the agent scan skips."""
    full = os.path.join(dirpath, name)
    if name in PRUNE_DIRS or full in PRUNE_PATHS:
        return False
    # another tree's data folder (its agent list, threads, caches)
    return not (name == "www" and os.path.isfile(os.path.join(full, "dirai.json")))
TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)


def index_title(path):
    # Only look near the top: big plotly index.html files carry unrelated <title> tags in SVG/JS.
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            head = f.read(4096)
    except OSError:
        return ""
    m = TITLE_RE.search(head)
    return " ".join(m.group(1).split()) if m else ""


class Steps:
    """Wall time of each step, printed as it finishes."""
    def __init__(self):
        self.start = self.last = time.time()

    def done(self, name, detail=""):
        now = time.time()
        print("  %-18s %7.2fs  %s" % (name, now - self.last, detail), flush=True)
        self.last = now

    def total(self):
        print("  %-18s %7.2fs" % ("total", time.time() - self.start), flush=True)


def find_agents(stats=None):
    """Agents, newest first. "dir" is the agent's folder relative to ROOT ("" for ROOT itself)."""
    agents = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        if stats is not None:
            stats["walked"] = stats.get("walked", 0) + 1
        dirnames[:] = sorted(d for d in dirnames if keep_dir(dirpath, d))
        if "index.html" not in filenames:
            continue
        full = os.path.join(dirpath, "index.html")
        if full == OUT:
            continue
        rel_dir = os.path.relpath(dirpath, ROOT)
        agents.append({"dir": "" if rel_dir == "." else rel_dir, "title": index_title(full),
                      "mtime": os.path.getmtime(full)})
    agents.sort(key=lambda p: p["mtime"], reverse=True)
    return agents


def folder_size(path):
    """Bytes of all regular files under path (symlinks and PRUNE_DIRS skipped)."""
    total = 0
    for dirpath, dirnames, filenames in os.walk(path):
        dirnames[:] = [d for d in dirnames if d not in PRUNE_DIRS]
        for name in filenames:
            try:
                st = os.lstat(os.path.join(dirpath, name))
            except OSError:
                continue
            if not stat.S_ISLNK(st.st_mode):
                total += st.st_size
    return total


def load_cache():
    try:
        return dirai_config.load_json(SIZES, {}).get("agents", {})
    except AttributeError:
        return {}


def save_cache(cache):
    dirai_config.save_json(SIZES, {"agents": cache}, indent=1)


def stale(agents, cache):
    """Agents whose folder size is missing or older than their index.html."""
    return [p for p in agents if cache.get(p["dir"], {}).get("mtime") != p["mtime"]]


def measure_in_background():
    """Start a detached --sizes run unless one is already going (lock younger than 1 h)."""
    try:
        if time.time() - os.path.getmtime(SIZE_LOCK) < 3600:
            return
        os.remove(SIZE_LOCK)
    except OSError:
        pass
    try:
        os.close(os.open(SIZE_LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except OSError:
        return
    subprocess.Popen([sys.executable, os.path.abspath(__file__), ROOT, "--sizes"],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)


def stamp(ts):
    """Epoch seconds of a transcript timestamp ("2026-12-04T02:14:47.606Z", UTC), or None."""
    try:
        return calendar.timegm(time.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S"))
    except (TypeError, ValueError):
        return None


def transcript_usage(path, now=None):
    """cwd, [input, cache write, cache read, output] tokens of one transcript, and the tokens of its
    last RECENT_S by BUCKET_S bucket ({bucket start: tokens}, keys as strings for the JSON cache).
    A message split over several lines repeats its usage, so count each message id once."""
    since = (now or time.time()) - RECENT_S
    cwd, tok, seen, recent = None, [0, 0, 0, 0], set(), {}
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if cwd and '"usage"' not in line:
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            cwd = cwd or d.get("cwd")
            m = d.get("message")
            u = m.get("usage") if isinstance(m, dict) else None
            if not isinstance(u, dict) or m.get("id") in seen:
                continue
            seen.add(m.get("id"))
            n = 0
            for i, k in enumerate(("input_tokens", "cache_creation_input_tokens",
                                   "cache_read_input_tokens", "output_tokens")):
                tok[i] += u.get(k) or 0
                n += u.get(k) or 0
            t = stamp(d.get("timestamp"))
            if t is not None and t >= since:
                b = str(int(t // BUCKET_S * BUCKET_S))
                recent[b] = recent.get(b, 0) + n
    return cwd, tok, recent


def session_tokens(agents, stats=None, now=None):
    """{agent dir: {"tok": [in, cache write, cache read, out], "sessions": n, "recent": tokens of the
    last RECENT_S}}. A transcript goes to the deepest agent folder holding its cwd; subagent
    transcripts add tokens, not sessions."""
    now = now or time.time()
    since = now - RECENT_S
    cache = dirai_config.load_json(TOKENS, {})
    new = {}
    for dirpath, dirnames, filenames in os.walk(TRANSCRIPTS):
        for name in filenames:
            if not name.endswith(".jsonl"):
                continue
            path = os.path.join(dirpath, name)
            try:
                st = os.stat(path)
            except OSError:
                continue
            key = [st.st_size, st.st_mtime]
            c = cache.get(path)
            if stats is not None:
                stats["files"] = stats.get("files", 0) + 1
            if not c or c["key"] != key or "recent" not in c:   # "recent": caches from before 2026-12
                if stats is not None:
                    stats["read"] = stats.get("read", 0) + 1
                try:
                    cwd, tok, recent = transcript_usage(path, now)
                except OSError:
                    continue
                c = {"key": key, "cwd": cwd, "tok": tok, "recent": recent,
                     "sub": "subagents" in dirpath.split(os.sep)}
            else:   # unchanged: its buckets only age, so drop those out of the window
                c = dict(c, recent={b: n for b, n in c["recent"].items() if int(b) + BUCKET_S > since})
            new[path] = c
    try:
        dirai_config.save_json(TOKENS, new)
    except OSError:
        pass
    roots = {os.path.abspath(ROOT), os.path.realpath(ROOT)}
    dirs = {p["dir"] for p in agents}
    out = {}
    for c in new.values():
        cwd = c["cwd"]
        if not cwd:
            continue
        rel = next((os.path.relpath(cwd, r) for r in roots if dirai_config.within(cwd, r)), None)
        if rel is None:
            continue
        rel = "" if rel == "." else rel
        while rel not in dirs and rel:
            rel = os.path.dirname(rel)
        if rel not in dirs:
            continue
        o = out.setdefault(rel, {"tok": [0, 0, 0, 0], "sessions": 0, "recent": 0})
        o["tok"] = [a + b for a, b in zip(o["tok"], c["tok"])]
        o["sessions"] += 0 if c["sub"] else 1
        o["recent"] += sum(n for b, n in c["recent"].items() if int(b) + BUCKET_S > since)
    return out


def human_count(n):
    for unit in ("", "K", "M", "G"):
        if n < 1000 or unit == "G":
            return "%d" % n if unit == "" else "%.1f%s" % (n, unit)
        n /= 1000.0


def human_size(n):
    for unit in ("B", "K", "M", "G", "T"):
        if n < 1024 or unit == "T":
            return "%.0f%s" % (n, unit) if unit == "B" else "%.1f%s" % (n, unit)
        n /= 1024.0


def last_chat(root=None):
    """{agent dir: epoch seconds of the last message in its chat}, from www/agents.json (the thread's last
    "time", written by agents.py in this machine's local time). Agents with no thread are left out."""
    data = dirai_config.load_json(os.path.join(root or ROOT, "www", "agents.json"), {})
    out = {}
    for d, st in (data.items() if isinstance(data, dict) else ()):
        try:
            out[d] = time.mktime(time.strptime(st["thread"][-1]["time"], "%Y-%m-%d %H:%M:%S"))
        except (KeyError, IndexError, TypeError, ValueError):
            pass
    return out


def render(agents, cache, tokens, chat=None):
    rows = []
    chat = chat or {}
    for p in agents:
        label = html.escape(p["dir"] + "/" if p["dir"] else "(top)")
        href = html.escape("../" + (p["dir"] + "/" if p["dir"] else "") + "index.html", quote=True)
        title = html.escape(p["title"]) if p["title"] else ""
        when = datetime.datetime.fromtimestamp(p["mtime"]).strftime("%Y-%m-%d %H:%M")
        c = cache.get(p["dir"])
        if c and c.get("mtime") == p["mtime"]:
            measured = datetime.datetime.fromtimestamp(c["measured"]).strftime("%Y-%m-%d %H:%M")
            size = '<td class="num" data-v="%d" title="measured %s">%s</td>' % (
                c["size"], measured, human_size(c["size"]))
        else:
            size = '<td class="num" data-v="-1" title="being measured">&hellip;</td>'
        t = tokens.get(p["dir"])
        if t:
            tok = '<td class="num" data-v="%d" title="last 5 hours: %s&#10;all time: %s in %d session%s&#10;input %s&#10;cache write %s&#10;cache read %s&#10;output %s">%s</td>' % (
                t["recent"], human_count(t["recent"]), human_count(sum(t["tok"])), t["sessions"],
                "" if t["sessions"] == 1 else "s", *(human_count(x) for x in t["tok"]),
                human_count(t["recent"]) if t["recent"] else "")
        else:
            tok = '<td class="num" data-v="0"></td>'
        # Last chat: the thread's last message; an agent never chatted with shows its index.html time, marked "(file)"
        c_ts = chat.get(p["dir"])
        if c_ts:
            c_when = datetime.datetime.fromtimestamp(c_ts).strftime("%Y-%m-%d %H:%M")
            last = '<td class="num chat" data-v="%d" title="last chat message; index.html changed %s">%s</td>' % (c_ts, when, c_when)
        else:
            last = '<td class="num chat nochat" data-v="%d" title="no chat yet: the time of index.html">%s (file)</td>' % (
                p["mtime"], when)
        rows.append('<tr><td data-v="%s"><a href="%s">%s</a>%s</td>%s<td class="num" data-v="%d">%s</td>%s%s</tr>'
                    % (label, href, label, '<div class="sub">%s</div>' % title if title else "",
                       last, p["mtime"], when, size, tok))
    generated = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    return TEMPLATE.format(title=html.escape(TITLE), count=len(agents), generated=generated, rows="\n".join(rows))


TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
  :root {{ --bg:#fff; --fg:#1d1d1f; --muted:#6e6e73; --line:#e5e5ea; --link:#0b63ce; }}
  @media (prefers-color-scheme: dark) {{
    :root {{ --bg:#1c1c1e; --fg:#f2f2f7; --muted:#a1a1a6; --line:#38383a; --link:#5aa9ff; }}
  }}
  body {{ background:var(--bg); color:var(--fg); font-family:system-ui,sans-serif;
         max-width:none; margin:2rem 0; padding:0 clamp(16px, 3vw, 48px) 6rem; }}
  h1 {{ margin-bottom:.25rem; }}
  .meta, .sub {{ color:var(--muted); font-size:.85rem; }}
  input {{ width:100%; box-sizing:border-box; padding:.5rem .75rem; margin:1rem 0;
          font-size:1rem; border:1px solid var(--line); border-radius:6px;
          background:var(--bg); color:var(--fg); }}
  table {{ width:100%; border-collapse:collapse; }}
  th, td {{ text-align:left; padding:.45rem .5rem; border-bottom:1px solid var(--line);
           vertical-align:top; }}
  th {{ font-size:.8rem; color:var(--muted); font-weight:600; cursor:pointer; user-select:none; white-space:nowrap; }}
  th:hover {{ color:var(--fg); }}
  td a {{ color:var(--link); text-decoration:none; word-break:break-all; }}
  td a:hover {{ text-decoration:underline; }}
  tr.pin-last td {{ border-bottom:2px solid var(--muted); }}
  .nochat {{ font-style:italic; opacity:.75; }}
  .num {{ white-space:nowrap; color:var(--muted); font-variant-numeric:tabular-nums; }}
</style>
</head>
<body>
<h1>{title}</h1>
<div class="meta"></div>
<!-- {count} agents, generated {generated}. The visible line was removed (owner, 2026-11-09); the empty
     .meta stays as the anchor web/agent_list.js puts its rows after -->

<input id="q" type="search" placeholder="Filter by folder or title&hellip;" autofocus>
<table>
<thead><tr><th data-col="0">Agent</th>
  <th data-col="1" title="the last message in the agent's chat; (file) = no chat yet, the time of index.html">Last chat</th>
  <th data-col="2" title="when the agent's index.html last changed (also by edits from the shell)">Modified</th>
  <th data-col="3" title="everything under the agent's folder; re-measured when its index.html changes">Folder size</th>
  <th data-col="4" title="tokens of the Claude Code sessions run in this folder in the last 5 hours, rolling (input + cache write + cache read + output); hover a cell for the all-time total and the breakdown">Tokens (5 h)</th></tr></thead>
<tbody id="rows">
{rows}
</tbody>
</table>
<script>
  const q = document.getElementById("q");
  const tbody = document.getElementById("rows");
  // the rows are read each time: the owner view adds other machines' agents to this table
  const rows = () => [...tbody.querySelectorAll("tr")];
  q.addEventListener("input", () => {{
    const terms = q.value.toLowerCase().split(/\\s+/).filter(Boolean);
    for (const r of rows()) {{
      const text = r.textContent.toLowerCase();
      r.hidden = !terms.every(t => text.includes(t));
    }}
  }});
  // Sorted by Last chat, newest first, until a header is clicked (again to reverse; a third click on the
  // same column returns to the default). The choice is kept in localStorage (key -2: columns changed when
  // Last chat was added). Rows the status-badge script marks data-pin (agents waiting for an answer) stay
  // on top. diraiResort is called after adding rows.
  const DEFAULT_SORT = [1, -1];
  let sortCol = 1, sortDir = -1;
  try {{
    const s = JSON.parse(localStorage.getItem("dirai-agent-sort-2") || "null");
    if (s && s[0] >= 0 && s[0] <= 4 && (s[1] === 1 || s[1] === -1)) [sortCol, sortDir] = s;
  }} catch (e) {{}}
  function resort() {{
    const key = r => r.children[sortCol].dataset.v || "";
    const pin = r => r.dataset.pin ? 0 : 1;
    const rs = rows().sort((a, b) => (pin(a) - pin(b)) ||
      (sortCol === 0 ? sortDir * key(a).localeCompare(key(b)) : sortDir * (key(a) - key(b))));
    rs.forEach(r => {{ tbody.appendChild(r); r.classList.remove("pin-last"); }});
    const pinned = rs.filter(r => r.dataset.pin);
    if (pinned.length && pinned.length < rs.length) pinned[pinned.length - 1].classList.add("pin-last");
    document.querySelectorAll("th[data-col]").forEach(h => {{
      h.textContent = h.textContent.replace(/ [▲▼]$/, "");
      if (+h.dataset.col === sortCol) h.textContent += sortDir > 0 ? " ▲" : " ▼";
    }});
  }}
  window.diraiResort = resort;
  document.querySelectorAll("th[data-col]").forEach(th => th.addEventListener("click", () => {{
    const col = +th.dataset.col, first = col === 0 ? 1 : -1;   // names A-Z first, numbers largest first
    if (sortCol === col && sortDir === -first) [sortCol, sortDir] = DEFAULT_SORT;   // third click: default
    else [sortCol, sortDir] = [col, sortCol === col ? -sortDir : first];
    try {{ localStorage.setItem("dirai-agent-sort-2", JSON.stringify([sortCol, sortDir])); }} catch (e) {{}}
    resort();
  }}));
  resort();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    measuring = "--sizes" in sys.argv[1:]
    steps = Steps()
    try:
        walk = {}
        agents = find_agents(walk)
        steps.done("find agents", "%d folders walked, %d agents" % (walk.get("walked", 0), len(agents)))
        cache = load_cache()
        todo = stale(agents, cache)
        steps.done("size cache", "%d of %d folders stale" % (len(todo), len(agents)))
        if measuring:
            took = []
            for p in todo:
                t0 = time.time()
                cache[p["dir"]] = {"mtime": p["mtime"], "measured": time.time(),
                                   "size": folder_size(os.path.join(ROOT, p["dir"]))}
                took.append((time.time() - t0, p["dir"] or "(top)"))
            known = {p["dir"] for p in agents}
            cache = {d: v for d, v in cache.items() if d in known}   # forget removed agents
            save_cache(cache)
            slowest = ", ".join("%s %.1fs" % (d, t) for t, d in sorted(took, reverse=True)[:3])
            steps.done("measure sizes", "%d folders%s" % (len(todo), "; slowest: " + slowest if took else ""))
        elif todo:
            measure_in_background()
            steps.done("measure sizes", "started in background for %d folders" % len(todo))
        else:
            steps.done("measure sizes", "nothing to measure")
        tstats = {}
        tokens = session_tokens(agents, tstats)
        steps.done("tokens", "%d transcripts, %d read, %d cached, %d agents with sessions" % (
            tstats.get("files", 0), tstats.get("read", 0),
            tstats.get("files", 0) - tstats.get("read", 0), len(tokens)))
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        with open(OUT + ".tmp", "w", encoding="utf-8") as f:
            f.write(render(agents, cache, tokens, last_chat()))
        os.replace(OUT + ".tmp", OUT)
        steps.done("write index.html")
        try:    # the Colleagues box searches this (server.py: /_review/colleague_search)
            colleague_search.save_index(ROOT, colleague_search.build_index(ROOT, agents))
        except OSError as e:
            print("  colleague index not written: %s" % e)
        steps.done("colleague index")
        steps.total()
    finally:
        if measuring:
            try:
                os.remove(SIZE_LOCK)
            except OSError:
                pass
    print("Wrote %s (%d agents%s)" % (OUT, len(agents),
                                      ", measured %d folders" % len(todo) if measuring else ""))
