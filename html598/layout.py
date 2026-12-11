"""Layout: typed tree -> drawing commands.

Spec §11: "The renderer lays out the typed tree and applies validated style
values to text, spacing, alignment, and backgrounds. Its table layout uses a
simple grid with wrapping cells." "Layout turns the tree into drawing
commands, which the tests inspect without opening a window. The Tk painter
uses those commands." Spec §9: "Its headless mode uses the same layout as the
Tk painter."
Decisions (docs/DECISIONS.md): Q54 fixed metrics; Q66-Q80 styles, lists,
tables, images; Q84-Q87 controls; Q91 command format.
"""
from dataclasses import asdict, dataclass, field
from typing import Optional

from . import schema
from .tree import Element, Text

WIDTH, HSTEP, VSTEP = 800, 13, 18           # upstream lab2 (Q67)
CONTENT_WIDTH = WIDTH - 2 * HSTEP
ADVANCE = 0.6                               # Q54 character advance / size
LINE_HEIGHT = 1.25                          # Q54/Q67
INPUT_WIDTH = 200                           # Q84 (upstream INPUT_WIDTH_PX)
TEXTAREA_SIZE = (200, 60)                   # Q85
GRAY = "#808080"
LINK_COLOR = "#0000EE"                      # Q68
BUTTON_FILL = "#E0E0E0"                     # Q87
PLACEHOLDER = "[image]"                     # Q80
HEADINGS = {"h1": (32, 0.67), "h2": (24, 0.83), "h3": (19, 1.0),
            "h4": (16, 1.33), "h5": (13, 1.67), "h6": (11, 2.33)}  # Q66, Q69
EM_MARGIN = {"p", "blockquote", "pre", "ul", "ol", "table", "form"}  # Q69
MARKERS = ("•", "◦", "▪")                   # Q76
INFINITE = 10 ** 9


def text_width(text, size):
    return len(text) * size * ADVANCE


def line_height(size):
    return size * LINE_HEIGHT


def _r(v):
    return round(v, 2)


# -- drawing commands (Q91) ----------------------------------------------
@dataclass(frozen=True)
class DrawText:
    x: float
    y: float
    text: str
    size: int = 16
    weight: str = "normal"
    style: str = "normal"
    color: str = "#000000"
    family: str = "default"
    kind: str = "text"

    def to_json(self):
        return asdict(self)

    def right(self):
        return self.x + text_width(self.text, self.size)


@dataclass(frozen=True)
class DrawRect:
    x: float
    y: float
    w: float
    h: float
    fill: Optional[str] = None
    outline: Optional[str] = None
    kind: str = "rect"

    def to_json(self):
        return asdict(self)

    def right(self):
        return self.x + self.w


@dataclass(frozen=True)
class DrawLine:
    x1: float
    y1: float
    x2: float
    y2: float
    color: str = GRAY
    width: int = 1
    kind: str = "line"

    def to_json(self):
        return asdict(self)

    def right(self):
        return max(self.x1, self.x2)


@dataclass(frozen=True)
class DrawImage:
    x: float
    y: float
    w: int
    h: int
    key: str
    kind: str = "image"

    def to_json(self):
        return asdict(self)

    def right(self):
        return self.x + self.w


@dataclass(frozen=True)
class DrawControl:
    control: str            # input | password | textarea | button
    key: str
    id: Optional[str]
    x: float
    y: float
    w: float
    h: float
    masked: bool = False
    placeholder: Optional[str] = None
    initial: Optional[str] = None
    kind: str = "control"

    def to_json(self):
        d = asdict(self)
        if self.masked:
            del d["initial"]  # Q91: password values never reach --dump
        return d

    def right(self):
        return self.x + self.w


@dataclass
class ControlState:
    """Private control state (Q91); Tk reads initial values from here."""
    control: str
    element: Element
    initial: str
    placeholder: Optional[str]
    masked: bool
    size: int = 16


@dataclass(frozen=True)
class LinkHit:
    """Q130: a link's clickable box on one line (not a drawing command)."""
    x: float
    y: float
    w: float
    h: float
    href: str
    node: object = None


@dataclass
class Page:
    commands: list
    controls: dict
    bitmaps: dict
    width: float
    height: float
    title: Optional[str] = None
    links: list = field(default_factory=list)
    positions: dict = field(default_factory=dict)   # id -> y (Q125, Q127)
    labels: list = field(default_factory=list)      # Q88: href = for target


