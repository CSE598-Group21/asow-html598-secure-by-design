"""Tk painter.

Spec §11: "The Tk painter uses those commands." "The Tk painter creates
editable text controls and masks password fields." "The painter uses
ImageTk.PhotoImage and displays alternate text or a placeholder when an image
is unavailable." Decision Q6: Tk paints the same command list that --dump
prints; the painter does no layout of its own. Button controls are drawn by
their rect and text commands (Q87), so they create no canvas item.
"""


def paint(commands, canvas, scroll=0, font_for=None, scroll_x=0,
          photo_for=None, widget_for=None):
    canvas.delete("all")
    sx, sy = scroll_x, scroll
    for cmd in commands:
        kind = cmd.kind
        if kind == "text":
            canvas.create_text(cmd.x - sx, cmd.y - sy, text=cmd.text,
                               font=font_for(cmd.size, cmd.weight, cmd.style, cmd.family),
                               fill=cmd.color, anchor="nw")
        elif kind == "rect":
            canvas.create_rectangle(cmd.x - sx, cmd.y - sy, cmd.x + cmd.w - sx,
                                    cmd.y + cmd.h - sy, fill=cmd.fill or "",
                                    outline=cmd.outline or "", width=1)
        elif kind == "line":
            canvas.create_line(cmd.x1 - sx, cmd.y1 - sy, cmd.x2 - sx, cmd.y2 - sy,
                               fill=cmd.color, width=cmd.width)
        elif kind == "image":
            canvas.create_image(cmd.x - sx, cmd.y - sy, image=photo_for(cmd.key),
                                anchor="nw")
        elif kind == "control" and cmd.control != "button":
            canvas.create_window(cmd.x - sx, cmd.y - sy, window=widget_for(cmd).widget,
                                 anchor="nw", width=cmd.w, height=cmd.h)
