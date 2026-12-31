"""Move or rename an agent's folder and keep its session (proposal 83, copies/improvement/move-agent).

A plain `mv a/old b/new` starts the agent over: DirAI keeps its record under the path relative to the
tree (www/agents.json), and Claude finds a transcript only in the project folder named after the
agent's absolute path (~/.claude/projects/<mangled path>/<session>.jsonl). move() carries all of it,
for the agent and every agent inside its folder:

  1. check(): refused while any of them is working or queued or has running jobs, when the target
     exists, is not a plain folder name inside the tree, lies inside the folder itself, or is on
     another file system (D2a: os.rename only, never copy-then-delete).
  2. The Claude transcripts are copied (not moved) to the new project folders; the old copy is deleted
     after the first run there that replied (forget_old_transcripts(), D3c). Codex finds its logs by
     id from any folder, so a Codex session needs nothing.
  3. os.rename of the folder; then, in the state the caller saves: the keys, every other agent's
     references (colleagues, coll_mode, team, team_hops, team_removed, request to/from/asker/for) and
     a thread note. The same references in every agent's .notes.json.
  4. www/: favorites.json, shares.json targets and mode, before_run/ and after_run/ baselines.
  5. Links (D4b, rewrite_links()): relative links in the moved pages that leave the folder, and links in
     the other pages into it, are rewritten for the new place. A page whose agent is working is skipped
     and named in the result.

Command line (the server must be stopped; while it runs use Move... on the agent's page):
  python3 agent_move.py ROOT OLD NEW [--dry-run]
"""
import json
import os
import posixpath
import re
import shutil
import sys

import dirai_config
import jobs
import notes as sticky

NAME_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.+-]*$")     # as server.py's New agent: no "..", no hidden folders
MANGLE_MAX = 200        # Claude shortens longer project-folder names (and adds a hash): not copied, said so
PATH_LISTS = ("colleagues", "team", "team_removed", "for")
PATH_KEYS = ("coll_mode", "team_hops")
PATH_STRS = ("to", "from", "asker")
LINK_RE = re.compile(r"""(\b(?:href|src)\s*=\s*)(["'])(.*?)\2""", re.I | re.S)
SKIP_DIRS = ("node_modules", "__pycache__")


def mangle(folder):
    """The name Claude gives the project folder of an absolute path: every character other than a
    letter or digit becomes "-" (checked against ~/.claude/projects, e.g. -home-kuang-work-my-assistant-x)."""
    return re.sub(r"[^A-Za-z0-9]", "-", folder)


def project_dir(folder):
    return os.path.join(dirai_config.TRANSCRIPTS, mangle(folder))


def renamed(p, old, new):
    """p with the prefix old replaced by new, if p is old or inside it; else p."""
    if isinstance(p, str) and (p == old or p.startswith(old + "/")):
        return new + p[len(old):]
    return p


def inside(p, old):
    return p == old or p.startswith(old + "/")


def rewrite_refs(x, old, new):
    """x (an agents.json entry, a note, ...) with every reference to an agent under old renamed."""
    if isinstance(x, list):
        return [rewrite_refs(v, old, new) for v in x]
    if not isinstance(x, dict):
        return x
    out = {}
    for k, v in x.items():
        if k in PATH_LISTS and isinstance(v, list):
            v = [renamed(p, old, new) for p in v]
        elif k in PATH_KEYS and isinstance(v, dict):
            v = {renamed(p, old, new): w for p, w in v.items()}
        elif k in PATH_STRS and isinstance(v, str):
            v = renamed(v, old, new)
        else:
            v = rewrite_refs(v, old, new)
        out[k] = v
    return out


def rewrite_state(data, old, new):
    """agents.json's {agent: entry} after the move (a new dict)."""
    return {renamed(a, old, new): rewrite_refs(st, old, new) for a, st in data.items()}


def clean_rel(rel):
    parts = [p for p in (rel or "").strip().strip("/").split("/") if p]
    if not parts or not all(NAME_RE.match(p) for p in parts) or parts[0] == dirai_config.DATA:
        return None
    return "/".join(parts)


def agents_under(root, old):
    """old and the agents inside its folder (folders holding index.html), as tree paths."""
    top = os.path.join(root, old)
    out = []
    for d, subs, files in os.walk(top):
        subs[:] = sorted(s for s in subs if not s.startswith(".") and s not in SKIP_DIRS)
        if "index.html" in files:
            rel = os.path.relpath(d, root)
            out.append(rel)
    return out


