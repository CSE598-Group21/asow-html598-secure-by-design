"""Scroll clamping. Decision Q89: clamp scrolling to the content bounds."""
VIEW_WIDTH, VIEW_HEIGHT = 800, 600   # upstream lab2 WIDTH, HEIGHT


def clamp_scroll(x, y, page_width, page_height,
                 view_width=VIEW_WIDTH, view_height=VIEW_HEIGHT):
    max_x = max(0, page_width - view_width)
    max_y = max(0, page_height - view_height)
    return min(max(0, x), max_x), min(max(0, y), max_y)
