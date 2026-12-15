import io
import random
import time
import httpx
from PIL import Image, ImageDraw
from . import fonts
from .config import MODE
from .sample import BASE_PRICE

TF = {
    "15m": ("15m", 24 * 3600, 900, "%H:%M"),
    "1h": ("1h", 3 * 86400, 3600, "%b %d %H:%M"),
    "4h": ("4h", 14 * 86400, 14400, "%b %d"),
    "1d": ("1d", 90 * 86400, 86400, "%b %d"),
    "1w": ("1w", 365 * 86400, 604800, "%b %d"),
}
BG = (11, 14, 20)
GRID = (28, 34, 46)
MUTED = (140, 152, 170)
WHITE = (240, 244, 250)
LINE = (96, 165, 255)
LONG_C = (52, 211, 120)
SHORT_C = (242, 95, 95)


def fmt_price(p):
    if p >= 1000:
        return f"{p:,.0f}"
    if p >= 1:
        return f"{p:,.2f}"
    if p >= 0.01:
        return f"{p:.4f}"
    return f"{p:.8f}".rstrip("0")


def _synthetic(symbol, tf):
    _, span, step, _ = TF[tf]
    rnd = random.Random(f"{symbol}{tf}")
    n = span // step
    now = int(time.time())
    price = BASE_PRICE.get(symbol, 1.0)
    vol = 0.006 * (step / 3600) ** 0.5
    pts = []
    for i in range(n):
        price *= 1 + rnd.gauss(0, vol)
        pts.append((now - (n - i) * step, price))
    scale = BASE_PRICE.get(symbol, 1.0) / pts[-1][1]
    return [(t, p * scale) for t, p in pts]


async def candles(symbol, tf):
    if MODE == "sample":
        return _synthetic(symbol, tf)
    interval, span, _, _ = TF[tf]
    end = int(time.time())
    start = end - span
    try:
        async with httpx.AsyncClient(timeout=15) as c:
            for coin in (symbol, "k" + symbol):
                r = await c.post(
                    "https://api.hyperliquid.xyz/info",
                    json={"type": "candleSnapshot",
                          "req": {"coin": coin, "interval": interval,
                                  "startTime": start * 1000, "endTime": end * 1000}},
                )
                if r.status_code == 200 and r.json():
                    return [(int(x["t"]) // 1000, float(x["c"])) for x in r.json()]
    except Exception:
        return []
    return []


def render(symbol, tf, pts, marks):
    W, H = 1024, 640
    L, R, T, B = 100, 40, 110, 70
    pw, ph = W - L - R, H - T - B
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    small = fonts.font(20, "body")

    ts = [p[0] for p in pts]
    px = [p[1] for p in pts]
    t0, t1 = ts[0], ts[-1]
    lo, hi = min(px), max(px)
    pad = (hi - lo) * 0.10 or hi * 0.01
    lo, hi = lo - pad, hi + pad

    def X(t):
        return L + (t - t0) / ((t1 - t0) or 1) * pw

    def Y(p):
        return T + ph - (p - lo) / ((hi - lo) or 1) * ph

    d.text((L, 44), f"${symbol}", font=fonts.font(48, "bold"), fill=WHITE, anchor="lm")
    d.text((L + d.textlength(f"${symbol}", font=fonts.font(48, "bold")) + 18, 48), tf.upper(),
           font=fonts.font(30, "bold"), fill=MUTED, anchor="lm")
    d.text((L, 84), "Times in UTC · triangles mark tracked-trader entries", font=small, fill=MUTED, anchor="lm")

    for i in range(5):
        y = T + ph * i / 4
        d.line((L, y, W - R, y), fill=GRID, width=1)
        d.text((L - 12, y), fmt_price(hi - (hi - lo) * i / 4), font=small, fill=MUTED, anchor="rm")
    fmt = TF[tf][3]
    for i in range(5):
        t = t0 + (t1 - t0) * i / 4
        d.text((L + pw * i / 4, H - B + 26), time.strftime(fmt, time.gmtime(t)), font=small, fill=MUTED, anchor="mm")

    line = [(X(t), Y(p)) for t, p in pts]
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(overlay).polygon(line + [(line[-1][0], T + ph), (line[0][0], T + ph)], fill=(70, 140, 255, 40))
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    d = ImageDraw.Draw(img)
    d.line(line, fill=LINE, width=3, joint="curve")

    for t, side in marks:
        if t < t0 or t > t1:
            continue
        i = min(range(len(ts)), key=lambda k: abs(ts[k] - t))
        x, y = X(ts[i]), Y(px[i])
        if side == "long":
            tri, col = [(x, y - 20), (x - 10, y - 3), (x + 10, y - 3)], LONG_C
        else:
            tri, col = [(x, y + 20), (x - 10, y + 3), (x + 10, y + 3)], SHORT_C
        d.polygon(tri, fill=col, outline=BG)

    last = px[-1]
    label = fmt_price(last)
    lw = d.textlength(label, font=fonts.font(22, "bold")) + 20
    d.rounded_rectangle((W - R - lw, 30, W - R, 66), radius=12, fill=(22, 34, 52), outline=(62, 95, 140), width=2)
    d.text((W - R - lw / 2, 48), label, font=fonts.font(22, "bold"), fill=WHITE, anchor="mm")

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
