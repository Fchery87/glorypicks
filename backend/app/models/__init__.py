"""Pydantic models for API contracts."""

from datetime import datetime
from enum import Enum, StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field


class AssetClass(StrEnum):
    """Asset class enum."""

    STOCK = "stock"
    CRYPTO = "crypto"
    FOREX = "forex"
    INDEX = "index"
    COMMODITY = "commodity"
    BOND = "bond"
    FIXED_INCOME = "fixed_income"
    ETF = "etf"
    DERIVATIVE = "derivative"


class Interval(StrEnum):
    """Timeframe interval enum."""

    M1 = "1m"
    M5 = "5m"
    M15 = "15m"
    M30 = "30m"
    H1 = "1h"
    H2 = "2h"
    H4 = "4h"
    D1 = "1d"
    W1 = "1w"
    MO1 = "1M"


class Recommendation(StrEnum):
    """Signal recommendation enum."""

    BUY = "Buy"
    SELL = "Sell"
    NEUTRAL = "Neutral"


DataSource = Literal["finnhub", "alphavantage", "binance", "demo", "deriv", "deriv_synthetic"]


class MiniSignal(StrEnum):
    """Per-timeframe signal enum."""

    BULLISH = "Bullish"
    BEARISH = "Bearish"
    NEUTRAL = "Neutral"


# ICT Strategy Models
class ICTSignalType(StrEnum):
    """ICT signal types."""

    BULLISH_BREAKER = "bullish_breaker"
    BEARISH_BREAKER = "bearish_breaker"
    FVG_BULLISH = "fvg_bullish"
    FVG_BEARISH = "fvg_bearish"
    MM_BUY_MODEL = "mm_buy_model"
    MM_SELL_MODEL = "mm_sell_model"
    BOS_BULLISH = "bos_bullish"
    BOS_BEARISH = "bos_bearish"
    MSS_BULLISH = "mss_bullish"
    MSS_BEARISH = "mss_bearish"
    NEUTRAL = "neutral"


class OrderBlock(BaseModel):
    """ICT Order Block representation."""

    high: float
    low: float
    timestamp: int
    type: Literal["bullish", "bearish"]
    confirmed: bool = False
    broken: bool = False
    breaker_confirmed: bool = False


class FairValueGap(BaseModel):
    """ICT Fair Value Gap representation."""

    high: float
    low: float
    start_timestamp: int
    end_timestamp: int
    direction: Literal["bullish", "bearish"]
    filled: bool = False
    fill_price: float | None = None


class MarketStructure(BaseModel):
    """ICT Market Structure state."""

    trend: Literal["bullish", "bearish", "neutral"]
    last_swing_high: float
    last_swing_low: float
    swing_high_timestamp: int
    swing_low_timestamp: int
    bos_confirmed: bool = False
    bos_direction: str | None = None
    mss_confirmed: bool = False
    mss_direction: str | None = None


class ICTSignalResult(BaseModel):
    """ICT Strategy Signal Result."""

    signal_type: ICTSignalType
    strength: float = Field(ge=0, le=100)
    confidence: float = Field(ge=0, le=100)
    price: float
    entry_zone_low: float
    entry_zone_high: float
    stop_loss: float
    take_profit: float
    rationale: list[str]
    market_phase: str | None = None
    liquidity_pool: float | None = None


class ICTAnalysis(BaseModel):
    """ICT Strategy Analysis Results."""

    signals: list[ICTSignalResult] = Field(default_factory=list)
    market_structure: MarketStructure | None = None
    order_blocks: list[OrderBlock] = Field(default_factory=list)
    fair_value_gaps: list[FairValueGap] = Field(default_factory=list)
    liquidity_pools: dict[str, dict[str, float]] = Field(default_factory=dict)
    timeframe_bias: dict[str, str] | None = None
    analysis_summary: str | None = None


AnnotationConcept = Literal[
    "order_block",
    "breaker_block",
    "fair_value_gap",
    "liquidity_pool",
    "liquidity_sweep",
    "bos",
    "mss",
    "kill_zone",
    "entry",
    "stop_loss",
    "take_profit",
]
AnnotationRenderType = Literal["zone", "level", "marker", "session"]
AnnotationStatus = Literal["active", "mitigated", "filled", "broken", "invalidated"]
TradePlanStatus = Literal["unlocked", "withheld", "none"]


class ICTAnnotation(BaseModel):
    """Chart-ready explanation of one ICT or SMC object."""

    id: str
    concept: AnnotationConcept
    render_type: AnnotationRenderType
    label: str
    direction: Literal["bullish", "bearish", "neutral"] | None = None
    timeframe: Interval
    price_low: float | None = None
    price_high: float | None = None
    price: float | None = None
    start_time: int | None = None
    end_time: int | None = None
    status: AnnotationStatus
    confidence: float = Field(ge=0, le=100)
    is_primary_setup: bool = False
    beginner_explanation: str
    detection_reason: str


class TradePlanChecklistItem(BaseModel):
    """One requirement used to decide whether a Trade Plan is shown."""

    key: str
    label: str
    passed: bool
    reason: str | None = None


class TakeProfitTarget(BaseModel):
    """A structural Trade Plan target."""

    label: str
    price: float
    reason: str
    risk_reward: float


class TradePlan(BaseModel):
    """Trade Plan with explicit visibility states."""

    status: TradePlanStatus
    setup: str | None = None
    direction: Literal["bullish", "bearish", "neutral"] | None = None
    confidence: float | None = None
    min_risk_reward_required: float = Field(1.5, ge=1.0, le=5.0)
    actual_risk_reward: float | None = None
    entry_zone_low: float | None = None
    entry_zone_high: float | None = None
    stop_loss: float | None = None
    take_profits: list[TakeProfitTarget] = Field(default_factory=list)
    checklist: list[TradePlanChecklistItem] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    withheld_reason: str | None = None


