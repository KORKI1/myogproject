"""
Polymarket Trading Bot — NON-FUNCTIONAL / TEST STUB
All API calls, wallet interactions, and trade execution are placeholder stubs.
"""

import os
import time
import json
import random
import hashlib
import logging
import asyncio
import hmac
from datetime import datetime, timedelta
from typing import Optional, Any
from dataclasses import dataclass, field
from enum import Enum
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("polymarket_bot.log"),
    ],
)
logger = logging.getLogger("polymarket_bot")


# ─── Constants ────────────────────────────────────────────────────────────────

POLYMARKET_API_BASE = "https://clob.polymarket.com"
POLYMARKET_GAMMA_API = "https://gamma-api.polymarket.com"
POLYMARKET_WS_URL = "wss://ws-subscriptions-clob.polymarket.com/ws/market"

CHAIN_ID = 137  # Polygon mainnet
USDC_ADDRESS = "0x2791Bca1f2de4661ED88A30C99A7a9449Aa84174"
CTF_EXCHANGE_ADDRESS = "0x4bFb41d5B3570DeFd03C39a9A4D8dE6Bd8B8982E"
NEG_RISK_EXCHANGE_ADDRESS = "0xC5d563A36AE78145C45a50134d48A1215220f80a"

DEFAULT_SLIPPAGE = 0.02          # 2%
MIN_ORDER_SIZE_USDC = 5.0
MAX_ORDER_SIZE_USDC = 500.0
ORDER_BOOK_DEPTH = 10
POLL_INTERVAL_SEC = 15
MAX_OPEN_POSITIONS = 8
TARGET_KELLY_FRACTION = 0.25


# ─── Enums ────────────────────────────────────────────────────────────────────

class Side(Enum):
    BUY = "BUY"
    SELL = "SELL"


class OrderType(Enum):
    MARKET = "MARKET"
    LIMIT = "LIMIT"
    FOK = "FOK"     # Fill-Or-Kill
    GTD = "GTD"     # Good-Till-Date


class MarketStatus(Enum):
    ACTIVE = "active"
    CLOSED = "closed"
    RESOLVED = "resolved"
    PAUSED = "paused"


class StrategyMode(Enum):
    MOMENTUM = "momentum"
    MEAN_REVERT = "mean_revert"
    ARBITRAGE = "arbitrage"
    MARKET_MAKE = "market_make"


# ─── Data Classes ─────────────────────────────────────────────────────────────

@dataclass
class Credentials:
    private_key: str
    api_key: str = ""
    api_secret: str = ""
    api_passphrase: str = ""
    wallet_address: str = ""

    def __post_init__(self):
        if not self.private_key.startswith("0x"):
            self.private_key = "0x" + self.private_key


@dataclass
class Token:
    token_id: str
    outcome: str
    price: float = 0.0
    winner: bool = False


@dataclass
class Market:
    condition_id: str
    question: str
    description: str
    tokens: list[Token] = field(default_factory=list)
    status: MarketStatus = MarketStatus.ACTIVE
    volume_24h: float = 0.0
    liquidity: float = 0.0
    end_date: Optional[datetime] = None
    category: str = ""
    tags: list[str] = field(default_factory=list)

    @property
    def yes_price(self) -> float:
        for t in self.tokens:
            if t.outcome.upper() == "YES":
                return t.price
        return 0.5

    @property
    def no_price(self) -> float:
        return round(1.0 - self.yes_price, 4)

    @property
    def spread(self) -> float:
        return round(abs(self.yes_price - self.no_price), 4)


@dataclass
class OrderBookLevel:
    price: float
    size: float


@dataclass
class OrderBook:
    token_id: str
    bids: list[OrderBookLevel] = field(default_factory=list)
    asks: list[OrderBookLevel] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.utcnow)

    @property
    def best_bid(self) -> Optional[float]:
        return self.bids[0].price if self.bids else None

    @property
    def best_ask(self) -> Optional[float]:
        return self.asks[0].price if self.asks else None

    @property
    def mid_price(self) -> Optional[float]:
        if self.best_bid and self.best_ask:
            return round((self.best_bid + self.best_ask) / 2, 4)
        return None


