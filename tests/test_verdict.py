from app.models import Asset, AssetView
from app.verdict import decide

A = Asset(1, "SOL", "Solana")


def v(**kw):
    return AssetView(asset=A, **kw)


def test_thin():
    assert decide(v(longs=1, shorts=1)).label == "THIN COVERAGE"


def test_smart_disagrees():
    assert decide(v(longs=14, shorts=5, smart_net=-35, crowd_net=48)).label == "SMART MONEY DISAGREES"


def test_crowded_from_share():
    assert decide(v(longs=18, shorts=2)).label == "CROWDED LONG"


def test_crowded_from_fade_signal():
    assert decide(v(longs=6, shorts=4, crowded_side="short")).label == "CROWDED SHORT"


def test_confirmed():
    assert decide(v(longs=9, shorts=4, smart_net=40, crowd_net=35)).label == "CONFIRMED LONG"


def test_split():
    assert decide(v(longs=6, shorts=5)).label == "SPLIT"


def test_leaning():
    assert decide(v(longs=7, shorts=3)).label == "LEANING LONG"
