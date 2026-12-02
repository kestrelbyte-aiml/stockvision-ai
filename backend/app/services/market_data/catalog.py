"""Indian, International equity, and Forex currency catalog, mapping, and hours."""

from datetime import datetime, time, timezone
from typing import List, Optional
from zoneinfo import ZoneInfo

from app.db.models import ExchangeCode
from app.schemas.markets import InstrumentSearchResult

IST_TZ = ZoneInfo("Asia/Kolkata")
US_EASTERN_TZ = ZoneInfo("America/New_York")

CURATED_INSTRUMENTS: List[dict] = [
    # Indian Market — NSE
    {"symbol": "RELIANCE", "exchange": ExchangeCode.NSE, "name": "Reliance Industries Ltd", "sector": "Energy & Telecom", "currency": "INR"},
    {"symbol": "TCS", "exchange": ExchangeCode.NSE, "name": "Tata Consultancy Services Ltd", "sector": "IT Services", "currency": "INR"},
    {"symbol": "HDFCBANK", "exchange": ExchangeCode.NSE, "name": "HDFC Bank Ltd", "sector": "Banking", "currency": "INR"},
    {"symbol": "INFY", "exchange": ExchangeCode.NSE, "name": "Infosys Ltd", "sector": "IT Services", "currency": "INR"},
    {"symbol": "ICICIBANK", "exchange": ExchangeCode.NSE, "name": "ICICI Bank Ltd", "sector": "Banking", "currency": "INR"},
    {"symbol": "SBIN", "exchange": ExchangeCode.NSE, "name": "State Bank of India", "sector": "Banking", "currency": "INR"},
    {"symbol": "BHARTIARTL", "exchange": ExchangeCode.NSE, "name": "Bharti Airtel Ltd", "sector": "Telecom", "currency": "INR"},
    {"symbol": "ITC", "exchange": ExchangeCode.NSE, "name": "ITC Ltd", "sector": "Consumer Goods", "currency": "INR"},
    {"symbol": "LT", "exchange": ExchangeCode.NSE, "name": "Larsen & Toubro Ltd", "sector": "Infrastructure", "currency": "INR"},
    {"symbol": "HINDUNILVR", "exchange": ExchangeCode.NSE, "name": "Hindustan Unilever Ltd", "sector": "FMCG", "currency": "INR"},
    {"symbol": "BAJFINANCE", "exchange": ExchangeCode.NSE, "name": "Bajaj Finance Ltd", "sector": "Financial Services", "currency": "INR"},
    {"symbol": "MARUTI", "exchange": ExchangeCode.NSE, "name": "Maruti Suzuki India Ltd", "sector": "Automobiles", "currency": "INR"},
    {"symbol": "SUNPHARMA", "exchange": ExchangeCode.NSE, "name": "Sun Pharmaceutical Industries Ltd", "sector": "Pharma", "currency": "INR"},
    {"symbol": "WIPRO", "exchange": ExchangeCode.NSE, "name": "Wipro Ltd", "sector": "IT Services", "currency": "INR"},
    {"symbol": "ADANIENT", "exchange": ExchangeCode.NSE, "name": "Adani Enterprises Ltd", "sector": "Conglomerate", "currency": "INR"},
    # Indian Market — BSE
    {"symbol": "RELIANCE", "exchange": ExchangeCode.BSE, "name": "Reliance Industries Ltd (BSE)", "sector": "Energy & Telecom", "currency": "INR"},
    {"symbol": "TCS", "exchange": ExchangeCode.BSE, "name": "Tata Consultancy Services Ltd (BSE)", "sector": "IT Services", "currency": "INR"},
    {"symbol": "HDFCBANK", "exchange": ExchangeCode.BSE, "name": "HDFC Bank Ltd (BSE)", "sector": "Banking", "currency": "INR"},
    # International — NASDAQ
    {"symbol": "AAPL", "exchange": ExchangeCode.NASDAQ, "name": "Apple Inc.", "sector": "Technology", "currency": "USD"},
    {"symbol": "MSFT", "exchange": ExchangeCode.NASDAQ, "name": "Microsoft Corporation", "sector": "Technology", "currency": "USD"},
    {"symbol": "NVDA", "exchange": ExchangeCode.NASDAQ, "name": "NVIDIA Corporation", "sector": "Semiconductors", "currency": "USD"},
    {"symbol": "GOOGL", "exchange": ExchangeCode.NASDAQ, "name": "Alphabet Inc.", "sector": "Communication Services", "currency": "USD"},
    {"symbol": "AMZN", "exchange": ExchangeCode.NASDAQ, "name": "Amazon.com, Inc.", "sector": "Consumer Cyclical", "currency": "USD"},
    {"symbol": "META", "exchange": ExchangeCode.NASDAQ, "name": "Meta Platforms, Inc.", "sector": "Communication Services", "currency": "USD"},
    {"symbol": "TSLA", "exchange": ExchangeCode.NASDAQ, "name": "Tesla, Inc.", "sector": "Automobiles", "currency": "USD"},
    {"symbol": "AMD", "exchange": ExchangeCode.NASDAQ, "name": "Advanced Micro Devices, Inc.", "sector": "Semiconductors", "currency": "USD"},
    {"symbol": "NFLX", "exchange": ExchangeCode.NASDAQ, "name": "Netflix, Inc.", "sector": "Entertainment", "currency": "USD"},
    # International — NYSE
    {"symbol": "JPM", "exchange": ExchangeCode.NYSE, "name": "JPMorgan Chase & Co.", "sector": "Financials", "currency": "USD"},
    {"symbol": "V", "exchange": ExchangeCode.NYSE, "name": "Visa Inc.", "sector": "Financials", "currency": "USD"},
    {"symbol": "WMT", "exchange": ExchangeCode.NYSE, "name": "Walmart Inc.", "sector": "Retail", "currency": "USD"},
    {"symbol": "KO", "exchange": ExchangeCode.NYSE, "name": "The Coca-Cola Company", "sector": "Consumer Staples", "currency": "USD"},
    {"symbol": "DIS", "exchange": ExchangeCode.NYSE, "name": "The Walt Disney Company", "sector": "Entertainment", "currency": "USD"},
    # Global & INR Forex Pairs — FOREX
    {"symbol": "USDINR", "exchange": ExchangeCode.FOREX, "name": "USD / INR (US Dollar to Indian Rupee)", "sector": "Forex INR", "currency": "INR"},
    {"symbol": "EURINR", "exchange": ExchangeCode.FOREX, "name": "EUR / INR (Euro to Indian Rupee)", "sector": "Forex INR", "currency": "INR"},
    {"symbol": "GBPINR", "exchange": ExchangeCode.FOREX, "name": "GBP / INR (British Pound to Indian Rupee)", "sector": "Forex INR", "currency": "INR"},
    {"symbol": "JPYINR", "exchange": ExchangeCode.FOREX, "name": "JPY / INR (Japanese Yen to Indian Rupee)", "sector": "Forex INR", "currency": "INR"},
    {"symbol": "EURUSD", "exchange": ExchangeCode.FOREX, "name": "EUR / USD (Euro to US Dollar)", "sector": "Major Forex", "currency": "USD"},
    {"symbol": "GBPUSD", "exchange": ExchangeCode.FOREX, "name": "GBP / USD (British Pound to US Dollar)", "sector": "Major Forex", "currency": "USD"},
    {"symbol": "USDJPY", "exchange": ExchangeCode.FOREX, "name": "USD / JPY (US Dollar to Japanese Yen)", "sector": "Major Forex", "currency": "JPY"},
    {"symbol": "AUDUSD", "exchange": ExchangeCode.FOREX, "name": "AUD / USD (Australian Dollar to US Dollar)", "sector": "Major Forex", "currency": "USD"},
    {"symbol": "USDCAD", "exchange": ExchangeCode.FOREX, "name": "USD / CAD (US Dollar to Canadian Dollar)", "sector": "Major Forex", "currency": "CAD"},
    {"symbol": "USDCHF", "exchange": ExchangeCode.FOREX, "name": "USD / CHF (US Dollar to Swiss Franc)", "sector": "Major Forex", "currency": "CHF"},
]