@dataclass
class Order:
    order_id: str
    token_id: str
    side: Side
    order_type: OrderType
    price: float
    size: float
    filled: float = 0.0
    status: str = "OPEN"
    created_at: datetime = field(default_factory=datetime.utcnow)

    @property
    def remaining(self) -> float:
        return round(self.size - self.filled, 6)

    @property
    def is_complete(self) -> bool:
        return self.filled >= self.size


@dataclass
class Position:
    token_id: str
    outcome: str
    condition_id: str
    size: float
    avg_entry_price: float
    current_price: float = 0.0

    @property
    def pnl(self) -> float:
        return round((self.current_price - self.avg_entry_price) * self.size, 4)

    @property
    def pnl_pct(self) -> float:
        if self.avg_entry_price == 0:
            return 0.0
        return round((self.current_price - self.avg_entry_price) / self.avg_entry_price * 100, 2)


@dataclass
class TradeSignal:
    condition_id: str
    token_id: str
    side: Side
    confidence: float       # 0.0 – 1.0
    target_price: float
    size_usdc: float
    strategy: StrategyMode
    reason: str = ""


# ─── Wallet / Auth helpers (stubs) ────────────────────────────────────────────

class WalletManager:
    def __init__(self, creds: Credentials):
        self.creds = creds
        self._nonce = int(time.time() * 1000)
        logger.info("WalletManager initialised (STUB — no real signing)")

    def _next_nonce(self) -> int:
        self._nonce += 1
        return self._nonce

    def sign_message(self, message: str) -> str:
        """Stub: returns a deterministic fake signature."""
        raw = f"{self.creds.private_key}:{message}"
        return "0x" + hmac.new(
            self.creds.private_key.encode(),
            message.encode(),
            hashlib.sha256,
        ).hexdigest() + "00" * 32

    def sign_order(self, order_params: dict) -> dict:
        """Stub: attaches a fake EIP-712 signature."""
        payload = json.dumps(order_params, sort_keys=True)
        order_params["signature"] = self.sign_message(payload)
        order_params["nonce"] = self._next_nonce()
        return order_params

    def get_usdc_balance(self) -> float:
        """Stub: always returns a fixed test balance."""
        logger.debug("get_usdc_balance called (STUB)")
        return 1000.0

    def get_token_balance(self, token_id: str) -> float:
        logger.debug("get_token_balance called (STUB) token=%s", token_id)
        return 0.0

    def approve_usdc(self, spender: str, amount: float) -> str:
        logger.info("approve_usdc STUB spender=%s amount=%.2f", spender, amount)
        return "0x" + "ab" * 32  # fake tx hash


# ─── API Client (stub) ────────────────────────────────────────────────────────

