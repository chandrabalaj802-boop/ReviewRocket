"""Database models for ReviewRocket (Supabase Postgres via SQLAlchemy)."""

from datetime import datetime, timezone
from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base

DEFAULT_ENABLED_LANGUAGES = ["python", "java", "c", "javascript", "other"]


def utcnow() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class User(Base):
    """Authenticated GitHub user."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    github_id = Column(BigInteger, unique=True, nullable=False, index=True)
    username = Column(String(255), nullable=False, index=True)
    name = Column(String(255), nullable=True)
    email = Column(String(255), nullable=True)
    avatar = Column(String(1024), nullable=True)
    # Stored encrypted with Fernet derived from JWT_SECRET; never exposed or logged
    github_token = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    repos = relationship("Repo", back_populates="user", cascade="all, delete-orphan")
    reviews = relationship("Review", back_populates="user", cascade="all, delete-orphan")
    settings = relationship(
        "Settings", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )


class Repo(Base):
    """Connected GitHub repository with optional automated PR review webhook."""

    __tablename__ = "repos"
    __table_args__ = (UniqueConstraint("user_id", "github_repo_id", name="uq_user_github_repo"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    github_repo_id = Column(BigInteger, nullable=False, index=True)
    owner = Column(String(255), nullable=False)
    name = Column(String(255), nullable=False)
    full_name = Column(String(512), nullable=False, index=True)
    description = Column(Text, nullable=True)
    language = Column(String(100), nullable=True)
    default_branch = Column(String(255), default="main", nullable=False)
    is_private = Column(Boolean, default=False, nullable=False)
    html_url = Column(String(1024), nullable=True)
    reviews_enabled = Column(Boolean, default=False, nullable=False)
    webhook_id = Column(BigInteger, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="repos")
    reviews = relationship("Review", back_populates="repo", cascade="all, delete-orphan")


class Review(Base):
    """Completed (or in-progress/failed) AI review of a GitHub pull request."""

    __tablename__ = "reviews"

    id = Column(Integer, primary_key=True, index=True)
    repo_id = Column(Integer, ForeignKey("repos.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    pr_number = Column(Integer, nullable=False, index=True)
    title = Column(String(512), nullable=False)
    pr_url = Column(String(1024), nullable=True)
    author = Column(String(255), nullable=True)
    head_sha = Column(String(64), nullable=True)
    branch = Column(String(255), nullable=True)
    score = Column(Integer, default=100, nullable=False)
    languages = Column(JSON, default=list, nullable=False)
    top_fixes = Column(JSON, default=list, nullable=False)
    files_reviewed = Column(Integer, default=0, nullable=False)
    files_skipped = Column(Integer, default=0, nullable=False)
    high_count = Column(Integer, default=0, nullable=False)
    medium_count = Column(Integer, default=0, nullable=False)
    status = Column(String(32), default="completed", nullable=False)  # processing | completed | failed
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    repo = relationship("Repo", back_populates="reviews")
    user = relationship("User", back_populates="reviews")
    issues = relationship("Issue", back_populates="review", cascade="all, delete-orphan")


class Issue(Base):
    """Individual code review finding attached to a Review."""

    __tablename__ = "issues"

    id = Column(Integer, primary_key=True, index=True)
    review_id = Column(
        Integer, ForeignKey("reviews.id", ondelete="CASCADE"), nullable=False, index=True
    )
    file = Column(String(1024), nullable=False, index=True)
    line_hint = Column(String(128), nullable=True)
    severity = Column(String(16), nullable=False, index=True)  # high | medium
    language = Column(String(64), nullable=True)
    issue = Column(Text, nullable=False)
    fix = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    review = relationship("Review", back_populates="issues")


class Settings(Base):
    """Per-user review preferences."""

    __tablename__ = "settings"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    # "high" (high only) or "high+medium"
    severity_threshold = Column(String(32), default="high+medium", nullable=False)
    max_issues_per_file = Column(Integer, default=5, nullable=False)
    enabled_languages = Column(
        JSON, default=lambda: list(DEFAULT_ENABLED_LANGUAGES), nullable=False
    )
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="settings")
