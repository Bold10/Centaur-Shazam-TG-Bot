import io
import os
from PIL import Image, ImageDraw
from . import fonts, template
from .models import AssetView, Verdict

LONG_C = (52, 211, 120)
SHORT_C = (242, 95, 95)
MUTED = (150, 162, 180)
WHITE = (240, 244, 250)
TONE = {"good": (64, 214, 124), "bad": (240, 92, 92), "warn": (247, 172, 45), "neutral": (150, 160, 175)}
COIN_CENTER = (874, 194)


def _fit(d, text, role, max_w, start, min_size=18):
    size = start
    while size > min_size:
        f = fonts.font(size, role)
        if d.textlength(text, font=f) <= max_w:
            return f
        size -= 2
    return fonts.font(min_size, role)


def _wrap(d, text, f, max_w):
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if d.textlength(trial, font=f) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines or [""]


def _clip(lines, n):
    if len(lines) <= n:
        return lines
    out = lines[:n]
    out[-1] = out[-1].rstrip(" .,;:") + "…"
    return out


def _icon(d, tone):
    cx, cy = 117, 351
    col = (255, 214, 214) if tone == "bad" else (255, 255, 255)
    d.ellipse((cx - 17, cy - 17, cx + 17, cy + 17), outline=col, width=3)
    if tone in ("bad", "warn"):
        d.line((cx, cy - 8, cx, cy + 3), fill=col, width=3)
        d.ellipse((cx - 2, cy + 7, cx + 2, cy + 11), fill=col)
    elif tone == "good":
        d.line((cx - 8, cy, cx - 2, cy + 7, cx + 9, cy - 7), fill=col, width=3, joint="curve")
    else:
        d.line((cx - 7, cy, cx + 7, cy), fill=col, width=3)


def _arrow(d, origin, net):
    ox, oy = origin
    if net is None:
        d.line((ox + 8, oy + 13, ox + 38, oy + 13), fill=MUTED, width=4)
        return
    up = net > 0
    col = LONG_C if up else SHORT_C
    pts = [(0, 26), (15, 12), (26, 19), (46, 1)]
    if not up:
        pts = [(x, 26 - y) for x, y in pts]
    pts = [(ox + x, oy + y) for x, y in pts]
    d.line(pts, fill=col, width=4, joint="curve")
    ex, ey = pts[-1]
    s = 1 if up else -1
    d.line((ex - 13, ey + 1 * s + (0 if up else 0), ex, ey), fill=col, width=4)
    d.line((ex, ey, ex - 1, ey + 12 * s), fill=col, width=4)


def _lean(x):
    if x is None:
        return "N/A", "", MUTED
    return ("LONG" if x > 0 else "SHORT"), f" {abs(x):.0f}", (LONG_C if x > 0 else SHORT_C)


def _coin(img, d, symbol):
    path = os.path.join(fonts.ASSETS, "logos", f"{symbol}.png")
    cx, cy = COIN_CENTER
    if os.path.exists(path):
        logo = Image.open(path).convert("RGBA").resize((112, 112))
        mask = Image.new("L", (112, 112), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, 111, 111), fill=255)
        img.paste(logo, (cx - 56, cy - 56), mask)
        return
    f = _fit(d, symbol[:5], "bold", 100, 46)
    d.text((cx, cy), symbol[:5], font=f, fill=WHITE, anchor="mm")


def render(view: AssetView, verdict: Verdict) -> bytes:
    img = template.base()
    img.paste(template.pill(verdict.tone), template.PILL_BOX[:2])
    img.paste(template.build_bar(view.longs, view.shorts), template.BAR_BOX[:2])
    d = ImageDraw.Draw(img)

    d.text((92, 74), "CENTAUR SHAZAM", font=fonts.font(23, "bold"), fill=(150, 172, 205), anchor="lm")

    ticker = f"${view.asset.symbol}"
    d.text((66, 222), ticker, font=_fit(d, ticker, "ticker", 700, 122, 60), fill=WHITE, anchor="ls")
    d.text((69, 270), view.asset.name[:30], font=fonts.font(32, "body"), fill=MUTED, anchor="lm")
    _coin(img, d, view.asset.symbol)

    _icon(d, verdict.tone)
    d.text((152, 351), verdict.label, font=_fit(d, verdict.label, "bold", 548, 40), fill=WHITE, anchor="lm")

    f = fonts.font(29, "body")
    lines = _clip(_wrap(d, verdict.reason, f, 890), 2)
    ys = [440] if len(lines) == 1 else [422, 458]
    for line, y in zip(lines, ys):
        d.text((67, y), line, font=f, fill=WHITE, anchor="lm")

    d.text((67, 645), f"{view.longs} long", font=fonts.font(30, "bold"), fill=LONG_C, anchor="lm")
    d.text((957, 645), f"{view.shorts} short", font=fonts.font(30, "bold"), fill=SHORT_C, anchor="rm")

    for x, net, origin in ((89, view.smart_net, (428, 741)), (545, view.crowd_net, (885, 740))):
        word, num, col = _lean(net)
        fb = fonts.font(42, "bold")
        d.text((x, 772), word, font=fb, fill=col, anchor="lm")
        if num:
            d.text((x + d.textlength(word, font=fb), 772), num, font=fonts.font(42, "body"), fill=col, anchor="lm")
        _arrow(d, origin, net)

    if view.theses:
        t = view.theses[0]
        chip = f"{t.backers} backers"
        cf = fonts.font(19, "bold")
        cw = int(d.textlength(chip, font=cf)) + 26
        d.rounded_rectangle((233, 849, 233 + cw, 884), radius=10, fill=(22, 34, 52), outline=(62, 95, 140), width=2)
        d.text((233 + cw // 2, 867), chip, font=cf, fill=(130, 170, 225), anchor="mm")
        tl, tf = None, None
        for limit, sizes in ((1, (26, 24, 22)), (2, (26, 23, 20))):
            for size in sizes:
                tf = fonts.font(size, "body")
                tl = _wrap(d, t.claim, tf, 845)
                if len(tl) <= limit:
                    break
            if len(tl) <= limit:
                break
        tl = _clip(tl, 2)
        ys = [915] if len(tl) == 1 else [903, 932]
        for line, y in zip(tl, ys):
            d.text((87, y), line, font=tf, fill=WHITE, anchor="lm")
    else:
        d.text((87, 915), "No thesis published for this asset yet.", font=fonts.font(24, "body"), fill=MUTED, anchor="lm")

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
