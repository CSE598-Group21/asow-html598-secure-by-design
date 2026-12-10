"""Shared test helpers: in-memory images (Decision Q83) and page builders."""
import io

from PIL import Image


def png(width, height, color=(255, 0, 0), pad_to=None):
    """PNG bytes; pad_to appends bytes after IEND to reach an exact size."""
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color).save(buf, format="PNG")
    data = buf.getvalue()
    if pad_to is not None:
        assert pad_to >= len(data), (pad_to, len(data))
        data += b"\0" * (pad_to - len(data))
    return data


def encoded(width, height, fmt, **kw):
    buf = io.BytesIO()
    Image.new("RGB", (width, height), (0, 128, 0)).save(buf, format=fmt, **kw)
    return buf.getvalue()


def animated_gif():
    """Two frames: red first, blue second."""
    frames = [Image.new("RGB", (4, 4), c) for c in ((255, 0, 0), (0, 0, 255))]
    buf = io.BytesIO()
    frames[0].save(buf, format="GIF", save_all=True, append_images=frames[1:],
                   duration=100, loop=0)
    return buf.getvalue()


def doc(body, title=None):
    t = f' title="{title}"' if title else ""
    return f'<h598 version="5.98"{t}>{body}</h598>'.encode("utf-8")
