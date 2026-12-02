"""Pydantic schemas for trader community forums."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.db.models import ExchangeCode, ForumCategory, SentimentLabel


class ForumPostCreateRequest(BaseModel):
    """Payload to create a trader forum discussion thread."""

    title: str = Field(..., min_length=3, max_length=200)
    content: str = Field(..., min_length=5, max_length=4000)
    category: ForumCategory = ForumCategory.GENERAL
    symbol: Optional[str] = Field(default=None, max_length=30)
    exchange: Optional[ExchangeCode] = None
    sentiment_bias: SentimentLabel = SentimentLabel.NEUTRAL


class ForumCommentCreateRequest(BaseModel):
    """Payload to reply to a forum thread."""

    content: str = Field(..., min_length=2, max_length=2000)


class ForumCommentResponse(BaseModel):
    """Reply comment on a forum post."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    post_id: str
    user_id: str
    author_name: str
    content: str
    created_at: datetime


class ForumPostResponse(BaseModel):
    """Forum thread with comments, likes count, and ownership flags."""

    id: str
    user_id: str
    author_name: str
    category: str
    symbol: Optional[str] = None
    exchange: Optional[str] = None
    sentiment_bias: str
    title: str
    content: str
    likes_count: int
    liked_by_me: bool
    is_owner: bool
    comments_count: int
    comments: List[ForumCommentResponse]
    created_at: datetime
    updated_at: datetime