class PolymarketAPIClient:
    def __init__(self, creds: Credentials):
        self.creds = creds
        self.base = POLYMARKET_API_BASE
        self.gamma = POLYMARKET_GAMMA_API
        logger.info("PolymarketAPIClient initialised (STUB — no real HTTP)")

    def _headers(self) -> dict:
        ts = str(int(time.time()))
        sig = hmac.new(
            self.creds.api_secret.encode(),
            ts.encode(),
            hashlib.sha256,
        ).hexdigest()
        return {
            "POLY_ADDRESS": self.creds.wallet_address,
            "POLY_SIGNATURE": sig,
            "POLY_TIMESTAMP": ts,
            "POLY-API-KEY": self.creds.api_key,
            "Content-Type": "application/json",
        }

    # ── Market data ──

    def get_markets(self, limit: int = 50, offset: int = 0) -> list[Market]:
        logger.debug("get_markets STUB limit=%d offset=%d", limit, offset)
        markets = []
        categories = ["Politics", "Sports", "Crypto", "Finance", "Science"]
        for i in range(min(limit, 5)):
            yes_price = round(random.uniform(0.15, 0.85), 3)
            m = Market(
                condition_id=hashlib.md5(f"market_{i}_{time.time()}".encode()).hexdigest(),
                question=f"[STUB] Will event {i+1} occur by end of 2026?",
                description="Stub market — no real data.",
                tokens=[
                    Token(token_id=f"yes_token_{i}", outcome="YES", price=yes_price),
                    Token(token_id=f"no_token_{i}", outcome="NO", price=round(1 - yes_price, 3)),
                ],
                volume_24h=random.uniform(1000, 200000),
                liquidity=random.uniform(5000, 500000),
                end_date=datetime.utcnow() + timedelta(days=random.randint(10, 180)),
                category=random.choice(categories),
            )
            markets.append(m)
        return markets

    def get_market(self, condition_id: str) -> Optional[Market]:
        logger.debug("get_market STUB condition_id=%s", condition_id)
        return None

    def get_order_book(self, token_id: str) -> OrderBook:
        logger.debug("get_order_book STUB token_id=%s", token_id)
        mid = random.uniform(0.2, 0.8)
        bids = [OrderBookLevel(price=round(mid - 0.01 * (i + 1), 4),
                               size=round(random.uniform(10, 300), 2))
                for i in range(ORDER_BOOK_DEPTH)]
        asks = [OrderBookLevel(price=round(mid + 0.01 * (i + 1), 4),
                               size=round(random.uniform(10, 300), 2))
                for i in range(ORDER_BOOK_DEPTH)]
        return OrderBook(token_id=token_id, bids=bids, asks=asks)

    def get_price_history(self, token_id: str, resolution: str = "1h",
                          periods: int = 48) -> list[dict]:
        logger.debug("get_price_history STUB token_id=%s", token_id)
        price = random.uniform(0.2, 0.8)
        history = []
        ts = datetime.utcnow() - timedelta(hours=periods)
        for _ in range(periods):
            price += random.gauss(0, 0.01)
            price = max(0.01, min(0.99, price))
            history.append({"t": ts.isoformat(), "p": round(price, 4)})
            ts += timedelta(hours=1)
        return history

    # ── Order management ──

    def place_order(self, signed_order: dict) -> dict:
        logger.info("place_order STUB — not sending to chain: %s", signed_order)
        return {
            "success": False,
            "error": "STUB_MODE — order not submitted",
            "order_id": None,
        }

    def cancel_order(self, order_id: str) -> bool:
        logger.info("cancel_order STUB order_id=%s", order_id)
        return False

    def cancel_all_orders(self) -> int:
        logger.info("cancel_all_orders STUB")
        return 0

    def get_open_orders(self) -> list[Order]:
        logger.debug("get_open_orders STUB")
        return []

    def get_order(self, order_id: str) -> Optional[Order]:
        logger.debug("get_order STUB order_id=%s", order_id)
        return None

    # ── Portfolio ──

    def get_positions(self) -> list[Position]:
        logger.debug("get_positions STUB")
        return []

    def get_trade_history(self, limit: int = 100) -> list[dict]:
        logger.debug("get_trade_history STUB limit=%d", limit)
        return []


# ─── Strategy Engine ──────────────────────────────────────────────────────────