def _st_dev(path):
    while not os.path.exists(path):
        path = os.path.dirname(path)
    return os.stat(path).st_dev


def check(root, old, new, data, job_check=True):
    """Why old can't move to new now, or None."""
    if not old or not os.path.isfile(os.path.join(root, old, "index.html")):
        return "%s is not an agent of this tree" % (old or "The tree's top")
    if os.path.realpath(os.path.join(root, old)) != os.path.join(os.path.realpath(root), old):
        return "%s is reached through a symbolic link: move the real folder" % old
    if clean_rel(new) != new:
        return ("The new path must be a folder inside the tree: letters, digits, _ . + -; "
                "no '..', hidden or www/ folders")
    if new == old:
        return "That is where it is already"
    if inside(new, old):
        return "%s is inside the folder being moved" % new
    target = os.path.join(root, new)
    if os.path.lexists(target):
        return "%s exists already" % new
    up = os.path.dirname(target)
    while not os.path.exists(up):
        up = os.path.dirname(up)
    if not dirai_config.within(os.path.realpath(up), os.path.realpath(root)):
        return "%s is outside the tree (a symbolic link on the way)" % new
    if not os.path.isdir(up):
        return "%s is a file, not a folder" % os.path.relpath(up, root)
    if _st_dev(os.path.dirname(target)) != os.stat(os.path.join(root, old)).st_dev:
        return "%s is on another disk: Move works within one file system only" % new
    for a in agents_under(root, old):
        if (data.get(a) or {}).get("status") in ("working", "queued"):
            return "A run is going in %s: wait for it, or cancel it" % a
    if job_check:
        try:
            running = jobs.agent_jobs(os.path.join(root, old))
        except Exception:
            running = []
        if running:
            return "%d job(s) are running in %s (e.g. %s): moving would leave them writing to the old folder" % (
                len(running), old, running[0].get("id"))
    return None


def _transcript_moves(root, old, new, data):
    """[(agent, session, old .jsonl or None, new project folder or None)] for the moved agents' Claude sessions."""
    out, real = [], os.path.realpath(root)     # Claude names the folder after the run's real cwd
    for a in agents_under(root, old):
        sid = (data.get(a) or {}).get("session_id")
        if not sid:
            continue
        src = os.path.join(project_dir(os.path.join(real, a)), sid + ".jsonl")
        if not os.path.isfile(src):
            src = _newest(sid)
        dest = os.path.join(real, renamed(a, old, new))
        out.append((a, sid, src, project_dir(dest) if len(mangle(dest)) <= MANGLE_MAX else None))
    return out


def _newest(sid):
    import glob
    paths = glob.glob(os.path.join(dirai_config.TRANSCRIPTS, "*", sid + ".jsonl"))
    return max(paths, key=os.path.getmtime) if paths else None


def _size(path):
    total = os.path.getsize(path)
    sub = path[:-len(".jsonl")]
    for d, _, files in os.walk(sub):
        total += sum(os.path.getsize(os.path.join(d, f)) for f in files)
    return total


def plan(root, old, new, data):
    """What move() would change, for the confirm (dry run)."""
    moved = agents_under(root, old)
    tr = _transcript_moves(root, old, new, data)
    users = sorted(a for a, st in data.items() if not inside(a, old)
                   and any(inside(c, old) for c in (st.get("colleagues") or []) + (st.get("team") or [])))
    links = rewrite_links(root, old, new, data, dry_run=True)
    return {"from": old, "to": new, "agents": moved,
            "records": sum(1 for a in moved if a in data),
            "transcripts": [{"agent": a, "session": s, "bytes": _size(src) if src else 0, "found": bool(src),
                             "copied": bool(src and dst)} for a, s, src, dst in tr],
            "colleague_of": users, "links": links}


def copy_transcripts(root, old, new, data):
    """Copy each moved agent's Claude transcript (and its <id>/ folder: subagents) to the project folder
    of its new path. Returns {new agent path: {session: old .jsonl}} and the warnings."""
    done, warn = {}, []
    for a, sid, src, dst in _transcript_moves(root, old, new, data):
        if not src:
            warn.append("%s: no transcript found for session %s" % (a, sid))
            continue
        if not dst:
            warn.append("%s: its new path is too long for Claude's project folder name; transcript not copied" % a)
            continue
        if os.path.dirname(src) == dst:
            continue
        os.makedirs(dst, exist_ok=True)
        to = os.path.join(dst, sid + ".jsonl")
        if not (os.path.isfile(to) and os.path.getsize(to) >= os.path.getsize(src)):
            shutil.copyfile(src, to)          # copyfile, not copy2: the copy is the newest (claude_run.transcript)
        sub = src[:-len(".jsonl")]
        if os.path.isdir(sub):
            shutil.copytree(sub, os.path.join(dst, sid), dirs_exist_ok=True)
        done.setdefault(renamed(a, old, new), {})[sid] = src
    return done, warn


