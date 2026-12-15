from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Asset:
    id: int
    symbol: str
    name: str
    logo_url: str = ""


@dataclass
class Thesis:
    claim: str
    backers: int = 0


@dataclass
class Position:
    trader: str
    side: str  # "long" or "short"
    entry: Optional[float] = None
    opened_at: Optional[int] = None  # unix seconds
    source_url: str = ""
    asset: str = ""
    status: str = "open"
    ret_1d: Optional[float] = None   # percent
    ret_7d: Optional[float] = None
    ret_30d: Optional[float] = None
    trader_id: Optional[int] = None
    trader_slug: str = ""
    profile_url: str = ""
    position_id: Optional[int] = None

@dataclass
class AssetView:
    asset: Asset
    longs: int = 0
    shorts: int = 0
    smart_net: Optional[float] = None   # -100 (all short) to +100 (all long)
    crowd_net: Optional[float] = None
    crowded_side: Optional[str] = None  # "long" or "short"
    trend_delta: Optional[int] = None   # change in net trader count
    theses: List[Thesis] = field(default_factory=list)
    positions: List[Position] = field(default_factory=list)

    @property
    def total(self) -> int:
        return self.longs + self.shorts


@dataclass
class Verdict:
    label: str
    reason: str
    tone: str  # good, bad, warn, neutral
