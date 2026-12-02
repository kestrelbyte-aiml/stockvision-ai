"""add_community_forums_tables

Revision ID: e8b3c19a4f02
Revises: d4f8a12b9e01
Create Date: 2026-12-02 10:15:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "e8b3c19a4f02"
down_revision: Union[str, Sequence[str], None] = "d4f8a12b9e01"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "forum_posts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("author_name", sa.String(length=120), nullable=False),
        sa.Column("category", sa.String(length=30), nullable=False),
        sa.Column("symbol", sa.String(length=30), nullable=True),
        sa.Column("exchange", sa.String(length=20), nullable=True),
        sa.Column("sentiment_bias", sa.String(length=20), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("likes_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_forum_posts_category"), "forum_posts", ["category"], unique=False)
    op.create_index(op.f("ix_forum_posts_symbol"), "forum_posts", ["symbol"], unique=False)
    op.create_index(op.f("ix_forum_posts_user_id"), "forum_posts", ["user_id"], unique=False)

    op.create_table(
        "forum_comments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("post_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("author_name", sa.String(length=120), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["post_id"], ["forum_posts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_forum_comments_post_id"), "forum_comments", ["post_id"], unique=False)
    op.create_index(op.f("ix_forum_comments_user_id"), "forum_comments", ["user_id"], unique=False)

    op.create_table(
        "forum_post_likes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("post_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["post_id"], ["forum_posts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("post_id", "user_id", name="uq_forum_post_like_user"),
    )
    op.create_index(op.f("ix_forum_post_likes_post_id"), "forum_post_likes", ["post_id"], unique=False)
    op.create_index(op.f("ix_forum_post_likes_user_id"), "forum_post_likes", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_forum_post_likes_user_id"), table_name="forum_post_likes")
    op.drop_index(op.f("ix_forum_post_likes_post_id"), table_name="forum_post_likes")
    op.drop_table("forum_post_likes")
    op.drop_index(op.f("ix_forum_comments_user_id"), table_name="forum_comments")
    op.drop_index(op.f("ix_forum_comments_post_id"), table_name="forum_comments")
    op.drop_table("forum_comments")
    op.drop_index(op.f("ix_forum_posts_user_id"), table_name="forum_posts")
    op.drop_index(op.f("ix_forum_posts_symbol"), table_name="forum_posts")
    op.drop_index(op.f("ix_forum_posts_category"), table_name="forum_posts")
    op.drop_table("forum_posts")
