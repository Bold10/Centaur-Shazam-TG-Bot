from .models import AssetView, Verdict

MIN_TRADERS = 3
DIVERGENCE_GAP = 40
CROWDED_SHARE = 0.8
CROWDED_MIN_TRADERS = 7
CONFIRM_MIN = 20
SPLIT_SHARE = 0.6


def _side(x):
    return "long" if x > 0 else "short"


def decide(v: AssetView) -> Verdict:
    if v.total < MIN_TRADERS:
        return Verdict(
            "THIN COVERAGE",
            f"Only {v.total} tracked trader{'s' if v.total != 1 else ''} hold this. Too few to say anything.",
            "neutral",
        )

    lean = "long" if v.longs >= v.shorts else "short"
    share = max(v.longs, v.shorts) / v.total

    if v.smart_net is not None and v.crowd_net is not None:
        opposite = (v.smart_net > 0) != (v.crowd_net > 0)
        if opposite and abs(v.smart_net - v.crowd_net) >= DIVERGENCE_GAP:
            return Verdict(
                "SMART MONEY DISAGREES",
                f"Smart money leans {_side(v.smart_net)} while the crowd leans {_side(v.crowd_net)}.",
                "bad",
            )

    crowded = v.crowded_side or (
        lean if share >= CROWDED_SHARE and v.total >= CROWDED_MIN_TRADERS else None
    )
    if crowded:
        return Verdict(
            f"CROWDED {crowded.upper()}",
            f"Most tracked traders are already {crowded}. Crowded trades unwind fast.",
            "warn",
        )

    if v.smart_net is not None and v.crowd_net is not None:
        same = (v.smart_net > 0) == (v.crowd_net > 0)
        if same and min(abs(v.smart_net), abs(v.crowd_net)) >= CONFIRM_MIN:
            side = _side(v.smart_net)
            return Verdict(
                f"CONFIRMED {side.upper()}",
                f"Smart money and the crowd both lean {side}.",
                "good",
            )

    if share < SPLIT_SHARE:
        return Verdict("SPLIT", "Tracked traders are divided on this one.", "neutral")

    return Verdict(
        f"LEANING {lean.upper()}",
        f"{max(v.longs, v.shorts)} of {v.total} tracked traders are {lean}, with no extra signal.",
        "good" if lean == "long" else "bad",
    )
