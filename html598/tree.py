"""Typed document tree. Spec §10: "return a validated tree"."""


class Text:
    def __init__(self, text, parent=None):
        self.text = text
        self.parent = parent

    def text_content(self):
        return self.text


class Element:
    def __init__(self, tag, attributes, parent=None, line=1, column=1):
        self.tag = tag
        self.attributes = attributes
        self.parent = parent
        self.children = []
        self.line = line
        self.column = column
        self.style = {}

    def element_children(self):
        return [c for c in self.children if isinstance(c, Element)]

    def text_content(self):
        return "".join(c.text_content() for c in self.children)
