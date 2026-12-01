"""Indian and International equity catalog, ticker mapping, and market hours."""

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
]


def to_provider_symbol(symbol: str, exchange: ExchangeCode) -> str:
    """Convert canonical ticker + exchange into Yahoo Finance ticker syntax."""
    clean = symbol.strip().upper().removesuffix(".NS").removesuffix(".BO")
    if exchange == ExchangeCode.NSE:
        return f"{clean}.NS"
    if exchange == ExchangeCode.BSE:
        return f"{clean}.BO"
    return clean


def infer_currency(exchange: ExchangeCode) -> str:
    """Return native settlement currency for the exchange."""
    return "INR" if exchange in (ExchangeCode.NSE, ExchangeCode.BSE) else "USD"


def infer_region(exchange: ExchangeCode) -> str:
    """Return market region label."""
    return "INDIA" if exchange in (ExchangeCode.NSE, ExchangeCode.BSE) else "INTERNATIONAL"


def get_market_status(
    exchange: ExchangeCode, now_utc: Optional[datetime] = None
) -> str:
    """Compute exchange session status (OPEN, PRE_MARKET, or CLOSED) in local exchange time."""
    current_utc = now_utc or datetime.now(timezone.utc)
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
    clean = symbol.strip().upper().removesuffix(".NS").removesuffix(".BO")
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
    return InstrumentSearchResult(
        symbol=clean,
        exchange=exchange,
        provider_symbol=to_provider_symbol(clean, exchange),
        name=f"{clean} ({exchange.value})",
        sector=None,
        currency=infer_currency(exchange),
        market_region=infer_region(exchange),
    )


def search_instruments(
    query: str = "", exchange: Optional[ExchangeCode] = None
) -> List[InstrumentSearchResult]:
    """Search Indian and International instruments by symbol or company name."""
    q = query.strip().upper()
    results: List[InstrumentSearchResult] = []
    for item in CURATED_INSTRUMENTS:
        if exchange and item["exchange"] != exchange:
            continue
        if q and q not in item["symbol"] and q not in item["name"].upper():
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
        clean_q = q.removesuffix(".NS").removesuffix(".BO")
        if clean_q.isalnum() and not any(
            r.symbol == clean_q and r.exchange == exchange for r in results
        ):
            results.append(lookup_instrument_meta(clean_q, exchange))

    return results[:25]