class StrategyEngine:
    def __init__(self, mode: StrategyMode = StrategyMode.MOMENTUM):
        self.mode = mode
        logger.info("StrategyEngine mode=%s", mode.value)

    # ── Indicators ──

    def _ema(self, prices: list[float], span: int) -> list[float]:
        if not prices:
            return []
        alpha = 2 / (span + 1)
        emas = [prices[0]]
        for p in prices[1:]:
            emas.append(alpha * p + (1 - alpha) * emas[-1])
        return emas

    def _rsi(self, prices: list[float], period: int = 14) -> float:
        if len(prices) < period + 1:
            return 50.0
        deltas = [prices[i] - prices[i - 1] for i in range(1, len(prices))]
        gains = [d for d in deltas[-period:] if d > 0]
        losses = [-d for d in deltas[-period:] if d < 0]
        avg_gain = sum(gains) / period if gains else 0
        avg_loss = sum(losses) / period if losses else 1e-9
        rs = avg_gain / avg_loss
        return round(100 - 100 / (1 + rs), 2)

    def _bollinger_bands(self, prices: list[float],
                         period: int = 20, std_mult: float = 2.0):
        if len(prices) < period:
            mid = prices[-1] if prices else 0.5
            return mid, mid + 0.05, mid - 0.05
        window = prices[-period:]
        mid = sum(window) / period
        variance = sum((p - mid) ** 2 for p in window) / period
        std = variance ** 0.5
        return round(mid, 4), round(mid + std_mult * std, 4), round(mid - std_mult * std, 4)

    def _kelly_size(self, prob: float, odds: float,
                    bankroll: float) -> float:
        """Full Kelly fraction, capped at TARGET_KELLY_FRACTION."""
        if odds <= 0 or prob <= 0 or prob >= 1:
            return 0.0
        q = 1 - prob
        kelly = (prob * odds - q) / odds
        kelly = max(0.0, min(kelly, TARGET_KELLY_FRACTION))
        return round(kelly * bankroll, 2)

    # ── Signal generators ──

    def momentum_signal(self, market: Market,
                        history: list[dict],
                        book: OrderBook,
                        bankroll: float) -> Optional[TradeSignal]:
        prices = [h["p"] for h in history]
        if len(prices) < 20:
            return None
        ema_fast = self._ema(prices, 8)
        ema_slow = self._ema(prices, 21)
        rsi = self._rsi(prices)
        current = prices[-1]

        if ema_fast[-1] > ema_slow[-1] and rsi < 65:
            side = Side.BUY
            confidence = min(0.9, (ema_fast[-1] - ema_slow[-1]) / ema_slow[-1] * 50)
        elif ema_fast[-1] < ema_slow[-1] and rsi > 35:
            side = Side.SELL
            confidence = min(0.9, (ema_slow[-1] - ema_fast[-1]) / ema_slow[-1] * 50)
        else:
            return None

        token = market.tokens[0] if side == Side.BUY else market.tokens[1]
        target = book.best_ask if side == Side.BUY else book.best_bid
        if target is None:
            return None

        size = self._kelly_size(confidence, 1 / target, bankroll)
        size = max(MIN_ORDER_SIZE_USDC, min(size, MAX_ORDER_SIZE_USDC))

        return TradeSignal(
            condition_id=market.condition_id,
            token_id=token.token_id,
            side=side,
            confidence=round(confidence, 3),
            target_price=target,
            size_usdc=size,
            strategy=StrategyMode.MOMENTUM,
            reason=f"EMA crossover RSI={rsi}",
        )

    def mean_revert_signal(self, market: Market,
                           history: list[dict],
                           book: OrderBook,
                           bankroll: float) -> Optional[TradeSignal]:
        prices = [h["p"] for h in history]
        mid_bb, upper_bb, lower_bb = self._bollinger_bands(prices)
        current = prices[-1] if prices else 0.5

        if current < lower_bb:
            side = Side.BUY
            confidence = min(0.85, (lower_bb - current) / lower_bb * 10)
        elif current > upper_bb:
            side = Side.SELL
            confidence = min(0.85, (current - upper_bb) / upper_bb * 10)
        else:
            return None

        token = market.tokens[0] if side == Side.BUY else market.tokens[1]
        target = book.best_ask if side == Side.BUY else book.best_bid
        if target is None:
            return None

        size = self._kelly_size(confidence, 1 / max(target, 0.01), bankroll)
        size = max(MIN_ORDER_SIZE_USDC, min(size, MAX_ORDER_SIZE_USDC))

        return TradeSignal(
            condition_id=market.condition_id,
            token_id=token.token_id,
            side=side,
            confidence=round(confidence, 3),
            target_price=target,
            size_usdc=size,
            strategy=StrategyMode.MEAN_REVERT,
            reason=f"BB reversion lower={lower_bb} upper={upper_bb}",
        )

    def generate_signal(self, market: Market,
                        history: list[dict],
                        book: OrderBook,
                        bankroll: float) -> Optional[TradeSignal]:
        if self.mode == StrategyMode.MOMENTUM:
            return self.momentum_signal(market, history, book, bankroll)
        elif self.mode == StrategyMode.MEAN_REVERT:
            return self.mean_revert_signal(market, history, book, bankroll)
        logger.warning("Strategy mode %s not implemented", self.mode)
        return None


