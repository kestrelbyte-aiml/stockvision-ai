"""Market news and NLP sentiment analysis endpoint."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.models import ExchangeCode, User
from app.db.session import get_db_session
from app.schemas.news import SentimentSummaryResponse
from app.services.news.news_service import (
    NewsFeedUnavailableError,
    fetch_market_news_sentiment,
)

router = APIRouter(prefix="/news", tags=["News & Sentiment"])


@router.get("", response_model=SentimentSummaryResponse)
async def get_news_and_sentiment(
    symbol: Optional[str] = Query(default=None, max_length=30),
    exchange: Optional[ExchangeCode] = Query(default=None),
    query: Optional[str] = Query(default=None, max_length=120),
    limit: int = Query(default=15, ge=1, le=30),
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> SentimentSummaryResponse:
    """Retrieve live financial news headlines and compute NLP sentiment scores."""
    try:
        return await fetch_market_news_sentiment(
            db=db,
            symbol=symbol,
            exchange=exchange,
            query=query,
            limit=limit,
        )
    except NewsFeedUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