def clean_canonical_symbol(symbol: str, exchange: Optional[ExchangeCode] = None) -> str:
    """Normalize user-entered equity or forex ticker into canonical uppercase symbol."""
    raw = symbol.strip().upper()
    if exchange == ExchangeCode.FOREX or raw.endswith("=X") or "/" in raw:
        return raw.replace("/", "").replace("-", "").removesuffix("=X")
    return raw.removesuffix(".NS").removesuffix(".BO")


def to_provider_symbol(symbol: str, exchange: ExchangeCode) -> str:
    """Convert canonical ticker + exchange into Yahoo Finance ticker syntax."""
    clean = clean_canonical_symbol(symbol, exchange)
    if exchange == ExchangeCode.NSE:
        return f"{clean}.NS"
    if exchange == ExchangeCode.BSE:
        return f"{clean}.BO"
    if exchange == ExchangeCode.FOREX:
        return f"{clean}=X"
    return clean


def infer_currency(exchange: ExchangeCode, symbol: str = "") -> str:
    """Return native quote/settlement currency for the exchange or Forex pair."""
    if exchange in (ExchangeCode.NSE, ExchangeCode.BSE):
        return "INR"
    if exchange == ExchangeCode.FOREX:
        clean = clean_canonical_symbol(symbol, ExchangeCode.FOREX)
        if len(clean) == 6 and clean.isalpha():
            return clean[3:]
        return "USD"
    return "USD"