# ─── Order Builder ────────────────────────────────────────────────────────────

class OrderBuilder:
    def __init__(self, wallet: WalletManager):
        self.wallet = wallet

    def build_limit_order(self, signal: TradeSignal) -> dict:
        params = {
            "tokenId": signal.token_id,
            "side": signal.side.value,
            "type": OrderType.LIMIT.value,
            "price": signal.target_price,
            "size": round(signal.size_usdc / signal.target_price, 4),
            "feeRateBps": "0",
            "nonce": int(time.time() * 1000),
            "expiration": int((datetime.utcnow() + timedelta(hours=1)).timestamp()),
            "maker": self.wallet.creds.wallet_address,
            "taker": "0x0000000000000000000000000000000000000000",
        }
        return self.wallet.sign_order(params)

    def build_market_order(self, signal: TradeSignal,
                           slippage: float = DEFAULT_SLIPPAGE) -> dict:
        worst_price = (
            round(signal.target_price * (1 + slippage), 4)
            if signal.side == Side.BUY
            else round(signal.target_price * (1 - slippage), 4)
        )
        params = {
            "tokenId": signal.token_id,
            "side": signal.side.value,
            "type": OrderType.MARKET.value,
            "worstPrice": worst_price,
            "size": round(signal.size_usdc / signal.target_price, 4),
            "feeRateBps": "0",
            "nonce": int(time.time() * 1000),
            "maker": self.wallet.creds.wallet_address,
        }
        return self.wallet.sign_order(params)


# ─── Risk Manager ─────────────────────────────────────────────────────────────

class RiskManager:
    def __init__(self, max_positions: int = MAX_OPEN_POSITIONS,
                 max_drawdown_pct: float = 15.0):
        self.max_positions = max_positions
        self.max_drawdown_pct = max_drawdown_pct
        self._peak_balance: Optional[float] = None
        logger.info("RiskManager initialised max_pos=%d max_dd=%.1f%%",
                    max_positions, max_drawdown_pct)

    def check_signal(self, signal: TradeSignal,
                     positions: list[Position],
                     balance: float) -> tuple[bool, str]:
        if signal.confidence < 0.3:
            return False, f"confidence {signal.confidence:.2f} below threshold 0.30"

        if signal.size_usdc > balance * 0.20:
            return False, "order size exceeds 20% of balance"

        if signal.size_usdc < MIN_ORDER_SIZE_USDC:
            return False, f"order size {signal.size_usdc:.2f} below minimum {MIN_ORDER_SIZE_USDC}"

        open_ids = {p.condition_id for p in positions}
        if (signal.condition_id not in open_ids
                and len(open_ids) >= self.max_positions):
            return False, "max open positions reached"

        if self._peak_balance is None:
            self._peak_balance = balance
        else:
            self._peak_balance = max(self._peak_balance, balance)
            drawdown = (self._peak_balance - balance) / self._peak_balance * 100
            if drawdown > self.max_drawdown_pct:
                return False, f"drawdown {drawdown:.1f}% exceeds limit {self.max_drawdown_pct:.1f}%"

        return True, "ok"

    def size_position(self, signal: TradeSignal, balance: float) -> float:
        return min(signal.size_usdc, balance * 0.10)


# ─── Portfolio Tracker ────────────────────────────────────────────────────────