def forget_old_transcripts(st, session):
    """D3c: after a run of a moved agent that replied, delete the old copies of its transcripts (the new
    copy is in use). st: its agents.json entry (changed: "moved_transcripts" dropped)."""
    import glob
    old = st.pop("moved_transcripts", None) or {}
    for sid, src in old.items():
        if not os.path.isfile(src):
            continue
        others = [p for p in glob.glob(os.path.join(dirai_config.TRANSCRIPTS, "*", sid + ".jsonl")) if p != src]
        # another copy at least as new: the copy is made in the same clock tick as the last write of the
        # old one can be, so a tie of mtimes counts (max() then picked either one: a flaky test on CI)
        if others and max(os.path.getmtime(p) for p in others) >= os.path.getmtime(src):
            try:
                os.remove(src)
                shutil.rmtree(src[:-len(".jsonl")], ignore_errors=True)
            except OSError:
                pass


def _www_files(root, old, new):
    """favorites.json, shares.json (targets, mode), before_run/ and after_run/ for the moved agents."""
    www = dirai_config.data_dir(root)
    fav = os.path.join(www, "favorites.json")
    if os.path.isfile(fav):
        dirai_config.save_json(fav, [renamed(p, old, new) for p in dirai_config.load_json(fav, [])])
    sh = os.path.join(www, "shares.json")
    if os.path.isfile(sh):
        s = dirai_config.load_json(sh, {})
        for k in ("targets", "mode"):
            if isinstance(s.get(k), dict):
                s[k] = {renamed(a, old, new): v for a, v in s[k].items()}
        dirai_config.save_json(sh, s)
    enc_old, enc_new = old.replace("/", "%2F"), new.replace("/", "%2F")
    for sub in ("before_run", "after_run"):
        d = os.path.join(www, sub)
        for n in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            for sep in (".", "%2F"):
                if n.startswith(enc_old + sep):
                    os.replace(os.path.join(d, n), os.path.join(d, enc_new + n[len(enc_old):]))
                    break


def _notes_files(root, old, new, agents):
    """The request references in each agent's .notes.json."""
    for a in agents:
        d = os.path.join(root, a)
        if not os.path.isfile(sticky.path(d)):
            continue
        with sticky._locked(d):
            got = sticky.load(d)
            fixed = rewrite_refs(got, old, new)
            if fixed != got:
                sticky._save(d, fixed)


def _owner(root, rel_file):
    """The agent whose page rel_file belongs to: the nearest folder at or above it holding index.html."""
    d = posixpath.dirname(rel_file)
    while True:
        if os.path.isfile(os.path.join(root, d, "index.html")):
            return d
        if not d:
            return ""
        d = posixpath.dirname(d)


def _fix_url(url, page_dir, new_page_dir, old, new):
    """url as written in a page in page_dir (tree path), for that page now in new_page_dir; or None."""
    if not url or url.startswith(("#", "//", "?")) or re.match(r"[A-Za-z][A-Za-z0-9+.-]*:", url):
        return None
    m = re.match(r"([^?#]*)(.*)$", url, re.S)
    path, rest = m.group(1), m.group(2)
    if not path:
        return None
    slash = "/" if path.endswith("/") else ""
    if path.startswith("/"):
        target = posixpath.normpath(path[1:]) if path != "/" else ""
        if not inside(target, old):
            return None
        return "/" + renamed(target, old, new) + slash + rest
    target = posixpath.normpath(posixpath.join(page_dir, path))
    if target == ".":
        target = ""
    if target == ".." or target.startswith("../"):
        return None             # above the tree
    want = renamed(target, old, new)
    now = posixpath.normpath(posixpath.join(new_page_dir, path))
    if (now if now != "." else "") == want:
        return None             # still right (a link inside the moved folder, or not about it)
    rel = posixpath.relpath(want or ".", new_page_dir or ".")
    rel = "./" if rel == "." and slash else rel + (slash if rel != "." else "")
    return rel + rest


