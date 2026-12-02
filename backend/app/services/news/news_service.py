"""Real financial news ingestion (RSS) and VADER NLP sentiment scoring."""

import email.utils
import ssl
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional

import httpx
import truststore
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

from app.db.models import ExchangeCode, NewsSentiment, SentimentLabel
from app.schemas.news import NewsArticleResponse, SentimentSummaryResponse
from app.services.market_data.catalog import to_provider_symbol

YAHOO_RSS_URL = "https://feeds.finance.yahoo.com/rss/2.0/headline"
GOOGLE_NEWS_RSS_URL = "https://news.google.com/rss/search"

FINANCE_LEXICON_BOOSTS = {
    "bullish": 2.2,
    "bearish": -2.2,
    "surge": 2.0,
    "surges": 2.0,
    "rally": 2.0,
    "rallies": 2.0,
    "outperform": 1.8,
    "upgrade": 1.8,
    "upgrades": 1.8,
    "beat": 1.5,
    "beats": 1.5,
    "record": 1.2,
    "profit": 1.4,
    "profits": 1.4,
    "plunge": -2.2,
    "plunges": -2.2,
    "slump": -2.0,
    "slumps": -2.0,
    "downgrade": -1.8,
    "downgrades": -1.8,
    "miss": -1.6,
    "misses": -1.6,
    "layoffs": -1.6,
    "lawsuit": -1.5,
    "bankruptcy": -3.0,
    "loss": -1.4,
    "losses": -1.4,
}


class NewsFeedUnavailableError(Exception):
    """Raised when live financial news feeds cannot be reached."""


def _build_analyzer() -> SentimentIntensityAnalyzer:
    analyzer = SentimentIntensityAnalyzer()
    analyzer.lexicon.update(FINANCE_LEXICON_BOOSTS)
    return analyzer


_ANALYZER = _build_analyzer()
_SSL_CTX = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)


def score_headline_sentiment(headline: str) -> tuple[SentimentLabel, float]:
    """Score headline polarity in [-1.0, 1.0] and classify BULLISH/NEUTRAL/BEARISH."""
    compound = float(_ANALYZER.polarity_scores(headline)["compound"])
    rounded = round(compound, 4)
    if rounded >= 0.15:
        return SentimentLabel.BULLISH, rounded
    if rounded <= -0.15:
        return SentimentLabel.BEARISH, rounded
    return SentimentLabel.NEUTRAL, rounded


def _parse_pubdate(raw_date: Optional[str]) -> datetime:
    if not raw_date:
        return datetime.now(timezone.utc)
    try:
        parsed = email.utils.parsedate_to_datetime(raw_date)
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except Exception:
        return datetime.now(timezone.utc)


def _parse_rss_items(xml_text: str, default_source: str) -> List[dict]:
    root = ET.fromstring(xml_text)
    items = []
    for node in root.findall(".//item"):
        title = (node.findtext("title") or "").strip()
        link = (node.findtext("link") or "").strip()
        if not title or not link:
            continue
        source_node = node.find("source")
        source_name = (
            source_node.text.strip()
            if source_node is not None and source_node.text
            else default_source
        )
        # Clean Google News trailing " - Source" suffix if source already extracted
        if " - " in title and default_source == "Google News":
            parts = title.rsplit(" - ", 1)
            if len(parts[1]) < 45:
                title = parts[0].strip()
                if source_name == default_source:
                    source_name = parts[1].strip()

        items.append(
            {
                "headline": title[:400],
                "url": link[:600],
                "source": source_name[:100],
                "published_at": _parse_pubdate(node.findtext("pubDate")),
            }
        )
    return items