class PortfolioTracker:
    def __init__(self):
        self.positions: list[Position] = []
        self.closed_trades: list[dict] = []
        self.total_pnl: float = 0.0

    def update_positions(self, api_positions: list[Position],
                         prices: dict[str, float]):
        self.positions = api_positions
        for pos in self.positions:
            if pos.token_id in prices:
                pos.current_price = prices[pos.token_id]

    def record_trade(self, signal: TradeSignal, filled_price: float,
                     filled_size: float, order_id: str):
        self.closed_trades.append({
            "order_id": order_id,
            "condition_id": signal.condition_id,
            "token_id": signal.token_id,
            "side": signal.side.value,
            "strategy": signal.strategy.value,
            "target_price": signal.target_price,
            "filled_price": filled_price,
            "filled_size": filled_size,
            "slippage": round(abs(filled_price - signal.target_price), 4),
            "timestamp": datetime.utcnow().isoformat(),
        })

    def summary(self) -> dict:
        total_pos_pnl = sum(p.pnl for p in self.positions)
        return {
            "open_positions": len(self.positions),
            "unrealised_pnl": round(total_pos_pnl, 2),
            "realised_pnl": round(self.total_pnl, 2),
            "total_trades": len(self.closed_trades),
        }


# ─── Market Scanner ───────────────────────────────────────────────────────────

class MarketScanner:
    def __init__(self, api: PolymarketAPIClient):
        self.api = api
        self._cache: dict[str, Market] = {}
        self._cache_ts: Optional[datetime] = None
        self._cache_ttl = timedelta(minutes=5)

    def _is_cache_fresh(self) -> bool:
        if self._cache_ts is None:
            return False
        return datetime.utcnow() - self._cache_ts < self._cache_ttl

    def scan(self, min_liquidity: float = 10_000,
             min_volume: float = 5_000) -> list[Market]:
        if not self._is_cache_fresh():
            raw = self.api.get_markets(limit=100)
            self._cache = {m.condition_id: m for m in raw}
            self._cache_ts = datetime.utcnow()

        filtered = [
            m for m in self._cache.values()
            if m.status == MarketStatus.ACTIVE
            and m.liquidity >= min_liquidity
            and m.volume_24h >= min_volume
            and m.end_date is not None
            and m.end_date > datetime.utcnow() + timedelta(hours=12)
        ]
        filtered.sort(key=lambda m: m.volume_24h, reverse=True)
        logger.info("Scanner found %d qualifying markets", len(filtered))
        return filtered


# ─── Bot Core ─────────────────────────────────────────────────────────────────