def infer_region(exchange: ExchangeCode) -> str:
    """Return market region label."""
    if exchange in (ExchangeCode.NSE, ExchangeCode.BSE):
        return "INDIA"
    if exchange == ExchangeCode.FOREX:
        return "FOREX"
    return "INTERNATIONAL"


def get_market_status(
    exchange: ExchangeCode, now_utc: Optional[datetime] = None
) -> str:
    """Compute exchange session status (OPEN, PRE_MARKET, or CLOSED) in local exchange time."""
    current_utc = now_utc or datetime.now(timezone.utc)
    if exchange == ExchangeCode.FOREX:
        # Global Forex trades 24/5: Sun 22:00 UTC through Fri 22:00 UTC
        wd = current_utc.weekday()
        t_utc = current_utc.time()
        if wd == 5:
            return "CLOSED"
        if wd == 6 and t_utc < time(22, 0):
            return "CLOSED"
        if wd == 4 and t_utc >= time(22, 0):
            return "CLOSED"
        return "OPEN"

    if exchange in (ExchangeCode.NSE, ExchangeCode.BSE):
        local = current_utc.astimezone(IST_TZ)
        if local.weekday() >= 5:
            return "CLOSED"
        t = local.time()
        if time(9, 0) <= t < time(9, 15):
            return "PRE_MARKET"
        if time(9, 15) <= t <= time(15, 30):
            return "OPEN"
        return "CLOSED"

    local = current_utc.astimezone(US_EASTERN_TZ)
    if local.weekday() >= 5:
        return "CLOSED"
    t = local.time()
    if time(4, 0) <= t < time(9, 30):
        return "PRE_MARKET"
    if time(9, 30) <= t <= time(16, 0):
        return "OPEN"
    return "CLOSED"


def lookup_instrument_meta(symbol: str, exchange: ExchangeCode) -> InstrumentSearchResult:
    """Return catalog metadata for a ticker or construct a clean canonical entry."""
    clean = clean_canonical_symbol(symbol, exchange)
    for item in CURATED_INSTRUMENTS:
        if item["symbol"] == clean and item["exchange"] == exchange:
            return InstrumentSearchResult(
                symbol=clean,
                exchange=exchange,
                provider_symbol=to_provider_symbol(clean, exchange),
                name=item["name"],
                sector=item["sector"],
                currency=item["currency"],
                market_region=infer_region(exchange),
            )
    display_name = (
        f"{clean[:3]} / {clean[3:]} (Forex)"
        if exchange == ExchangeCode.FOREX and len(clean) == 6
        else f"{clean} ({exchange.value})"
    )
    return InstrumentSearchResult(
        symbol=clean,
        exchange=exchange,
        provider_symbol=to_provider_symbol(clean, exchange),
        name=display_name,
        sector="Forex" if exchange == ExchangeCode.FOREX else None,
        currency=infer_currency(exchange, clean),
        market_region=infer_region(exchange),
    )


def search_instruments(
    query: str = "", exchange: Optional[ExchangeCode] = None
) -> List[InstrumentSearchResult]:
    """Search Indian, International, and Forex instruments by symbol or name."""
    q = query.strip().upper()
    q_clean = q.replace("/", "").replace("-", "")
    results: List[InstrumentSearchResult] = []
    for item in CURATED_INSTRUMENTS:
        if exchange and item["exchange"] != exchange:
            continue
        if (
            q
            and q_clean not in item["symbol"]
            and q not in item["name"].upper()
        ):
            continue
        results.append(
            InstrumentSearchResult(
                symbol=item["symbol"],
                exchange=item["exchange"],
                provider_symbol=to_provider_symbol(item["symbol"], item["exchange"]),
                name=item["name"],
                sector=item["sector"],
                currency=item["currency"],
                market_region=infer_region(item["exchange"]),
            )
        )

    # Allow querying any custom symbol directly on a chosen exchange
    if q and exchange is not None:
        clean_q = clean_canonical_symbol(q, exchange)
        if clean_q.isalnum() and not any(
            r.symbol == clean_q and r.exchange == exchange for r in results
        ):
            results.append(lookup_instrument_meta(clean_q, exchange))

    return results[:30]
