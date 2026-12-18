"""資料庫連線管理。

這個模組提供 SQLAlchemy engine、session factory 與 FastAPI dependency，
讓每個 API request 都能取得一個 ORM Session，並在 request 結束時關閉它。
"""

import os
from collections.abc import Generator
from functools import lru_cache

from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

# 從專案根目錄的 .env 載入本機開發設定。
load_dotenv()


class Base(DeclarativeBase):
    """SQLAlchemy ORM model base."""


@lru_cache
def _get_engine() -> Engine:
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is not configured")

    if database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql+psycopg://", 1)
    elif database_url.startswith("postgresql://"):
        database_url = database_url.replace("postgresql://", "postgresql+psycopg://", 1)

    return create_engine(database_url)


@lru_cache
def _get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=_get_engine(), autoflush=False, expire_on_commit=False)


def create_db_tables() -> None:
    """Create the registered ORM tables if they do not already exist."""

    inspector = inspect(_get_engine())
    if inspector.has_table("user_teams"):
        raise RuntimeError("Legacy user_teams table detected; run alembic upgrade head before starting the API")

    from app.models.asset import Asset
    from app.models.asset_tag import AssetTag
    from app.models.member import Member
    from app.models.tag import Tag
    from app.models.team import Team
    from app.models.team_asset import TeamAsset
    from app.models.user import User
    from app.models.user_team import UserTeam
    from app.models.user_tag import UserTag

    Base.metadata.create_all(
        bind=_get_engine(),
        tables=[
            Asset.__table__,
            AssetTag.__table__,
            Team.__table__,
            TeamAsset.__table__,
            User.__table__,
            Member.__table__,
            Tag.__table__,
            UserTeam.__table__,
            UserTag.__table__,
        ],
    )


def get_db_session() -> Generator[Session, None, None]:
    """Provide a SQLAlchemy session for one API request."""

    session = _get_session_factory()()
    try:
        yield session
    finally:
        session.close()