import asyncio
from datetime import datetime
from typing import Optional
import httpx
from . import cache, sample
from .config import (CENTAUR_API_BASE, CENTAUR_API_KEY, CENTAUR_AUTH_HEADER,
                     CENTAUR_AUTH_PREFIX, MODE)
from .models import Asset, AssetView, Position, Thesis

PATHS = {
    "traders": "/v2/traders",
    "instruments": "/v2/instruments",
    "theses": "/v2/theses",
    "positions": "/v2/positions",
    "open_positions": "/v2/positions/open",
    "rankings": "/v2/traders/rankings",
    "events": "/v2/events",
}

_client = httpx.AsyncClient(
    base_url=CENTAUR_API_BASE,
    headers={CENTAUR_AUTH_HEADER: f"{CENTAUR_AUTH_PREFIX}{CENTAUR_API_KEY}"},
    timeout=15,
)


async def _get(path, **params):
    r = await _client.get(path, params=params)
    r.raise_for_status()
    return r.json()


def _rows(data):
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        inner = data.get("data", data)
        if isinstance(inner, list):
            return inner
        if isinstance(inner, dict):
            for k in ("results", "theses", "items", "rows", "data"):
                v = inner.get(k)
                if isinstance(v, list):
                    return v
            for v in inner.values():
                if isinstance(v, list):
                    return v
    return []

def _first(d, *keys):
    for k in keys:
        if isinstance(d, dict) and d.get(k) is not None:
            return d[k]
    return None


def _num(d, *keys):
    v = _first(d, *keys)
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def _asset_id(row):
    aid = _first(row, "assetId", "asset_id")
    if aid is None:
        aid = (row.get("asset") or {}).get("id") if isinstance(row, dict) else None
    return aid


def _row_for(rows, asset_id):
    for r in rows:
        if _asset_id(r) == asset_id:
            return r
    return None


