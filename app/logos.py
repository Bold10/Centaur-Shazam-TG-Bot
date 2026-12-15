import os
import httpx
from .fonts import ASSETS

DIR = os.path.join(ASSETS, "logos")


async def ensure(symbol, url=""):
    path = os.path.join(DIR, f"{symbol}.png")
    if os.path.exists(path):
        return
    os.makedirs(DIR, exist_ok=True)
    fallback = f"https://cdn.jsdelivr.net/gh/spothq/cryptocurrency-icons@master/128/color/{symbol.lower()}.png"
    async with httpx.AsyncClient(timeout=10, follow_redirects=True) as c:
        for u in (url, fallback):
            if not u:
                continue
            try:
                r = await c.get(u)
                if r.status_code == 200 and r.content:
                    with open(path, "wb") as f:
                        f.write(r.content)
                    return
            except Exception:
                continue