async def fetch_market_news_sentiment(
    db: AsyncSession,
    symbol: Optional[str] = None,
    exchange: Optional[ExchangeCode] = None,
    query: Optional[str] = None,
    limit: int = 15,
) -> SentimentSummaryResponse:
    """Fetch real financial news headlines, score sentiment, and persist recent articles."""
    raw_items: List[dict] = []
    clean_symbol = symbol.strip().upper() if symbol else None
    effective_query = query.strip() if query else None

    async with httpx.AsyncClient(
        verify=_SSL_CTX,
        headers={"User-Agent": "Mozilla/5.0 STOCKVISION-AI/1.0"},
        timeout=10.0,
        follow_redirects=True,
    ) as client:
        # 1. Ticker-specific Yahoo Finance RSS when symbol is provided
        if clean_symbol and exchange is not None:
            provider_sym = to_provider_symbol(clean_symbol, exchange)
            try:
                r = await client.get(
                    YAHOO_RSS_URL,
                    params={"s": provider_sym, "region": "US", "lang": "en-US"},
                )
                if r.status_code == 200:
                    raw_items.extend(_parse_rss_items(r.text, "Yahoo Finance"))
            except Exception:
                pass

        # 2. Google News Finance RSS for broad coverage (especially Indian NSE/BSE & Forex)
        if clean_symbol and exchange == ExchangeCode.FOREX and len(clean_symbol) == 6:
            gn_query = effective_query or f"{clean_symbol[:3]}/{clean_symbol[3:]} forex exchange rate"
        else:
            gn_query = effective_query or (
                f"{clean_symbol} {exchange.value} stock"
                if clean_symbol and exchange
                else (clean_symbol or "Indian stock market OR Nifty 50 OR Wall Street stocks")
            )
        is_india = exchange in (ExchangeCode.NSE, ExchangeCode.BSE) or (
            not exchange and not effective_query
        )
        gn_params = (
            {"q": gn_query, "hl": "en-IN", "gl": "IN", "ceid": "IN:en"}
            if is_india
            else {"q": gn_query, "hl": "en-US", "gl": "US", "ceid": "US:en"}
        )
        try:
            r_gn = await client.get(GOOGLE_NEWS_RSS_URL, params=gn_params)
            if r_gn.status_code == 200:
                raw_items.extend(_parse_rss_items(r_gn.text, "Google News"))
        except Exception:
            pass

    if not raw_items:
        raise NewsFeedUnavailableError(
            "Unable to retrieve verified financial headlines from upstream RSS feeds."
        )

    # Deduplicate by headline & URL
    seen_urls: set[str] = set()
    seen_titles: set[str] = set()
    deduped: List[dict] = []
    for item in raw_items:
        key_url = item["url"]
        key_title = item["headline"].lower()
        if key_url in seen_urls or key_title in seen_titles:
            continue
        seen_urls.add(key_url)
        seen_titles.add(key_title)
        deduped.append(item)
        if len(deduped) >= limit:
            break

    deduped.sort(key=lambda x: x["published_at"], reverse=True)

    # Check existing URLs to avoid duplicate inserts
    existing_res = await db.execute(
        select(NewsSentiment.url).where(
            NewsSentiment.url.in_([i["url"] for i in deduped])
        )
    )
    existing_urls = {row[0] for row in existing_res.all()}

    articles: List[NewsArticleResponse] = []
    bullish_count = 0
    neutral_count = 0
    bearish_count = 0
    score_sum = 0.0

    for item in deduped:
        label, score = score_headline_sentiment(item["headline"])
        score_sum += score
        if label == SentimentLabel.BULLISH:
            bullish_count += 1
        elif label == SentimentLabel.BEARISH:
            bearish_count += 1
        else:
            neutral_count += 1

        article_id = str(uuid.uuid4())
        if item["url"] not in existing_urls:
            db.add(
                NewsSentiment(
                    id=article_id,
                    symbol=clean_symbol,
                    headline=item["headline"],
                    source=item["source"],
                    url=item["url"],
                    published_at=item["published_at"],
                    sentiment_label=label,
                    sentiment_score=Decimal(str(score)),
                )
            )
            existing_urls.add(item["url"])

        articles.append(
            NewsArticleResponse(
                id=article_id,
                symbol=clean_symbol,
                headline=item["headline"],
                source=item["source"],
                url=item["url"],
                published_at=item["published_at"],
                sentiment_label=label,
                sentiment_score=score,
            )
        )

    await db.commit()

    total = len(articles)
    avg_score = round(score_sum / total, 4) if total else 0.0
    if avg_score >= 0.10:
        overall_bias = SentimentLabel.BULLISH
    elif avg_score <= -0.10:
        overall_bias = SentimentLabel.BEARISH
    else:
        overall_bias = SentimentLabel.NEUTRAL

    display_query = clean_symbol or effective_query or "Global & Indian Market Headlines"

    return SentimentSummaryResponse(
        query=display_query,
        total_articles=total,
        bullish_count=bullish_count,
        neutral_count=neutral_count,
        bearish_count=bearish_count,
        average_score=avg_score,
        overall_bias=overall_bias,
        articles=articles,
    )
