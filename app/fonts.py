import os
from functools import lru_cache
from PIL import ImageFont

ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
FONT_DIR = os.path.join(ASSETS, "fonts")


@lru_cache(maxsize=64)
def font(size, role="body"):
    bold = role in ("bold", "ticker")
    custom = [os.path.join(FONT_DIR, f"{role}.ttf")]
    if role == "ticker":
        custom.append(os.path.join(FONT_DIR, "bold.ttf"))
    system = (
        ["arialbd.ttf", "segoeuib.ttf", "DejaVuSans-Bold.ttf"]
        if bold
        else ["arial.ttf", "segoeui.ttf", "DejaVuSans.ttf"]
    )
    for name in custom + system:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()
