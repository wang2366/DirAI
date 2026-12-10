"""Line stamps: where on the page a selection is (proposal 84, improvement/selection-context).

As the server sends index.html to the owner, stamp() writes on each element the source line of its
start tag, data-dirai-l="N"; svg_inline.py does the same in each SVG it puts inline, with the line in
x.svg. panel.js sends the stamps of the elements a selection starts and ends in, and the server looks
for the text from there (agent_prompts.selection_lines(at=)) instead of taking its first copy on the
page. The file on disk doesn't change, and no newline is added, so line numbers (and page_undo.mark(),
which works on lines) stay right.

version(path) is the file's size and mtime: panel.js sends it back with the stamps, and they are used
only while the file is unchanged (an edit since the page was loaded moves its lines).

Inside an <svg>, only the elements that hold or group text are stamped (not each <path>), which keeps
the page at most a few percent bigger for a matplotlib figure.
"""
import html.parser
import os
import re

ATTR = "data-dirai-l"
# nothing to select in these
SKIP = {"html", "head", "body", "meta", "link", "script", "style", "title", "base", "br", "hr", "wbr", "img", "source",
        "track", "col", "param", "template", "noscript", "input", "textarea", "select", "option", "iframe"}
SVG_KEEP = {"svg", "g", "text", "tspan", "textpath", "a", "foreignobject", "switch"}
_NAME = re.compile(r"<([^\s/>]+)")


class _Tags(html.parser.HTMLParser):
    """(line, column, length of '<name') of each start tag to stamp."""

    def __init__(self, svg):
        super().__init__(convert_charrefs=True)
        self.spots, self.depth = [], 1 if svg else 0    # depth: inside how many <svg>

    def _tag(self, tag, attrs, closed):
        raw = self.get_starttag_text() or ""
        m = _NAME.match(raw)
        inside = self.depth > 0
        if tag == "svg" and not closed:
            self.depth += 1
        if not m or any(k == ATTR for k, _ in attrs):
            return
        if (tag in SVG_KEEP) if (inside or tag == "svg") else (tag not in SKIP):
            line, col = self.getpos()
            self.spots.append((line, col, len(m.group(0))))

    def handle_starttag(self, tag, attrs):
        self._tag(tag, attrs, False)

    def handle_startendtag(self, tag, attrs):
        self._tag(tag, attrs, True)

    def handle_endtag(self, tag):
        if tag == "svg" and self.depth > 0:
            self.depth -= 1


def stamp(text, svg=False):
    """text (str: an index.html, or an SVG file's text with svg=True) with data-dirai-l="<line>" on its
    elements. On a parse error, text as it was."""
    p = _Tags(svg)
    try:
        p.feed(text)
        p.close()
    except Exception:
        return text
    starts = [0] + [m.end() for m in re.finditer("\n", text)]   # (the parser counts lines by \n only)
    out, pos = [], 0
    for line, col, n in p.spots:
        x = starts[line - 1] + col + n
        out.append(text[pos:x])
        out.append(' %s="%d"' % (ATTR, line))
        pos = x
    out.append(text[pos:])
    return "".join(out)


def version(path):
    """'<size>-<mtime ns>' of path, or '' if it can't be read."""
    try:
        st = os.stat(path)
    except (OSError, TypeError):
        return ""
    return "%d-%d" % (st.st_size, st.st_mtime_ns)
