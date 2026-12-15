import asyncio
import os

os.environ["CENTAUR_MODE"] = "sample"

from app import card, chart, sample  # noqa: E402
from app.verdict import decide  # noqa: E402


def test_cards_render_for_all_samples():
    for sym in ("SOL", "BTC", "ETH", "PEPE"):
        view = sample.view(sample.resolve(sym))
        png = card.render(view, decide(view))
        assert png[:8] == b"\x89PNG\r\n\x1a\n"


def test_chart_renders_for_every_timeframe():
    view = sample.view(sample.resolve("SOL"))
    marks = [(p.opened_at, p.side) for p in view.positions]
    for tf in chart.TF:
        pts = asyncio.run(chart.candles("SOL", tf))
        assert chart.render("SOL", tf, pts, marks)[:4] == b"\x89PNG"