# -- computed style (Q66-Q68, Q73) -----------------------------------------
ROOT_STYLE = {"color": "#000000", "size": 16, "weight": "normal",
              "style": "normal", "align": "left", "family": "default",
              "link": False}


def compute_style(node, parent):
    s = dict(parent)
    tag = node.tag
    if tag in HEADINGS:
        s["size"], s["weight"] = HEADINGS[tag][0], "bold"
    elif tag in ("strong", "b", "th"):
        s["weight"] = "bold"
    elif tag in ("em", "i"):
        s["style"] = "italic"
    if tag in ("code", "pre", "textarea"):
        s["family"] = "monospace" if tag != "textarea" else s["family"]
    if tag == "a":
        s["color"], s["link"] = LINK_COLOR, True
    if tag == "th":
        s["align"] = "center"
    st = node.style
    if "color" in st:
        s["color"] = st["color"]
    if "font-size" in st:
        s["size"] = int(st["font-size"][:-2])
    if "font-weight" in st:
        s["weight"] = st["font-weight"]
    if "font-style" in st:
        s["style"] = st["font-style"]
    if "text-align" in st:
        s["align"] = st["text-align"]
    return s


def box_of(node, style):
    """Non-inherited box values (Q69, Q71, Q74, Q76, Q78)."""
    tag, em = node.tag, style["size"]
    m = [0.0, 0.0, 0.0, 0.0]     # top, right, bottom, left
    p = [0.0, 0.0, 0.0, 0.0]
    if tag in HEADINGS:
        m[0] = m[2] = HEADINGS[tag][1] * em
    elif tag in EM_MARGIN:
        m[0] = m[2] = em
    if tag == "blockquote":
        m[1] = m[3] = 40
    if tag == "hr":
        m[0] = m[2] = 8
    if tag in ("ul", "ol"):
        p[3] = 40
    if tag in ("td", "th"):
        p = [4.0, 4.0, 4.0, 4.0]
    if "margin" in node.style:
        m = [float(node.style["margin"][:-2])] * 4
    if "padding" in node.style:
        p = [float(node.style["padding"][:-2])] * 4
    return m, p, node.style.get("background-color")


def _is_block(node):
    return isinstance(node, Element) and node.tag not in schema.INLINE


def _in_capped_form(node):
    n = node.parent
    while n is not None:
        if n.tag == "form" and "cap" in n.attributes:
            return True
        n = n.parent
    return False


# -- inline formatting ----------------------------------------------------
@dataclass
class _Item:
    width: float
    height: float
    emit: object                  # emit(x, y) -> list of commands
    owners: tuple = ()
    text: Optional[str] = None
    size: int = 16
    node: object = None


@dataclass
class _Owner:
    node: Element
    padding: float
    fill: Optional[str]
    underline: Optional[str]
    size: int = 16


@dataclass
class _Line:
    items: list = field(default_factory=list)   # (x, item)
    min_height: float = 0
    pads: dict = field(default_factory=dict)    # owner id -> [start, end]
    markers: list = field(default_factory=list)  # R9-18: IDs of empty inline elements


