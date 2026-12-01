"""Pydantic schemas for market news and NLP sentiment scoring."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel

from app.db.models import SentimentLabel


class NewsArticleResponse(BaseModel):
    """Verified financial news headline scored by NLP sentiment analysis."""

    id: str
    symbol: Optional[str] = None
    headline: str
    source: str
    url: str
    published_at: datetime
    sentiment_label: SentimentLabel
    sentiment_score: float


class SentimentSummaryResponse(BaseModel):
    """Aggregated sentiment breakdown across retrieved articles."""

    query: str
    total_articles: int
    bullish_count: int
    neutral_count: int
    bearish_count: int
    average_score: float
    overall_bias: SentimentLabel
    articles: List[NewsArticleResponse]