def _ts(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return int(v / 1000) if v > 1e12 else int(v)
    try:
        return int(datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp())
    except ValueError:
        return None


def _ret(row, w):
    p = (row.get("timeBasedPerformances") or {}).get(w.upper())
    if isinstance(p, dict):
        return _num(p, "returnPercentage")
    return None


def _position(row, names=None):
    tid = row.get("traderId")
    info = (names or {}).get(tid) or {}
    trader = row.get("trader") or {}
    name = (_first(trader, "name", "handle", "username")
            or info.get("name")
            or (f"Trader {tid}" if tid is not None else "trader"))
    side = str(_first(row, "direction", "side") or "long").lower()
    url = _first(row, "sourceUrl", "postUrl") or _first(row.get("source") or {}, "url") or ""
    closed = _first(row, "closeAt", "closedAt")
    return Position(
        trader=str(name),
        side="short" if side.startswith("short") else "long",
        entry=_num(row, "openPrice", "entryPrice", "entry"),
        opened_at=_ts(_first(row, "openAt", "openedAt", "timestamp", "createdAt")),
        source_url=str(url),
        asset=str((row.get("asset") or {}).get("symbol") or ""),
        status="closed" if closed else "open",
        ret_1d=_ret(row, "1d"),
        ret_7d=_ret(row, "7d"),
        ret_30d=_ret(row, "30d"),
        trader_id=tid,
        trader_slug=info.get("slug", ""),
        profile_url=info.get("profile", ""),
        position_id=row.get("id"),
    )


def _good(x):
    return None if isinstance(x, Exception) else x


async def _names(rows):
    ids = sorted({r.get("traderId") for r in rows
                  if isinstance(r, dict) and r.get("traderId") is not None})
    out = {}
    for i in range(0, len(ids), 20):
        chunk = ids[i:i + 20]
        try:
            data = await _get(PATHS["traders"], traderIds=",".join(str(x) for x in chunk))
        except Exception as e:
            print("traders FAILED:", e, getattr(getattr(e, "response", None), "text", ""))
            continue
        for t in _rows(data):
            if isinstance(t, dict):
                src = t.get("source") or {}
                out[t.get("id")] = {
                    "name": _first(t, "name", "displayName") or _first(src, "displayName", "handle"),
                    "slug": t.get("slug") or "",
                    "profile": src.get("profileUrl") or "",
                }
    return out

async def resolve(symbol: str) -> Optional[Asset]:
    if MODE == "sample":
        return sample.resolve(symbol)
    rows = _rows(await _get(PATHS["instruments"], instrumentRefs=symbol.upper()))
    if not rows:
        return None
    r = rows[0]
    aid = _asset_id(r)
    if aid is None:
        return None
    name = _first(r.get("asset") or {}, "name") or _first(r, "name") or symbol.upper()
    logo = _first(r.get("asset") or {}, "logoUrl") or _first(r, "logoUrl") or ""
    return Asset(int(aid), symbol.upper(), str(name), str(logo))


async def _pages(path, pages=5, **params):
    rows, cursor = [], None
    for _ in range(pages):
        q = dict(params)
        if cursor:
            q["cursor"] = cursor
        data = await _get(path, **q)
        rows += [r for r in _rows(data) if isinstance(r, dict)]
        meta = (data.get("data") or {}).get("meta") or {}
        cursor = meta.get("nextCursor")
        if not meta.get("hasMore") or not cursor:
            break
    return rows


async def _smart_ids(asset_id):
    key = f"smart:{asset_id}"
    hit = cache.get(key)
    if hit is not None:
        return hit
    ids = set()
    for metric in ("avg_return", "win_rate"):
        data = await _get(PATHS["rankings"], metric=metric, assetIds=asset_id,
                          timeBasedPerformanceWindow="30D", minPositions=2, limit=50)
        ids |= {r.get("traderId") for r in _rows(data)
                if isinstance(r, dict) and r.get("traderId") is not None}
    cache.put(key, ids, 3600)
    return ids


def _net(ps):
    if len(ps) < 2:
        return None
    longs = sum(1 for p in ps if p.side == "long")
    return (longs - (len(ps) - longs)) / len(ps) * 100


async def _holder_scores(ids):
    ids = sorted(i for i in ids if i is not None)
    scores = {}
    for i in range(0, len(ids), 20):
        chunk = ids[i:i + 20]
        try:
            data = await _get("/v2/traders/stats", traderIds=",".join(str(x) for x in chunk))
        except Exception as e:
            print("stats FAILED:", e, getattr(getattr(e, "response", None), "text", ""))
            continue
        for r in _rows(data):
            if not isinstance(r, dict):
                continue
            perf = ((r.get("summary") or {}).get("timeBasedPerformances") or {}).get("30D") or {}
            v = perf.get("averageReturnPercentage")
            if r.get("traderId") is not None and v is not None:
                scores[r["traderId"]] = v
    return scores


async def _post_urls(asset_id, wanted):
    """wanted: set of position ids. Returns {position_id: post_url}."""
    rows = await _pages(PATHS["events"], pages=4, assetIds=asset_id, limit=200)
    msg_for = {}
    for r in rows:
        pid, mid = r.get("positionId"), r.get("messageId")
        if r.get("type") == "open" and pid in wanted and mid and pid not in msg_for:
            msg_for[pid] = mid
    ids = sorted(set(msg_for.values()))
    url_for = {}
    for i in range(0, len(ids), 20):
        chunk = ids[i:i + 20]
        try:
            data = await _get("/v2/messages", ids=",".join(chunk))
        except Exception as e:
            print("messages FAILED:", e, getattr(getattr(e, "response", None), "text", ""))
            continue
        for m in _rows(data):
                if isinstance(m, dict):
                    url = ((m.get("source") or {}).get("preview") or {}).get("url")
                    if url:
                        url_for[m.get("id")] = url
    return {pid: url_for[mid] for pid, mid in msg_for.items() if mid in url_for}


async def fetch_view(asset: Asset) -> AssetView:
    if MODE == "sample":
        return sample.view(asset)

    plist, theses, smart_ids = await asyncio.gather(
        _pages(PATHS["open_positions"], assetIds=asset.id, limit=200),
        _get(PATHS["theses"], assetIds=asset.id, limit=30),
        _smart_ids(asset.id),
        return_exceptions=True,
    )
    for label, r in (("positions", plist), ("theses", theses), ("rankings", smart_ids)):
        if isinstance(r, Exception):
            body = getattr(getattr(r, "response", None), "text", "")
            print(label, "FAILED:", r, body)

    view = AssetView(asset=asset)

    if not isinstance(theses, Exception):
        mine = [t for t in _rows(theses) if isinstance(t, dict) and t.get("assetId") == asset.id]
        mine.sort(key=lambda t: t.get("backerCount") or 0, reverse=True)
        for t in mine[:3]:
            claim = _first(t, "title", "statement", "claim")
            if claim:
                view.theses.append(Thesis(str(claim), int(t.get("backerCount") or 0)))

    if not isinstance(plist, Exception):
        names = await _names(plist)
        view.positions = [_position(r, names) for r in plist]
        view.longs = sum(1 for p in view.positions if p.side == "long")
        view.shorts = len(view.positions) - view.longs
        try:
            urls = await _post_urls(asset.id, {p.position_id for p in view.positions})
            for p in view.positions:
                p.source_url = urls.get(p.position_id, "")
        except Exception as e:
            print("events FAILED:", e, getattr(getattr(e, "response", None), "text", ""))
        scores = await _holder_scores({p.trader_id for p in view.positions})
        ranked = sorted((p for p in view.positions if p.trader_id in scores),
                        key=lambda p: scores[p.trader_id], reverse=True)
        cut = max(2, len(ranked) // 3)
        smart, rest = ranked[:cut], ranked[cut:]
        print("scored:", len(ranked), "smart:", len(smart), "rest:", len(rest))
        view.smart_net = _net(smart)
        view.crowd_net = _net(rest + [p for p in view.positions if p.trader_id not in scores])

    return view


async def fetch_history(asset: Asset):
    if MODE == "sample":
        return sample.history(asset.symbol)
    rows = [r for r in _rows(await _get(PATHS["positions"], assetIds=asset.id, limit=100))
            if isinstance(r, dict)]
    names = await _names(rows)
    out = []
    for r in rows:
        p = _position(r, names)
        p.asset = p.asset or asset.symbol
        out.append(p)
    return out


async def resolve_trader(ref: str):
    if MODE == "sample":
        return sample.resolve_trader(ref)
    rows = _rows(await _get(PATHS["traders"], traderRefs=ref))
    if not rows:
        return None
    r = rows[0]
    return {"id": r.get("id"), "name": _first(r, "name", "handle", "username") or ref}


async def fetch_trader_history(trader: dict):
    if MODE == "sample":
        return sample.trader_history(trader["name"])
    rows = [r for r in _rows(await _get(PATHS["positions"], traderIds=trader["id"], limit=100))
            if isinstance(r, dict)]
    names = await _names(rows)
    return [_position(r, names) for r in rows]
