import html
from statistics import mean

WINDOWS = (("1D", "ret_1d"), ("7D", "ret_7d"), ("30D", "ret_30d"))
DISCLAIMER = "<i>Past performance does not predict future results. Data: Centaur</i>"


def _avg(ps, attr):
    vals = [getattr(p, attr) for p in ps if getattr(p, attr) is not None]
    return mean(vals) if vals else None


def _pct(x):
    return "n/a" if x is None else f"{x:+.1f}%"


def _win_rate(ps, attr="ret_7d"):
    vals = [getattr(p, attr) for p in ps if getattr(p, attr) is not None]
    if not vals:
        return None
    return sum(1 for v in vals if v > 0) / len(vals) * 100


def _table(groups):
    rows = [("", "1D", "7D", "30D")]
    for name, ps in groups:
        rows.append((name,) + tuple(_pct(_avg(ps, a)) for _, a in WINDOWS))
    w0 = max(len(r[0]) for r in rows)
    lines = []
    for r in rows:
        lines.append(f"{r[0]:<{w0}}  {r[1]:>8}  {r[2]:>8}  {r[3]:>8}")
    return "\n".join(lines)


def _name(p):
    n = html.escape(p.trader)
    return f'<a href="{html.escape(p.source_url)}">{n}</a>' if p.source_url else n


def _line(p):
    return f"• {_name(p)} · {p.side.upper()} · {_pct(p.ret_7d)}"


def _summary(positions, title, count_line):
    longs = [p for p in positions if p.side == "long"]
    shorts = [p for p in positions if p.side == "short"]
    out = [title, count_line.format(n=len(positions), l=len(longs), s=len(shorts)), "",
           "<pre>" + _table([("All", positions), ("Long", longs), ("Short", shorts)]) + "</pre>"]
    wr = _win_rate(positions)
    if wr is not None:
        out.append(f"7D win rate: <b>{wr:.0f}%</b> of positions in profit")
    return out


def asset_history_text(symbol, positions):
    if not positions:
        return f"<b>${html.escape(symbol)}</b>: no position history available right now."
    out = _summary(positions, f"<b>📜 ${html.escape(symbol)} · position history</b>",
                   "{n} positions from tracked traders ({l} long, {s} short)")
    ranked = sorted((p for p in positions if p.ret_7d is not None), key=lambda p: p.ret_7d, reverse=True)
    if ranked:
        out += ["", "<b>Best 7D</b>"] + [_line(p) for p in ranked[:3]]
        out += ["", "<b>Worst 7D</b>"] + [_line(p) for p in ranked[-3:][::-1]]
    out += ["", DISCLAIMER]
    return "\n".join(out)[:4000]


def trader_history_text(name, positions):
    if not positions:
        return f"<b>{html.escape(name)}</b>: no position history available right now."
    out = _summary(positions, f"<b>📜 {html.escape(name)} · position history</b>",
                   "{n} positions ({l} long, {s} short)")
    recent = sorted(positions, key=lambda p: p.opened_at or 0, reverse=True)[:8]
    out += ["", "<b>Recent positions</b>"]
    for p in recent:
        tag = f"${html.escape(p.asset)}" if p.asset else "position"
        out.append(f"• {tag} {p.side.upper()} · 1D {_pct(p.ret_1d)} · 7D {_pct(p.ret_7d)} · 30D {_pct(p.ret_30d)}")
    out += ["", DISCLAIMER]
    return "\n".join(out)[:4000]