class ICTMapResponse(BaseModel):
    """Chart-ready ICT analysis for one symbol and interval."""

    symbol: str
    interval: Interval
    bias: Literal["bullish", "bearish", "neutral"]
    higher_timeframe_bias: dict[str, str] | None = None
    annotations: list[ICTAnnotation] = Field(default_factory=list)
    trade_plan: TradePlan
    analysis_summary: str
    updated_at: str
    source: DataSource

    # Keep the original fields while clients migrate to annotations.
    signals: list[ICTSignalResult] = Field(default_factory=list)
    market_structure: MarketStructure | None = None
    order_blocks: list[OrderBlock] = Field(default_factory=list)
    fair_value_gaps: list[FairValueGap] = Field(default_factory=list)
    liquidity_pools: dict[str, dict[str, float]] = Field(default_factory=dict)
    timeframe_bias: dict[str, str] | None = None


class Candle(BaseModel):
    """OHLCV candle data."""

    t: int = Field(..., description="Unix timestamp (seconds)")
    o: float = Field(..., description="Open price")
    h: float = Field(..., description="High price")
    l: float = Field(..., description="Low price")
    c: float = Field(..., description="Close price")
    v: float = Field(..., description="Volume")

    # Convenience properties for compatibility
    @property
    def timestamp(self) -> int:
        return self.t

    @property
    def open(self) -> float:
        return self.o

    @property
    def high(self) -> float:
        return self.h

    @property
    def low(self) -> float:
        return self.l

    @property
    def close(self) -> float:
        return self.c

    @property
    def volume(self) -> float:
        return self.v


class CandleFetch(BaseModel):
    """Candles together with the provider that produced them."""

    candles: list[Candle]
    source: DataSource


class HistoricalDataResponse(BaseModel):
    """Response model for GET /data endpoint."""

    symbol: str
    interval: Interval
    candles: list[Candle]
    source: DataSource


class SignalBreakdown(BaseModel):
    """Per-timeframe signal breakdown."""

    d1: MiniSignal = Field(..., description="Daily timeframe signal")
    h1: MiniSignal = Field(..., description="1-hour timeframe signal")
    m15: MiniSignal = Field(..., description="15-minute timeframe signal")


class SignalResponse(BaseModel):
    """Response model for GET /signal endpoint."""

    symbol: str
    recommendation: Recommendation
    strength: int = Field(..., ge=0, le=100, description="Signal strength 0-100")
    breakdown: SignalBreakdown
    rationale: list[str] = Field(..., description="Human-readable rationale bullets")
    updated_at: str = Field(..., description="ISO-8601 timestamp")
    data_sources: dict[str, DataSource] = Field(
        default_factory=dict, description="Provider used per interval, keyed by interval value"
    )
    ict_analysis: ICTAnalysis | None = Field(default=None, description="ICT strategy analysis")
    confidence_score: float | None = Field(
        default=None, ge=0, le=100, description="Overall confidence 0-100"
    )
    market_phase: str | None = Field(default=None, description="Current market phase")
    key_levels: dict[str, float] | None = Field(
        default=None, description="Key price levels (support/resistance)"
    )
    trade_plan: "TradePlan | None" = None


class ProviderStatus(BaseModel):
    """Provider health status."""

    name: str
    available: bool
    latency_ms: float | None = None
    error: str | None = None


class HealthResponse(BaseModel):
    """Response model for GET /health endpoint."""

    status: Literal["healthy", "degraded", "unhealthy"]
    uptime_seconds: float
    providers: dict[str, ProviderStatus]
    timestamp: str


class WebSocketMessage(BaseModel):
    """WebSocket message envelope."""

    type: Literal[
        "price", "candle", "signal", "error", "heartbeat", "connected", "pong", "alert_triggered"
    ]
    symbol: str | None = None
    timestamp: int | None = None
    payload: dict[str, Any] | None = None


class PriceUpdate(BaseModel):
    """Real-time price update."""

    type: Literal["price"] = "price"
    symbol: str
    ts: int = Field(..., description="Unix timestamp (milliseconds)")
    price: float


class CandleUpdate(BaseModel):
    """Real-time candle update."""

    type: Literal["candle"] = "candle"
    symbol: str
    interval: Interval
    candle: Candle


class SignalUpdate(BaseModel):
    """Real-time signal update."""

    type: Literal["signal"] = "signal"
    symbol: str
    payload: SignalResponse


class Signal(BaseModel):
    """Signal model for alert checking - includes all fields needed by alert service."""

    symbol: str
    recommendation: Recommendation
    strength: int = Field(..., ge=0, le=100)
    price: float | None = None
    patterns: dict[str, Any] | None = None
    structure: dict[str, Any] | None = None


# Import journal models for export
from .journal import (
    EmotionalState,
    ICTPatternType,
    JournalAnalyticsResponse,
    JournalAnnotationSnapshot,
    JournalCandleSnapshot,
    JournalImportResponse,
    JournalImportRow,
    JournalReviewMetrics,
    TradeChartSnapshot,
    TradeChecklistItem,
    TradeCloseRequest,
    TradeCreateRequest,
    TradeDirection,
    TradeEntry,
    TradeSignalSnapshot,
    TradeSignalSnapshotRequest,
    TradeStatistics,
    TradeStatus,
    TradeUpdateRequest,
    UserTierLimits,
)
