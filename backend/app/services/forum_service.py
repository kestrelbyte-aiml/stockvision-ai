"""Trader community forum service (threads, replies, upvotes, filtering)."""

from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import ForumComment, ForumPost, ForumPostLike, User
from app.schemas.forums import (
    ForumCommentCreateRequest,
    ForumCommentResponse,
    ForumPostCreateRequest,
    ForumPostResponse,
)
from app.services.market_data.catalog import clean_canonical_symbol


def _serialize_post(post: ForumPost, current_user_id: str) -> ForumPostResponse:
    comments_sorted = sorted(post.comments, key=lambda c: c.created_at)
    liked_by_me = any(like.user_id == current_user_id for like in post.likes)
    return ForumPostResponse(
        id=post.id,
        user_id=post.user_id,
        author_name=post.author_name,
        category=post.category,
        symbol=post.symbol,
        exchange=post.exchange,
        sentiment_bias=post.sentiment_bias,
        title=post.title,
        content=post.content,
        likes_count=post.likes_count,
        liked_by_me=liked_by_me,
        is_owner=(post.user_id == current_user_id),
        comments_count=len(comments_sorted),
        comments=[ForumCommentResponse.model_validate(c) for c in comments_sorted],
        created_at=post.created_at,
        updated_at=post.updated_at,
    )


async def _load_post(db: AsyncSession, post_id: str) -> ForumPost:
    stmt = (
        select(ForumPost)
        .where(ForumPost.id == post_id)
        .options(selectinload(ForumPost.comments), selectinload(ForumPost.likes))
        .execution_options(populate_existing=True)
    )
    res = await db.execute(stmt)
    post = res.scalar_one_or_none()
    if post is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Forum thread not found.",
        )
    return post


async def list_forum_posts(
    db: AsyncSession,
    current_user: User,
    category: Optional[str] = None,
    symbol: Optional[str] = None,
    query: Optional[str] = None,
    limit: int = 40,
) -> List[ForumPostResponse]:
    """List trader forum posts filtered by category, ticker, or keyword."""
    stmt = (
        select(ForumPost)
        .options(selectinload(ForumPost.comments), selectinload(ForumPost.likes))
        .order_by(ForumPost.created_at.desc())
        .limit(limit)
    )
    if category and category.upper() != "ALL":
        stmt = stmt.where(ForumPost.category == category.upper())
    if symbol and symbol.strip():
        clean_sym = clean_canonical_symbol(symbol)
        stmt = stmt.where(ForumPost.symbol == clean_sym)
    if query and query.strip():
        pattern = f"%{query.strip()}%"
        stmt = stmt.where(
            or_(
                ForumPost.title.ilike(pattern),
                ForumPost.content.ilike(pattern),
                ForumPost.symbol.ilike(pattern),
            )
        )

    res = await db.execute(stmt)
    return [_serialize_post(post, current_user.id) for post in res.scalars().all()]


async def create_forum_post(
    db: AsyncSession, current_user: User, payload: ForumPostCreateRequest
) -> ForumPostResponse:
    """Create a new community forum thread."""
    clean_sym = (
        clean_canonical_symbol(payload.symbol, payload.exchange)
        if payload.symbol and payload.symbol.strip()
        else None
    )
    post = ForumPost(
        user_id=current_user.id,
        author_name=current_user.full_name,
        category=payload.category.value,
        symbol=clean_sym,
        exchange=payload.exchange.value if payload.exchange else None,
        sentiment_bias=payload.sentiment_bias.value,
        title=payload.title.strip(),
        content=payload.content.strip(),
        likes_count=0,
    )
    db.add(post)
    await db.commit()
    loaded = await _load_post(db, post.id)
    return _serialize_post(loaded, current_user.id)


async def add_forum_comment(
    db: AsyncSession,
    current_user: User,
    post_id: str,
    payload: ForumCommentCreateRequest,
) -> ForumPostResponse:
    """Post a reply comment onto an existing forum thread."""
    await _load_post(db, post_id)
    comment = ForumComment(
        post_id=post_id,
        user_id=current_user.id,
        author_name=current_user.full_name,
        content=payload.content.strip(),
    )
    db.add(comment)
    await db.commit()
    loaded = await _load_post(db, post_id)
    return _serialize_post(loaded, current_user.id)


async def toggle_forum_like(
    db: AsyncSession, current_user: User, post_id: str
) -> ForumPostResponse:
    """Toggle upvote on a forum thread (1 upvote per user)."""
    post = await _load_post(db, post_id)
    existing = next((l for l in post.likes if l.user_id == current_user.id), None)
    if existing is not None:
        await db.delete(existing)
        post.likes_count = max(0, post.likes_count - 1)
    else:
        db.add(ForumPostLike(post_id=post.id, user_id=current_user.id))
        post.likes_count += 1

    await db.commit()
    loaded = await _load_post(db, post_id)
    return _serialize_post(loaded, current_user.id)


async def delete_forum_post(
    db: AsyncSession, current_user: User, post_id: str
) -> dict[str, str]:
    """Delete a forum thread (restricted strictly to its author)."""
    post = await _load_post(db, post_id)
    if post.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the thread author can delete this post.",
        )
    await db.delete(post)
    await db.commit()
    return {"status": "deleted", "id": post_id}
