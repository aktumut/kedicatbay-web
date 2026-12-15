"""html_to_oracle(html): rendered text of a page body in the approved-text format.

Port of Chunkfall's pageText.js. One block per line: "# " h1, "## " h2, "- " li,
else paragraph; <footer> is a paragraph; <img alt="x"> is the line "![x]"; <strong> -> **x**; links keep their visible text; <br> stays literal.
Takes <body> only, strips comments, decodes entities, collapses whitespace.
Raises PageTextError on anything it does not know.
"""
import re

NAMED = {"amp": "&", "lt": "<", "gt": ">", "quot": '"', "apos": "'", "nbsp": " "}
BLOCKS = {"h1": "# ", "h2": "## ", "li": "- ", "p": "", "footer": ""}
CONTAINERS = {"main", "ul"}
INLINE = {"strong", "a"}
BODY_RE = re.compile(r"<body\b[^>]*>([\s\S]*?)</body>", re.I)
ENTITY_RE = re.compile(r"&(#x[0-9a-f]+|#\d+|[a-z]+);", re.I)
TOKEN_RE = re.compile(r"<(/?)([a-z0-9]+)\b[^>]*>|([^<]+)|(<)", re.I)
COMMENT_RE = re.compile(r"<!--[\s\S]*?-->")
SPACE_RE = re.compile(r"\s+")
ALT_RE = re.compile(r'\balt="([^"]*)"', re.I)


class PageTextError(Exception):
    pass


def decode_entities(s):
    def sub(m):
        e = m.group(1)
        if e[0] == "#":
            low = e[1].lower() == "x"
            return chr(int(e[2:], 16) if low else int(e[1:], 10))
        if e not in NAMED:
            raise PageTextError("unknown entity " + m.group(0))
        return NAMED[e]
    return ENTITY_RE.sub(sub, s)


def html_to_oracle(html):
    m = BODY_RE.search(html)
    if not m:
        raise PageTextError("no <body>")
    body = COMMENT_RE.sub("", m.group(1))
    lines, stack, cur = [], [], None  # cur = [prefix, text]

    def flush():
        nonlocal cur
        if cur:
            lines.append(cur[0] + SPACE_RE.sub(" ", cur[1]).strip())
            cur = None

    for x in TOKEN_RE.finditer(body):
        if x.group(4):
            raise PageTextError("stray <")
        if x.group(3) is not None:
            t = decode_entities(x.group(3))
            if cur:
                cur[1] += t
            elif t.strip():
                raise PageTextError("text outside recognised block: %r" % t.strip()[:40])
            continue
        close, tag = x.group(1) == "/", x.group(2).lower()
        if tag == "br":
            if not cur:
                raise PageTextError("<br> outside block")
            cur[1] += "<br>"
        elif tag in BLOCKS:
            if close:
                if not stack or stack.pop() != tag:
                    raise PageTextError("unbalanced </%s>" % tag)
                flush()
            else:
                if cur:
                    raise PageTextError("<%s> nested in a block" % tag)
                stack.append(tag)
                cur = [BLOCKS[tag], ""]
        elif tag in CONTAINERS:
            if cur:
                raise PageTextError("<%s> inside a block" % tag)
            if close:
                if not stack or stack.pop() != tag:
                    raise PageTextError("unbalanced </%s>" % tag)
            else:
                stack.append(tag)
        elif tag == "img":
            alt = ALT_RE.search(x.group(0))
            if cur or close or not alt:
                raise PageTextError("<img> must stand alone and carry alt")
            lines.append("![%s]" % SPACE_RE.sub(" ", decode_entities(alt.group(1))).strip())
        elif tag in INLINE:
            if not cur:
                raise PageTextError("<%s> outside block" % tag)
            if tag == "strong":
                cur[1] += "**"
        else:
            raise PageTextError("unknown tag <%s>" % tag)
    if stack or cur:
        raise PageTextError("unclosed elements")
    if not lines:
        raise PageTextError("no content")
    return "\n".join(lines) + "\n"
