import os
from functools import lru_cache
from PIL import Image, ImageDraw, ImageStat
from .fonts import ASSETS

PILL_BOX = (55, 300, 745, 402)
BAR_BOX = (60, 556, 964, 624)
ICON_COVER = (92, 326, 142, 376)
HEADER_COVER = (90, 60, 336, 90)
ARROW_COVERS = ((418, 733, 486, 775), (875, 732, 942, 774))


def hue_shift(img, deg):
    h, s, v = img.convert("HSV").split()
    off = int(round(deg / 360 * 255))
    h = h.point(lambda x: (x + off) % 256)
    return Image.merge("HSV", (h, s, v)).convert("RGB")


def desaturate(img):
    h, s, v = img.convert("HSV").split()
    s = s.point(lambda x: int(x * 0.10))
    v = v.point(lambda x: int(x * 0.85))
    return Image.merge("HSV", (h, s, v)).convert("RGB")


@lru_cache(maxsize=1)
def _raw():
    for name in ("template.png", "template.jpg", "template.jpeg"):
        path = os.path.join(ASSETS, name)
        if os.path.exists(path):
            im = Image.open(path).convert("RGB")
            return im.resize((1024, 1024)) if im.size != (1024, 1024) else im
    raise FileNotFoundError("Put your card design in assets/template.png or assets/template.jpg")


def _clone(img, box, dx):
    x0, y0, x1, y1 = box
    img.paste(img.crop((x0 + dx, y0, x1 + dx, y1)), (x0, y0))


def _hblend(img, box):
    x0, y0, x1, y1 = box
    px = img.load()
    for y in range(y0, y1):
        a = [px[x, y] for x in range(x0 - 4, x0)]
        b = [px[x, y] for x in range(x1, x1 + 4)]
        la = tuple(sum(c[i] for c in a) / 4 for i in range(3))
        lb = tuple(sum(c[i] for c in b) / 4 for i in range(3))
        for x in range(x0, x1):
            t = (x - x0) / max(1, x1 - x0 - 1)
            px[x, y] = tuple(int(la[i] * (1 - t) + lb[i] * t) for i in range(3))


@lru_cache(maxsize=1)
def _clean():
    im = _raw().copy()
    _hblend(im, ICON_COVER)
    for box in ARROW_COVERS:
        _clone(im, box, -110)
    _clone(im, HEADER_COVER, 400)
    return im


def base():
    return _clean().copy()


@lru_cache(maxsize=8)
def pill(tone):
    crop = _clean().crop(PILL_BOX)
    if tone == "bad":
        return crop
    if tone == "warn":
        return hue_shift(crop, 38)
    if tone == "good":
        return hue_shift(crop, 128)
    return desaturate(crop)


def _smooth_tile(raw, x_lo, x_hi, y0, y1, width=24, margin=8):
    best, best_x = None, x_lo
    for x in range(x_lo, x_hi - width):
        top = ImageStat.Stat(raw.crop((x, y0, x + width, y0 + margin))).stddev
        bottom = ImageStat.Stat(raw.crop((x, y1 - margin, x + width, y1))).stddev
        score = sum(top) + sum(bottom)
        if best is None or score < best:
            best, best_x = score, x
    return raw.crop((best_x, y0, best_x + width, y1))


@lru_cache(maxsize=256)
def build_bar(longs, shorts):
    raw = _raw()
    x0, y0, x1, y1 = BAR_BOX
    w, h = x1 - x0, y1 - y0
    cap = 36
    lc = raw.crop((x0, y0, x0 + cap, y1))
    rc = raw.crop((x1 - cap, y0, x1, y1))
    gt = _smooth_tile(raw, 130, 640, y0, y1)
    rt = _smooth_tile(raw, 745, 915, y0, y1)
    total = longs + shorts
    if total == 0:
        lc, rc, gt, rt = (desaturate(i) for i in (lc, rc, gt, rt))
        split = w // 2
    elif shorts == 0:
        rc, rt = hue_shift(rc, 135), hue_shift(rt, 135)
        split = w
    elif longs == 0:
        lc, gt = hue_shift(lc, -135), hue_shift(gt, -135)
        split = 0
    else:
        split = max(cap + 10, min(w - cap - 10, int(w * longs / total)))

    strip = Image.new("RGB", (w, h))

    def fill(tile, xa, xb):
        x = xa
        while x < xb:
            strip.paste(tile, (x, 0))
            x += tile.width

    fill(gt, 0, split)
    fill(rt, split, w)
    strip.paste(lc, (0, 0))
    strip.paste(rc, (w - cap, 0))
    if 0 < split < w:
        ImageDraw.Draw(strip).rectangle((split - 1, 9, split + 1, h - 9), fill=(12, 16, 22))
    return strip
