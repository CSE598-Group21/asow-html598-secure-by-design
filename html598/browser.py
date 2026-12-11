"""Desktop browser on the upstream Web Browser Engineering window.

Spec §1: "The browser uses a replacement HTML parser and renderer with the
upstream window and canvas as its desktop base."
Spec §8: "A real click or Enter in the bound form authorizes just one
submission"; "A form submission leaves the current document open and shows a
browser-owned success or failure status." "External links use a separate
user-activated navigation rule."
Decisions Q5 (upstream window and canvas; tabs, address bar, history
deferred), Q28 (activation), Q88 (labels), Q89 (scrolling), Q90 (title),
Q120 (status bar), Q124 (image results applied on the Tk thread), Q125.
"""
import os
import tkinter

from .broker import Activation
from .controls import TkControl
from .painter import paint
from .session import Session
from .viewport import clamp_scroll
from .wbe import upstream_browser_class

WHEEL_STEP = 40
POLL_MS = 50


def _make_class(base):
    import lab2
    import lab3

    def font_for(size, weight, style, family="default"):
        # Upstream lab3.get_font caches Tk fonts; lab6 maps CSS "normal" to
        # Tk's "roman" slant. Monospace uses a separate cached Tk font.
        slant = "roman" if style == "normal" else style
        if family == "monospace":
            key = ("mono", size, weight, slant)
            if key not in _MONO:
                _MONO[key] = tkinter.font.Font(family="Courier", size=size,
                                               weight=weight, slant=slant)
            return _MONO[key]
        return lab3.get_font(size, weight, slant)

    class H598Browser(base):
        def load_session(self, session, target, images=None):
            self.session = session
            self.status_bar = tkinter.Label(self.window, anchor="w", text="")   # Q120
            self.status_bar.pack(fill="x")
            self.widgets = {}
            self.photos = {}
            self.draws = 0
            self._bind_scrolling()
            session.open(target)
            if images is not None:          # in-memory images (tests, Q83)
                session.current.images = images
                session.relayout()
            self._show_document()
            if session.image_worker is not None:
                self.window.after(POLL_MS, self._poll_images)

        @property
        def page(self):
            return self.session.current.page

        @property
        def root(self):
            return self.session.current.root

        def _show_document(self, scroll_to=None):
            for w in self.widgets.values():
                w.widget.destroy()
            self.widgets, self.photos = {}, {}
            self.scroll = self.scroll_x = 0
            doc = self.session.current
            if doc.runtime is not None:
                doc.runtime.value_of = self._value_of      # §12 current user text
            self.window.title(self.page.title or os.path.basename(doc.identity or "page"))
            self.status_bar.configure(text=doc.status)
            if scroll_to is not None:
                self.scroll_x, self.scroll = clamp_scroll(0, scroll_to, self.page.width,
                                                          self.page.height)
            self.draw()

        def _poll_images(self):
            try:
                if self.session.apply_image_results():
                    self.photos = {}
                    self.draw()
                self.window.after(POLL_MS, self._poll_images)
            except tkinter.TclError:
                pass                         # window closed

        def _bind_scrolling(self):
            w = self.window
            w.bind("<Up>", self.handle_up)
            w.bind("<Left>", self.handle_left)
            w.bind("<Right>", self.handle_right)
            w.bind("<MouseWheel>", self.handle_wheel)
            w.bind("<Shift-MouseWheel>", self.handle_wheel)
            w.bind("<Button-4>", lambda e: self.scroll_by(0, -WHEEL_STEP))
            w.bind("<Button-5>", lambda e: self.scroll_by(0, WHEEL_STEP))
            try:
                w.bind("<TouchpadScroll>", self.handle_touchpad)   # Tk 9 trackpads
            except tkinter.TclError:
                pass

        def photo_for(self, key):
            if key not in self.photos:
                from PIL import ImageTk
                self.photos[key] = ImageTk.PhotoImage(self.page.bitmaps[key],
                                                      master=self.window)
            return self.photos[key]

        def widget_for(self, cmd):
            if cmd.key not in self.widgets:
                state = self.page.controls[cmd.key]
                control = TkControl(self.canvas, state,
                                    font_for(state.size, "normal", "normal"))
                if state.control in ("input", "password"):
                    control.widget.bind("<Return>", lambda e, s=state: self._enter(s))
                if state.control in ("input", "textarea"):
                    # Stage 6 R4: keyboard edits and mouse paste; initial
                    # values and placeholders never count as a user edit.
                    control.last = control.value()
                    control.on_change = lambda c=control: self._edited(c)
                self.widgets[cmd.key] = control
            return self.widgets[cmd.key]

        def draw(self):
            self.draws += 1
            paint(self.page.commands, self.canvas, self.scroll, font_for,
                  scroll_x=self.scroll_x, photo_for=self.photo_for,
                  widget_for=self.widget_for)

        def _values(self):
            return {w.state.element: w.value() for w in self.widgets.values()}

        def _value_of(self, element):
            for w in self.widgets.values():
                if w.state.element is element:
                    return w.value()
            for state in self.page.controls.values():
                if state.element is element:
                    return state.initial
            return ""

        # -- script events (§12 "The browser supplies the events") --------
        def _fire(self, element, event):
            runtime = self.session.current.runtime
            element_id = element.attributes.get("id")
            if runtime is None or runtime.engine is None or element_id is None:
                return
            before = runtime.relayouts
            runtime.fire(element_id, event)
            if runtime.relayouts != before:
                self.draw()                       # Q139: at most one redraw
            self.status_bar.configure(text=self.session.current.status)

        def _edited(self, control):
            value = control.value()
            if value != control.last:
                control.last = value
                self._fire(control.state.element, "input")

        def _status(self, status):
            if status is not None:
                self.status_bar.configure(text=status.text)

        # -- user activation (§8, Q28) ---------------------------------
        def _enter(self, state):
            self._status(self.session.submit_element(state.element, self._values(),
                                                     Activation()))
            return "break"

        def _activate_button(self, state):
            """A real click on a button (§8, Q28), or on a label for it (Q183):
            a submit button submits its form with a fresh, single-use
            activation and the broker checks the grant; any other button
            fires its approved click callbacks."""
            if state.element.attributes.get("type") == "submit":
                self._status(self.session.submit_element(
                    state.element, self._values(), Activation()))
            else:
                self._fire(state.element, "click")

        def handle_click(self, e):
            if getattr(e, "widget", self.canvas) is not self.canvas:
                return
            x, y = e.x + self.scroll_x, e.y + self.scroll
            for cmd in self.page.commands:
                if (cmd.kind == "control" and cmd.control == "button"
                        and cmd.x <= x <= cmd.x + cmd.w and cmd.y <= y <= cmd.y + cmd.h):
                    self._activate_button(self.page.controls[cmd.key])
                    return
            for hit in self.page.labels:                    # Q88, Q183
                if hit.x <= x <= hit.x + hit.w and hit.y <= y <= hit.y + hit.h:
                    for w in self.widgets.values():
                        if w.state.element.attributes.get("id") == hit.href:
                            w.widget.focus_force()
                            return
                    for state in self.page.controls.values():
                        if (state.control == "button"
                                and state.element.attributes.get("id") == hit.href):
                            self._activate_button(state)
                            return
                    return
            for hit in self.page.links:                     # Q125, Q130
                if hit.x <= x <= hit.x + hit.w and hit.y <= y <= hit.y + hit.h:
                    self.follow(hit.href)
                    return

        def follow(self, href):
            before = self.session.current
            result = self.session.follow(href)
            if self.session.current is before:
                if result.scroll_to is not None:
                    self.scroll_x, self.scroll = clamp_scroll(
                        self.scroll_x, result.scroll_to, self.page.width, self.page.height)
                    self.draw()
                return
            self._show_document(result.scroll_to)

        # -- scrolling (Q89) -------------------------------------------
        def scroll_by(self, dx, dy):
            self.scroll_x, self.scroll = clamp_scroll(
                self.scroll_x + dx, self.scroll + dy, self.page.width, self.page.height)
            self.draw()

        def handle_down(self, e):
            self.scroll_by(0, lab2.SCROLL_STEP)

        def handle_up(self, e):
            self.scroll_by(0, -lab2.SCROLL_STEP)

        def handle_right(self, e):
            self.scroll_by(lab2.SCROLL_STEP, 0)

        def handle_left(self, e):
            self.scroll_by(-lab2.SCROLL_STEP, 0)

        def handle_wheel(self, e):
            step = -WHEEL_STEP if e.delta > 0 else WHEEL_STEP
            if e.state & 1:          # Shift: horizontal
                self.scroll_by(step, 0)
            else:
                self.scroll_by(0, step)

        def handle_touchpad(self, e):
            dx, dy = (int(v) for v in str(
                self.window.tk.call("tk::PreciseScrollDeltas", e.delta)).split())
            self.scroll_by(-dx, -dy)

        # Address bar and tabs are deferred (Decision Q5).
        def handle_key(self, e):
            pass

        def handle_enter(self, e):
            pass

        def close(self):
            if self.session.image_worker is not None:
                self.session.image_worker.stop()
            self.window.destroy()
            self.session.close()                     # Q178: release the bundle folder

    return H598Browser


_MONO = {}


def open_browser(target, wbe_source=None, images=None, session=None):
    """Open target (local .h598 path or https:// URL) in the upstream window."""
    import tkinter.font  # noqa: F401  (font module used by font_for)
    base = upstream_browser_class(wbe_source)
    # Upstream lab3.FONTS caches Tk fonts at module level; fonts from a
    # destroyed Tk window cannot be reused by the next window (upstream
    # Chrome.__init__ measures them). Reset the caches per window.
    import lab3
    lab3.FONTS.clear()
    _MONO.clear()
    if session is None:
        session = Session()          # policy-free, no network (§5, Q31)
    browser = _make_class(base)()
    browser.load_session(session, target, images=images)
    return browser
