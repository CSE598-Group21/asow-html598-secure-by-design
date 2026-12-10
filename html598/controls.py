"""Tk editable controls.

Spec §11: "The Tk painter creates editable text controls and masks password
fields." Decisions Q84/Q85: inputs are Tk Entry widgets, textareas Tk Text
widgets; placeholders are display-only. Q91: the actual value lives in this
private state and never in the drawing commands.
"""
import tkinter

MASK = "•"
PLACEHOLDER_COLOR = "#808080"
TEXT_COLOR = "#000000"


class TkControl:
    def __init__(self, master, state, font):
        self.state = state
        self.on_change = None   # Stage 6 R4: any edit, including mouse paste
        self.placeholder = state.placeholder
        self.showing_placeholder = False
        if state.control == "textarea":
            self.widget = tkinter.Text(master, font=font, wrap="word", borderwidth=1,
                                       relief="solid", highlightthickness=0)
            if state.initial:
                self.widget.insert("1.0", state.initial)
            self.widget.bind("<<Modified>>", self._text_modified, add="+")
        else:
            self.var = tkinter.StringVar(master)
            self.widget = tkinter.Entry(master, font=font, borderwidth=1, textvariable=self.var,
                                        relief="solid", highlightthickness=0)
            self.var.trace_add("write", lambda *_: self._changed())
            if state.initial:
                self.widget.insert(0, state.initial)
            if state.masked:
                self.widget.configure(show=MASK)
        self.widget.bind("<FocusIn>", self._focus_in, add="+")
        self.widget.bind("<FocusOut>", self._focus_out, add="+")
        if not state.initial and self.placeholder:
            self._show_placeholder()

    def _changed(self):
        if self.on_change is not None:
            self.on_change()

    def _text_modified(self, _event):
        if self.widget.edit_modified():
            self.widget.edit_modified(False)
            self._changed()

    def _raw(self):
        if isinstance(self.widget, tkinter.Text):
            return self.widget.get("1.0", "end-1c")
        return self.widget.get()

    def _set_raw(self, text):
        if isinstance(self.widget, tkinter.Text):
            self.widget.delete("1.0", "end")
            self.widget.insert("1.0", text)
        else:
            self.widget.delete(0, "end")
            self.widget.insert(0, text)

    def _show_placeholder(self):
        self.showing_placeholder = True
        self._set_raw(self.placeholder)
        self.widget.configure(fg=PLACEHOLDER_COLOR)
        if self.state.masked:
            self.widget.configure(show="")

    def _focus_in(self, _event):
        if self.showing_placeholder:
            self.showing_placeholder = False
            self._set_raw("")
            self.widget.configure(fg=TEXT_COLOR)
            if self.state.masked:
                self.widget.configure(show=MASK)

    def _focus_out(self, _event):
        if self.placeholder and not self._raw():
            self._show_placeholder()

    def value(self):
        """The field's current text; placeholders are never a value."""
        return "" if self.showing_placeholder else self._raw()
