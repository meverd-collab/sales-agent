from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
class Lead:
    lead_id: str
    company: str
    industry: str
    region: str
    employees: int
    budget: float
    product_interest: str
    units: int
    need_fit: float
    authority: float
    timeline_days: int
    engagement: float
    source: str


@dataclass
class Product:
    product: str
    list_price: float
    unit_cost: float
    min_margin_pct: float
    max_discount_pct: float
    our_quality: float


@dataclass
class CompetitorPrice:
    product: str
    competitor: str
    price: float
    quality: float
    date: str


@dataclass
class Deal:
    deal_id: str
    rep: str
    product: str
    customer: str
    amount: float
    status: str  # won | lost | open
    created: str
    closed: str


@dataclass
class ScoredLead:
    lead: Lead
    score: float
    tier: str  # HOT | WARM | COLD
    breakdown: dict = field(default_factory=dict)
    next_action: str = ""


@dataclass
class Proposal:
    lead_id: str
    company: str
    product: str
    units: int
    list_price: float
    offer_price: float
    floor_price: float
    discount_pct: float
    margin_pct: float
    total: float
    units_affordable: int
    needs_approval: bool
    notes: list[str] = field(default_factory=list)


@dataclass
class MarketPosition:
    product: str
    our_list: float
    competitor_count: int
    min_price: float
    avg_price: float
    max_price: float
    value_parity_price: float
    position: str  # above_market | at_market | below_market
    advice: str


@dataclass
class RepPerformance:
    rep: str
    won_amount: float
    won: int
    lost: int
    win_rate: float
    open_value: float
    forecast: float
    target: float
    attainment: float
    forecast_attainment: float
    grade: str
    alerts: list[str] = field(default_factory=list)


@dataclass
class SalesReport:
    month: str
    leads: list[ScoredLead]
    proposals: list[Proposal]
    market: list[MarketPosition]
    performance: list[RepPerformance]
    summary: str = ""