class PolymarketBot:
    def __init__(self,
                 creds: Credentials,
                 strategy_mode: StrategyMode = StrategyMode.MOMENTUM,
                 dry_run: bool = True):
        self.dry_run = dry_run
        self.running = False

        self.wallet = WalletManager(creds)
        self.api = PolymarketAPIClient(creds)
        self.strategy = StrategyEngine(strategy_mode)
        self.order_builder = OrderBuilder(self.wallet)
        self.risk = RiskManager()
        self.portfolio = PortfolioTracker()
        self.scanner = MarketScanner(self.api)

        logger.info(
            "PolymarketBot initialised dry_run=%s strategy=%s",
            dry_run, strategy_mode.value,
        )

    # ── Helpers ──

    def _current_prices(self, markets: list[Market]) -> dict[str, float]:
        prices: dict[str, float] = {}
        for m in markets:
            for t in m.tokens:
                prices[t.token_id] = t.price
        return prices

    def _execute_signal(self, signal: TradeSignal) -> bool:
        order = self.order_builder.build_limit_order(signal)
        if self.dry_run:
            logger.info(
                "[DRY-RUN] Would place %s %s @ %.4f size=%.2f USDC",
                signal.side.value, signal.token_id,
                signal.target_price, signal.size_usdc,
            )
            return True

        result = self.api.place_order(order)
        if result.get("success"):
            logger.info("Order placed order_id=%s", result["order_id"])
            self.portfolio.record_trade(
                signal,
                filled_price=signal.target_price,
                filled_size=signal.size_usdc,
                order_id=result["order_id"],
            )
            return True
        else:
            logger.warning("Order rejected: %s", result.get("error", "unknown"))
            return False

    # ── Main loop ──

    def _iteration(self):
        balance = self.wallet.get_usdc_balance()
        positions = self.api.get_positions()
        prices = {}

        markets = self.scanner.scan()
        if not markets:
            logger.info("No qualifying markets found this iteration.")
            return

        prices = self._current_prices(markets)
        self.portfolio.update_positions(positions, prices)

        signals_generated = 0
        signals_executed = 0

        for market in markets[:20]:  # cap per-iteration cost
            if not market.tokens:
                continue
            book = self.api.get_order_book(market.tokens[0].token_id)
            history = self.api.get_price_history(market.tokens[0].token_id)

            signal = self.strategy.generate_signal(market, history, book, balance)
            if signal is None:
                continue

            signals_generated += 1
            ok, reason = self.risk.check_signal(signal, positions, balance)
            if not ok:
                logger.debug("Signal rejected by risk: %s", reason)
                continue

            signal.size_usdc = self.risk.size_position(signal, balance)
            if self._execute_signal(signal):
                signals_executed += 1

        summary = self.portfolio.summary()
        logger.info(
            "Iteration done | balance=%.2f signals=%d executed=%d | %s",
            balance, signals_generated, signals_executed, summary,
        )

    def start(self):
        self.running = True
        logger.info("Bot started (dry_run=%s)", self.dry_run)
        try:
            while self.running:
                try:
                    self._iteration()
                except Exception as exc:
                    logger.error("Iteration error: %s", exc, exc_info=True)
                logger.info("Sleeping %ds before next iteration.", POLL_INTERVAL_SEC)
                time.sleep(POLL_INTERVAL_SEC)
        except KeyboardInterrupt:
            logger.info("Shutting down — KeyboardInterrupt.")
        finally:
            self.stop()

    def stop(self):
        self.running = False
        cancelled = self.api.cancel_all_orders()
        logger.info("Bot stopped. Cancelled %d open orders.", cancelled)
        logger.info("Final portfolio: %s", self.portfolio.summary())


# ─── CLI entrypoint ───────────────────────────────────────────────────────────

def _load_credentials() -> Credentials:
    private_key = os.getenv("WALLET_PRIVATE_KEY", "")
    if not private_key:
        raise EnvironmentError("WALLET_PRIVATE_KEY is not set in environment / .env file")
    return Credentials(
        private_key=private_key,
        api_key=os.getenv("POLY_API_KEY", ""),
        api_secret=os.getenv("POLY_API_SECRET", ""),
        api_passphrase=os.getenv("POLY_API_PASSPHRASE", ""),
        wallet_address=os.getenv("WALLET_ADDRESS", ""),
    )


def main():
    creds = _load_credentials()

    strategy_name = os.getenv("STRATEGY", "momentum").lower()
    strategy_map = {
        "momentum":    StrategyMode.MOMENTUM,
        "mean_revert": StrategyMode.MEAN_REVERT,
        "arbitrage":   StrategyMode.ARBITRAGE,
        "market_make": StrategyMode.MARKET_MAKE,
    }
    strategy_mode = strategy_map.get(strategy_name, StrategyMode.MOMENTUM)

    dry_run = os.getenv("DRY_RUN", "true").lower() != "false"

    logger.info("=" * 60)
    logger.info("  Polymarket Bot — TEST STUB")
    logger.info("  Strategy : %s", strategy_mode.value)
    logger.info("  Dry run  : %s", dry_run)
    logger.info("=" * 60)

    bot = PolymarketBot(creds, strategy_mode=strategy_mode, dry_run=dry_run)
    bot.start()


if __name__ == "__main__":
    main()
