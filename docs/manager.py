"""Draw manager.svg for README "Manager agents" (proposal 77: requests between agents). Top down: you, then
two manager agents you work with, then each manager's worker agents. A manager's request to a worker
goes out only when you click its Send button; the answer comes back to that manager by itself (dashed green).
Run: python3 ~/DirAI/docs/manager.py"""
import math
import os
from html import escape

W, H = 900, 510
o = []
REQ, ANS, MAN, WRK, YOU = "#555", "#3f8f5a", "#6f4fae", "#2f7d4a", "#3d6fae"
DOT = {"working": "#d08a00", "done": "#3f8f5a"}


def t(x, y, s, size=13, fill="#222", anchor="middle", bold=False, mono=False):
    o.append('<text x="%d" y="%d" font-size="%d" fill="%s" text-anchor="%s"%s%s>%s</text>' % (
        x, y, size, fill, anchor, ' font-weight="bold"' if bold else "",
        ' font-family="monospace"' if mono else "", escape(s)))


def rect(x, y, w, h, fill, stroke, r=10, sw=1.5):
    o.append('<rect x="%d" y="%d" width="%d" height="%d" rx="%d" fill="%s" stroke="%s" stroke-width="%s"/>'
             % (x, y, w, h, r, fill, stroke, sw))


def dot(x, y, r, fill):
    o.append('<circle cx="%d" cy="%d" r="%s" fill="%s"/>' % (x, y, r, fill))


def arrow(x1, y1, x2, y2, col, dash=False, sw=2.5):
    """a straight arrow from (x1, y1) to (x2, y2), head at the end"""
    a = math.atan2(y2 - y1, x2 - x1)
    bx, by = x2 - 11 * math.cos(a), y2 - 11 * math.sin(a)
    o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="%s"%s/>'
             % (x1, y1, bx, by, col, sw, ' stroke-dasharray="7 5"' if dash else ""))
    p = [(x2, y2)] + [(bx + 6 * math.cos(a + s * math.pi / 2), by + 6 * math.sin(a + s * math.pi / 2)) for s in (1, -1)]
    o.append('<polygon points="%s" fill="%s"/>' % (" ".join("%.1f,%.1f" % q for q in p), col))


def send(cx, cy):
    """the Send button on a request, with a mouse pointer clicking it"""
    rect(cx - 25, cy - 11, 50, 22, YOU, YOU, 11, 1)
    t(cx, cy + 5, "Send", 12, "#fff", bold=True)
    x, y = cx + 14, cy + 3
    o.append('<polygon points="%d,%d %d,%d %d,%d %d,%d %d,%d %d,%d %d,%d" fill="#fff" stroke="#222" '
             'stroke-width="1.3" stroke-linejoin="round"/>' % (
                 x, y, x, y + 17, x + 4, y + 13, x + 7, y + 20, x + 10, y + 19, x + 7, y + 12, x + 12, y + 12))


def box(cx, y, w, h, name, folder, state, col, fill, size=15):
    rect(cx - w // 2, y, w, h, fill, col, 10, 2.5 if col == MAN else 2)
    t(cx, y + 24, name, size, col, bold=True)
    t(cx, y + 43, folder, 12, "#222", mono=True)
    dot(cx - 26, y + 59, 5, DOT[state])
    t(cx - 16, y + 63, state, 11, "#555", "start")


def link(x1, y1, x2, y2):
    """a manager's request down to a worker (solid, with its Send button) and the answer back up (dashed)"""
    a = math.atan2(y2 - y1, x2 - x1)
    px, py = -math.sin(a) * 15, math.cos(a) * 15          # 15 px to one side, perpendicular
    arrow(x1 + px, y1 + py, x2 + px, y2 + py, REQ)
    arrow(x2 - px, y2 - py, x1 - px, y1 - py, ANS, dash=True)
    send((x1 + x2) / 2 + px, (y1 + y2) / 2 + py)


o.append('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" '
         'font-family="Helvetica, Arial, sans-serif">' % (W, H, W, H))
o.append('<rect width="%d" height="%d" fill="#fff"/>' % (W, H))
t(W // 2, 34, "Your managers hand out the work. You just click Send.", 20, "#222", bold=True)

# you, on top, working with two managers
dot(450, 66, 11, YOU)
o.append('<path d="M 428 106 Q 428 82 450 82 Q 472 82 472 106 Z" fill="%s"/>' % YOU)
t(450, 126, "You", 14, YOU, bold=True)
MY, MH, WY, WH = 160, 74, 350, 74
managers = [(250, "Manager", "~/paper/", "working", [(120, "data", "~/paper/data/", "done"),
                                                     (290, "plots", "~/paper/fig/", "working")]),
            (650, "Manager", "~/app/", "working", [(490, "tests", "~/app/tests/", "done"),
                                                  (650, "UI", "~/app/web/", "working"),
                                                  (810, "docs", "~/app/docs/", "done")])]
for mx, name, folder, state, workers in managers:
    o.append('<line x1="450" y1="134" x2="%d" y2="%d" stroke="%s" stroke-width="2"/>' % (mx, MY, YOU))
    for wx, wname, wfolder, wstate in workers:
        link(mx + (wx - mx) * 0.3, MY + MH, wx, WY)
for mx, name, folder, state, workers in managers:
    box(mx, MY, 200, MH, name, folder, state, MAN, "#f6f2fc", 16)
    for wx, wname, wfolder, wstate in workers:
        box(wx, WY, 150, WH, wname, wfolder, wstate, WRK, "#f2faf4")

# key
send(250, 476)
t(290, 481, "your one click per request", 12, "#444", "start")
arrow(560, 476, 610, 476, ANS, dash=True)
t(620, 481, "answers come back by themselves", 12, ANS, "start")
o.append("</svg>")

path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "manager.svg")
open(path, "w", encoding="utf-8").write("\n".join(o) + "\n")
print("wrote", path)