class _Inline:
    """Greedy line breaker for one run of inline content."""

    def __init__(self, ctx, x, width, align, pre):
        self.ctx = ctx
        self.x0 = x
        self.width = width
        self.align = align
        self.pre = pre
        self.lines = [_Line()]
        self.cursor = x
        self.pending_space = None
        self.owners = []
        self.placed = 0                 # items placed so far (R9-18)

    @property
    def line(self):
        return self.lines[-1]

    def new_line(self, min_height=0):
        self.lines.append(_Line(min_height=min_height))
        self.cursor = self.x0
        self.pending_space = None
        for o in self.owners:
            self.line.pads.setdefault(id(o), [None, None])

    def flush_space(self):
        if self.pending_space and self.line.items:
            self.cursor += text_width(" ", self.pending_space)
        self.pending_space = None

    def space(self, size):
        if self.line.items or self.line.pads:
            self.pending_space = size

    def place(self, item, breakable=True):
        space = text_width(" ", self.pending_space) if (
            self.pending_space and self.line.items) else 0
        limit = self.x0 + self.width
        if (not self.pre and breakable and self.line.items
                and self.cursor + space + item.width > limit):
            self.new_line()
            space = 0
        self.cursor += space
        self.pending_space = None
        item.owners = tuple(self.owners)
        self.line.items.append((self.cursor, item))
        self.cursor += item.width
        self.placed += 1

    def marker(self, element_id):
        """R9-18: record a scroll target for an empty inline element (for
        example a converted <a name="..."></a>). It is not an item, so it
        draws nothing and changes no spacing, wrapping, or click region."""
        self.line.markers.append(element_id)

    def word(self, text, style):
        size = style["size"]
        adv = size * ADVANCE
        if not self.pre and text_width(text, size) > self.width:
            # Q72: overlong words wrap in ordinary text and table cells.
            per_line = max(1, int(self.width // adv))
            if self.line.items:
                self.new_line()
            while len(text) > per_line:
                self.place(self._text_item(text[:per_line], style))
                self.new_line()
                text = text[per_line:]
        self.place(self._text_item(text, style))

    def _text_item(self, text, style):
        def emit(x, y):
            return [DrawText(_r(x), _r(y), text, style["size"], style["weight"],
                             style["style"], style["color"], style["family"])]
        return _Item(text_width(text, style["size"]), line_height(style["size"]),
                     emit, text=text, size=style["size"])

    def atom(self, width, height, emit, node=None):
        self.place(_Item(width, height, emit, node=node))

    def start(self, owner, margin):
        self.flush_space()
        self.cursor += margin
        self.line.pads[id(owner)] = [self.cursor, None]
        self.cursor += owner.padding
        self.owners.append(owner)

    def end(self, owner, margin):
        self.cursor += owner.padding
        self.line.pads.setdefault(id(owner), [None, None])[1] = self.cursor
        self.cursor += margin
        self.owners.remove(owner)

    def br(self, size):
        self.new_line(min_height=line_height(size) if not self.line.items else 0)
        if len(self.lines) >= 2 and not self.lines[-2].items:
            self.lines[-2].min_height = max(self.lines[-2].min_height, line_height(size))

    def finish(self, y, out):
        """Emit commands for all lines starting at y; return the height."""
        top = y
        lines = self.lines
        while lines and not lines[-1].items and not lines[-1].min_height and len(lines) > 1:
            lines = lines[:-1]
        positions = self.ctx.positions
        for line in lines:
            for element_id in line.markers:          # R9-18: top of the line
                positions.setdefault(element_id, _r(top))
            if not line.items and not line.min_height:
                continue
            height = max([it.height for _, it in line.items] + [line.min_height])
            right = max((x + it.width for x, it in line.items), default=self.x0)
            shift = 0
            if self.align in ("center", "right") and right - self.x0 < self.width:
                gap = self.width - (right - self.x0)
                shift = gap / 2 if self.align == "center" else gap
            placed = [(x + shift, top + height - it.height, it) for x, it in line.items]
            for x, iy, it in placed:
                for n in [o.node for o in it.owners] + [it.node]:
                    if n is not None and "id" in n.attributes:
                        positions.setdefault(n.attributes["id"], _r(iy))
            self._decorations(line, placed, shift, out, before=True)
            for x, iy, it in placed:
                out.extend(it.emit(x, iy))
            self._decorations(line, placed, shift, out, before=False)
            top += height
        for line in self.lines[len(lines):]:            # trimmed trailing empty lines
            for element_id in line.markers:
                positions.setdefault(element_id, _r(top))
        return top - y

    def _decorations(self, line, placed, shift, out, before):
        owners = []
        for _, _, it in placed:
            for o in it.owners:
                if o not in owners:
                    owners.append(o)
        for o in owners:
            mine = [(x, iy, it) for x, iy, it in placed if o in it.owners]
            hit_target = (o.node.attributes.get("href") if o.node.tag == "a" else
                          o.node.attributes.get("for") if o.node.tag == "label" else None)
            if before and hit_target is not None:
                x1 = min(x for x, _, _ in mine)
                x2 = max(x + it.width for x, _, it in mine)
                y1 = min(iy for _, iy, _ in mine)
                y2 = max(iy + it.height for _, iy, it in mine)
                hits = self.ctx.links if o.node.tag == "a" else self.ctx.labels
                hits.append(LinkHit(_r(x1), _r(y1), _r(x2 - x1), _r(y2 - y1),
                                    hit_target, o.node))
            if before and o.fill:
                pads = line.pads.get(id(o), [None, None])
                x1 = pads[0] + shift if pads[0] is not None else mine[0][0]
                x2 = pads[1] + shift if pads[1] is not None else max(
                    x + it.width for x, _, it in mine)
                y1 = min(iy for _, iy, _ in mine)
                y2 = max(iy + it.height for _, iy, it in mine)
                out.append(DrawRect(_r(x1), _r(y1), _r(x2 - x1), _r(y2 - y1), fill=o.fill))
            if not before and o.underline:
                words = [(x, iy, it) for x, iy, it in mine if it.text is not None]
                if not words:
                    continue
                x1 = words[0][0]
                x2 = max(x + it.width for x, _, it in words)
                uy = max(iy + it.size * 1.1 for _, iy, it in words)
                out.append(DrawLine(_r(x1), _r(uy), _r(x2), _r(uy), o.underline, 1))


# -- the layout engine ----------------------------------------------------
class _Layout:
    def __init__(self, images):
        self.images = images
        self.out = []
        self.controls = {}
        self.bitmaps = {}
        self.links = []
        self.labels = []
        self.positions = {}

    # block formatting ----------------------------------------------------
    def block_children(self, node, style, x, y, width, list_depth):
        """Lay out node's children inside the content box; return height."""
        cursor = y
        prev_margin = None
        run = []

        def flush_run():
            nonlocal cursor, prev_margin, run
            if run:
                if prev_margin:
                    cursor += prev_margin
                h = self.inline_run(run, style, x, cursor, width, node.tag == "pre")
                cursor += h
                prev_margin = 0
                run = []

        for child in node.children:
            if _is_block(child):
                flush_run()
                cstyle = compute_style(child, style)
                m, p, bg = box_of(child, cstyle)
                gap = m[0] if prev_margin is None else max(prev_margin, m[0])
                h = self.block(child, cstyle, (m, p, bg), x + m[3], cursor + gap,
                               width - m[1] - m[3], list_depth)
                cursor += gap + h
                prev_margin = m[2]
            else:
                run.append(child)
        flush_run()
        if prev_margin:
            cursor += prev_margin
        return cursor - y

    def block(self, node, style, box, x, y, width, list_depth):
        m, p, bg = box
        start = len(self.out)
        if "id" in node.attributes:
            self.positions.setdefault(node.attributes["id"], _r(y))
        cx, cy, cw = x + p[3], y + p[0], width - p[1] - p[3]
        if node.tag == "hr":
            self.out.append(DrawLine(_r(x), _r(y), _r(x + width), _r(y), GRAY, 1))
            return 1
        if node.tag == "table":
            content = self.table(node, style, cx, cy, cw, list_depth)
        else:
            depth = list_depth + (1 if node.tag in ("ul", "ol") else 0)
            content = self.block_children(node, style, cx, cy, cw, depth)
            if node.tag == "li":
                self.marker(node, style, cx, cy, start, list_depth)
        height = p[0] + content + p[2]
        if bg and node.tag not in ("td", "th"):
            self.out.insert(start, DrawRect(_r(x), _r(y), _r(width), _r(height), fill=bg))
        return height

    def marker(self, li, style, cx, cy, start, depth):
        lst = li.parent
        if lst.tag == "ol":
            text = f"{lst.element_children().index(li) + 1}."
        else:
            text = MARKERS[min(depth, len(MARKERS)) - 1]
        y = next((c.y for c in self.out[start:] if c.kind == "text"), cy)
        x = cx - 8 - text_width(text, style["size"])
        self.out.insert(start, DrawText(_r(x), _r(y), text, style["size"],
                                        style["weight"], style["style"],
                                        style["color"], style["family"]))

    # tables (Q77, Q78) -----------------------------------------------------
    def table(self, node, style, x, y, width, list_depth):
        rows = node.element_children()
        cells = [r.element_children() for r in rows]
        ncols = max((len(c) for c in cells), default=0)
        if not ncols:
            return 0
        col = width / ncols
        for row, rstyle in ((r, compute_style(r, style)) for r in rows):
            for cell in row.element_children():
                cstyle = compute_style(cell, rstyle)
                _, p, _ = box_of(cell, cstyle)
                col = max(col, self.fixed_width(cell, cstyle) + p[1] + p[3])
        cursor = y
        for row in rows:
            rstyle = compute_style(row, style)
            row_start = len(self.out)
            heights, starts = [], []
            for i, cell in enumerate(row.element_children()):
                cstyle = compute_style(cell, rstyle)
                m, p, bg = box_of(cell, cstyle)
                starts.append((len(self.out), bg))
                heights.append(self.block(cell, cstyle, (m, p, bg), x + i * col,
                                          cursor, col, list_depth))
            row_h = max(heights, default=0)
            for i in reversed(range(len(heights))):
                idx, bg = starts[i]
                self.out.insert(idx, DrawRect(_r(x + i * col), _r(cursor), _r(col),
                                              _r(row_h), fill=bg, outline=GRAY))
            rbg = row.style.get("background-color")
            if rbg:
                self.out.insert(row_start, DrawRect(_r(x), _r(cursor),
                                                    _r(col * len(heights)), _r(row_h),
                                                    fill=rbg))
            cursor += row_h
        return cursor - y

    def fixed_width(self, node, style):
        """Width that fixed-size content in node needs (Q77)."""
        if isinstance(node, Text):
            return 0
        tag = node.tag
        if tag in ("input", "textarea"):
            return INPUT_WIDTH if tag == "input" else TEXTAREA_SIZE[0]
        if tag == "img":
            w = node.attributes.get("width")
            return int(w) if w else 0
        if tag == "button":
            return self.button_inner(node, style)[1] + 8
        if tag == "pre":
            lines = _pre_lines(node.text_content())
            _, p, _ = box_of(node, style)
            m, _, _ = box_of(node, style)
            return (max(text_width(l, style["size"]) for l in lines)
                    + p[1] + p[3] + m[1] + m[3])
        if tag == "table":
            rows = [r.element_children() for r in node.element_children()]
            ncols = max((len(r) for r in rows), default=0)
            need = 0
            for r in node.element_children():
                rs = compute_style(r, style)
                for c in r.element_children():
                    cs = compute_style(c, rs)
                    _, p, _ = box_of(c, cs)
                    need = max(need, self.fixed_width(c, cs) + p[1] + p[3])
            return ncols * need
        best = 0
        for child in node.children:
            if isinstance(child, Element):
                cs = compute_style(child, style)
                m, p, _ = box_of(child, cs)
                best = max(best, self.fixed_width(child, cs) + m[1] + m[3] + p[1] + p[3])
        return best

    # inline runs -----------------------------------------------------------
    def inline_run(self, nodes, style, x, y, width, pre):
        flow = _Inline(self, x, width, style["align"], pre)
        state = {"col": 0}
        for n in nodes:
            self.inline_node(n, style, flow, pre, state)
        return flow.finish(y, self.out)

    def inline_node(self, node, style, flow, pre, state):
        if isinstance(node, Text):
            self.text(node.text, style, flow, pre, state)
            return
        tag = node.tag
        s = compute_style(node, style)
        if tag == "br":
            flow.br(s["size"])
            state["col"] = 0
        elif tag == "img":
            self.image(node, s, flow)
        elif tag in ("input", "textarea"):
            self.control(node, s, flow)
        elif tag == "button":
            self.button(node, s, flow)
        else:
            m, p, bg = box_of(node, s)
            owner = _Owner(node, p[3], bg, s["color"] if tag == "a" else None, s["size"])
            flow.start(owner, m[3])
            before = flow.placed
            for child in node.children:
                self.inline_node(child, s, flow, pre, state)
            if flow.placed == before and "id" in node.attributes:
                flow.marker(node.attributes["id"])     # R9-18: empty, but a link target
            flow.end(owner, m[1])

    def text(self, text, style, flow, pre, state):
        if pre:
            # Q70: keep spaces and newlines; tabs to 8-column stops; no wrap.
            parts = text.split("\n")
            for i, part in enumerate(parts):
                if i:
                    flow.br(style["size"])
                    state["col"] = 0
                expanded = _expand_tabs(part, state["col"])
                state["col"] += len(expanded)
                if expanded:
                    flow.word(expanded, style)
            return
        # Q70: whitespace runs collapse to one space.
        words = text.split()
        if text[:1].isspace():
            flow.space(style["size"])
        for i, w in enumerate(words):
            if i:
                flow.space(style["size"])
            flow.word(w, style)
        if words and text[-1:].isspace():
            flow.space(style["size"])

    def image(self, node, style, flow):
        a = node.attributes
        w = int(a["width"]) if "width" in a else None
        h = int(a["height"]) if "height" in a else None
        src = a.get("src")
        result = None
        if self.images is not None and src is not None:
            base = self.images.source(src)
            if base.ok:
                iw, ih = base.width, base.height
                if w is None and h is None:
                    w, h = iw, ih
                    if w > flow.width:        # Q79 shrink to fit
                        w, h = int(flow.width), round(ih * flow.width / iw)
                elif w is None:
                    w = round(iw * h / ih)
                elif h is None:
                    h = round(ih * w / iw)
                w, h = max(1, int(w)), max(1, int(h))
                result = self.images.display(src, w, h)
        if result is not None and result.ok:
            key = f"{src}@{w}x{h}"
            self.bitmaps[key] = result.image
            flow.atom(w, h, lambda x, y: [DrawImage(_r(x), _r(y), w, h, key)], node)
            return
        # Q80: fallback box with alt text or [image].
        label = a.get("alt") or PLACEHOLDER
        fw = int(a["width"]) if "width" in a else text_width(label, style["size"]) + 8
        fh = int(a["height"]) if "height" in a else line_height(style["size"]) + 8

        def emit(x, y):
            return [DrawRect(_r(x), _r(y), _r(fw), _r(fh), outline=GRAY),
                    DrawText(_r(x + 4), _r(y + 4), label, style["size"], style["weight"],
                             style["style"], style["color"], style["family"])]
        flow.atom(fw, fh, emit, node)

    def control(self, node, style, flow):
        a = node.attributes
        capped = _in_capped_form(node)          # Q86, §7, §8
        if node.tag == "textarea":
            kind, (w, h) = "textarea", TEXTAREA_SIZE
            initial = "" if capped else node.text_content()
        else:
            kind = "password" if a.get("type") == "password" else "input"
            w, h = INPUT_WIDTH, line_height(style["size"]) + 4
            initial = "" if capped else a.get("value", "")
        key = f"c{len(self.controls)}"
        masked = kind == "password"
        self.controls[key] = ControlState(kind, node, initial, a.get("placeholder"),
                                          masked, style["size"])

        def emit(x, y):
            return [DrawControl(kind, key, a.get("id"), _r(x), _r(y), w, _r(h), masked,
                                a.get("placeholder"), initial)]
        flow.atom(w, h, emit, node)

    def button_inner(self, node, style):
        saved = self.out
        self.out = []
        flow = _Inline(self, 0, INFINITE, "left", False)
        state = {"col": 0}
        for child in node.children:
            self.inline_node(child, style, flow, False, state)
        height = flow.finish(0, self.out)
        width = max((c.right() for c in self.out), default=0)
        inner, self.out = self.out, saved
        return inner, width, height

    def button(self, node, style, flow):
        inner, iw, ih = self.button_inner(node, style)
        w, h = iw + 8, ih + 8                    # Q87: 4px padding
        key = f"c{len(self.controls)}"
        self.controls[key] = ControlState("button", node, "", None, False, style["size"])

        def emit(x, y):
            cmds = [DrawRect(_r(x), _r(y), _r(w), _r(h), fill=BUTTON_FILL, outline=GRAY)]
            cmds += [_shift(c, x + 4, y + 4) for c in inner]
            cmds.append(DrawControl("button", key, node.attributes.get("id"),
                                    _r(x), _r(y), _r(w), _r(h)))
            return cmds
        flow.atom(w, h, emit, node)


def _expand_tabs(text, col):
    out = []
    for ch in text:
        if ch == "\t":
            n = 8 - (col % 8)
            out.append(" " * n)
            col += n
        else:
            out.append(ch)
            col += 1
    return "".join(out)


def _pre_lines(text):
    return [_expand_tabs(line, 0) for line in text.split("\n")] or [""]


def _shift(cmd, dx, dy):
    d = asdict(cmd)
    d.pop("kind")
    if cmd.kind == "line":
        d.update(x1=_r(d["x1"] + dx), x2=_r(d["x2"] + dx),
                 y1=_r(d["y1"] + dy), y2=_r(d["y2"] + dy))
    else:
        d.update(x=_r(d["x"] + dx), y=_r(d["y"] + dy))
    return type(cmd)(**d)


def layout_page(root, images=None, width=WIDTH):
    """Lay out a validated tree. images is an ImageStore or None (fallbacks)."""
    eng = _Layout(images)
    style = compute_style(root, ROOT_STYLE)
    content = eng.block_children(root, style, HSTEP, VSTEP, width - 2 * HSTEP, 0)
    right = max((c.right() for c in eng.out), default=0)
    return Page(eng.out, eng.controls, eng.bitmaps,
                width=max(width, _r(right + HSTEP)),
                height=_r(VSTEP + content + VSTEP),
                title=root.attributes.get("title"),
                links=eng.links, positions=eng.positions, labels=eng.labels)


def layout(root, width=WIDTH):
    """Drawing commands only (Stage 1 interface)."""
    return layout_page(root, width=width).commands