def rewrite_links(root, old, new, data, dry_run=False):
    """D4b: the links in the tree's .html pages that the move breaks, rewritten (both ways: the moved
    pages' links out of the folder, the other pages' links into it). Call after the folder moved (or with
    dry_run before: nothing written). {"pages": [{"page", "links"}], "skipped": [page whose agent works]}."""
    working = {a for a, st in data.items() if (st or {}).get("status") in ("working", "queued")}
    base = new if not dry_run else old
    pages, skipped = [], []
    for d, subs, files in os.walk(root):
        rel_d = os.path.relpath(d, root)
        rel_d = "" if rel_d == "." else rel_d
        subs[:] = sorted(s for s in subs if not s.startswith(".") and s not in SKIP_DIRS
                         and not (not rel_d and s == dirai_config.DATA))
        for f in sorted(files):
            if not f.endswith((".html", ".htm")):
                continue
            rel_f = posixpath.join(rel_d, f) if rel_d else f
            moved = inside(rel_d, base)
            old_dir = (old + rel_d[len(base):]) if moved else rel_d     # where the page was before the move
            new_dir = renamed(old_dir, old, new)
            path = os.path.join(d, f)
            try:
                with open(path, encoding="utf-8", errors="surrogateescape") as fh:
                    html = fh.read()
            except OSError:
                continue
            count = [0]

            def sub(m):
                u = _fix_url(m.group(3), old_dir, new_dir, old, new)
                if u is None:
                    return m.group(0)
                count[0] += 1
                return m.group(1) + m.group(2) + u + m.group(2)
            out = LINK_RE.sub(sub, html)
            if not count[0]:
                continue
            page = renamed(rel_f, old, new)      # where it is after the move
            if _owner(root, rel_f) in working:   # (data's keys are the on-disk paths, before or after)
                skipped.append(page)
                continue
            pages.append({"page": page, "links": count[0], "moved": moved})
            if not dry_run:
                tmp = path + ".dirai-move"
                with open(tmp, "w", encoding="utf-8", errors="surrogateescape") as fh:
                    fh.write(out)
                shutil.copymode(path, tmp)
                os.replace(tmp, path)
    return {"pages": pages, "skipped": skipped}


def move(root, old, new, data, when=""):
    """Move old to new (after check() said None). data: agents.json's {agent: entry}, changed in place;
    the caller saves it right after (the folder has moved by then). The transcripts are copied first and
    the folder renamed last of the file steps, so a failure before leaves the agent where it was (a
    stray copy at most, which a retry reuses). Returns the summary."""
    moved = agents_under(root, old)
    copied, warn = copy_transcripts(root, old, new, data)
    target = os.path.join(root, new)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    os.rename(os.path.join(root, old), target)
    fresh = rewrite_state(data, old, new)
    for a in moved:
        b = renamed(a, old, new)
        if b in fresh:
            st = fresh[b]
            st.setdefault("thread", []).append({"role": "system", "time": when,
                                                "text": "Moved from %s/ to %s/." % (a, b)})
            if copied.get(b):
                st["moved_transcripts"] = dict(st.get("moved_transcripts") or {}, **copied[b])
    data.clear()
    data.update(fresh)
    return {"agents": [renamed(a, old, new) for a in moved], "warnings": warn,
            "transcripts": sum(len(v) for v in copied.values())}


def after_move(root, old, new, data):
    """The steps after agents.json is saved: www/ files, notes, links. Returns rewrite_links()'s result."""
    warn = []
    for step in (lambda: _www_files(root, old, new), lambda: _notes_files(root, old, new, list(data))):
        try:
            step()
        except (OSError, ValueError) as e:
            warn.append(str(e))
    links = rewrite_links(root, old, new, data)
    links["warnings"] = warn
    return links


def main(argv):
    args = [a for a in argv if a != "--dry-run"]
    if len(args) != 3:
        print(__doc__.rsplit("Command line", 1)[1].split("\n", 1)[1], file=sys.stderr)
        return 2
    root, old, new = os.path.realpath(args[0]), args[1].strip("/"), args[2].strip("/")
    if os.path.isfile(os.path.join(root, "www", "server_host.txt")):
        print("This tree's server is running: use Move... on the agent's page, or DirAI stop first.", file=sys.stderr)
        return 1
    state = os.path.join(root, "www", "agents.json")
    data = dirai_config.load_json(state, {})
    why = check(root, old, new, data)
    if why:
        print(why, file=sys.stderr)
        return 1
    if "--dry-run" in argv:
        print(json.dumps(plan(root, old, new, data), indent=1))
        return 0
    import time
    out = move(root, old, new, data, time.strftime("%Y-%m-%d %H:%M"))
    dirai_config.save_json(state, data)
    out["links"] = after_move(root, old, new, data)
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
