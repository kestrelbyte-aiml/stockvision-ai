"""Community & trader forum routes."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.models import User
from app.db.session import get_db_session
from app.schemas.forums import (
    ForumCommentCreateRequest,
    ForumPostCreateRequest,
    ForumPostResponse,
)
from app.services.forum_service import (
    add_forum_comment,
    create_forum_post,
    delete_forum_post,
    list_forum_posts,
    toggle_forum_like,
)

router = APIRouter(prefix="/forums", tags=["Community Forums"])


@router.get("/posts", response_model=List[ForumPostResponse])
async def get_posts(
    category: Optional[str] = Query(default="ALL"),
    symbol: Optional[str] = Query(default=None, max_length=30),
    q: Optional[str] = Query(default=None, max_length=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> List[ForumPostResponse]:
    """List community discussion threads filtered by category, ticker, or keyword."""
    return await list_forum_posts(db, current_user, category=category, symbol=symbol, query=q)


@router.post("/posts", response_model=ForumPostResponse, status_code=status.HTTP_201_CREATED)
async def create_post(
    payload: ForumPostCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> ForumPostResponse:
    """Create a new trader forum thread."""
    return await create_forum_post(db, current_user, payload)


@router.post("/posts/{post_id}/comments", response_model=ForumPostResponse)
async def create_comment(
    post_id: str,
    payload: ForumCommentCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> ForumPostResponse:
    """Add a reply comment to a forum thread."""
    return await add_forum_comment(db, current_user, post_id, payload)


@router.post("/posts/{post_id}/like", response_model=ForumPostResponse)
async def like_post(
    post_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> ForumPostResponse:
    """Toggle an upvote on a forum thread."""
    return await toggle_forum_like(db, current_user, post_id)


@router.delete("/posts/{post_id}")
async def remove_post(
    post_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, str]:
    """Delete a forum thread created by the authenticated user."""
    return await delete_forum_post(db, current_user, post_id)
