import random
import re
import time
from .models import Asset, AssetView, Position, Thesis

_ASSETS = {
    "SOL": Asset(1, "SOL", "Solana"),
    "BTC": Asset(2, "BTC", "Bitcoin"),
    "ETH": Asset(3, "ETH", "Ethereum"),
    "PEPE": Asset(4, "PEPE", "Pepe"),
}

BASE_PRICE = {"SOL": 140.0, "BTC": 95000.0, "ETH": 3400.0, "PEPE": 0.00001}

_SPEC = {
    "SOL": dict(longs=14, shorts=5, smart_net=-35, crowd_net=48,
                theses=[Thesis("Network activity is up while price lags, so a catch-up move is likely", 7),
                        Thesis("Supply unlocks will cap upside through year end", 3)]),
    "BTC": dict(longs=31, shorts=9, smart_net=42, crowd_net=38,
                theses=[Thesis("Spot ETF inflows keep absorbing supply", 12)]),
    "ETH": dict(longs=11, shorts=10, smart_net=6, crowd_net=-4,
                theses=[Thesis("ETH/BTC is at a base and needs a catalyst", 4)]),
    "PEPE": dict(longs=2, shorts=0, smart_net=None, crowd_net=None, theses=[]),
}


def resolve(symbol):
    return _ASSETS.get(symbol.upper())


def _positions(symbol, longs, shorts, extra=0):
    rnd = random.Random(symbol)
    base = BASE_PRICE[symbol]
    now = int(time.time())
    out = []
    for i in range(longs + shorts + extra):
        is_open = i < longs + shorts
        side = ("long" if i < longs else "short") if is_open else rnd.choice(["long", "short"])
        age = rnd.uniform(1, 60) * 3600 if is_open else rnd.uniform(3, 25) * 86400
        out.append(Position(
            trader=f"Sample Trader {i + 1:02d}",
            side=side,
            entry=base * (1 + rnd.gauss(0, 0.02)),
            opened_at=now - int(age),
            source_url="https://centaur.io",
            asset=symbol,
            status="open" if is_open else "closed",
            ret_1d=rnd.gauss(0.3, 3.0),
            ret_7d=rnd.gauss(2.0, 9.0),
            ret_30d=None if i % 4 == 0 else rnd.gauss(5.0, 18.0),
        ))
    return out


def view(asset):
    spec = _SPEC[asset.symbol]
    return AssetView(
        asset=asset,
        longs=spec["longs"],
        shorts=spec["shorts"],
        smart_net=spec["smart_net"],
        crowd_net=spec["crowd_net"],
        theses=list(spec["theses"]),
        positions=_positions(asset.symbol, spec["longs"], spec["shorts"]),
    )


def history(symbol):
    spec = _SPEC[symbol]
    return _positions(symbol, spec["longs"], spec["shorts"], extra=6)


def resolve_trader(ref):
    norm = ref.lower().strip()
    if norm in ("sample", "trader"):
        n = 1
    else:
        m = re.search(r"(\d+)$", norm)
        n = int(m.group(1)) if m and "sample" in norm else 0
    if not 1 <= n <= 31:
        return None
    return {"id": n, "name": f"Sample Trader {n:02d}"}


def trader_history(name):
    m = re.search(r"(\d+)$", name)
    if not m:
        return []
    i = int(m.group(1)) - 1
    out = []
    for sym, spec in _SPEC.items():
        ps = _positions(sym, spec["longs"], spec["shorts"], extra=6)
        if i < len(ps):
            out.append(ps[i])
    return out
