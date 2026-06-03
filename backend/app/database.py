from collections.abc import Generator
from urllib.parse import urlsplit, urlunsplit

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


def _engine_kwargs(database_url: str) -> dict:
    if database_url.startswith("sqlite"):
        return {"connect_args": {"check_same_thread": False}}
    if database_url.startswith("mysql"):
        return {
            "pool_pre_ping": True,
            "pool_recycle": 3600,
            "connect_args": {"charset": "utf8mb4"},
        }
    return {}


def _ensure_mysql_database(database_url: str) -> None:
    if not database_url.startswith("mysql"):
        return

    parsed = urlsplit(database_url)
    database_name = parsed.path.lstrip("/")
    if not database_name:
        return

    server_url = urlunsplit((parsed.scheme, parsed.netloc, "", parsed.query, parsed.fragment))
    server_engine = create_engine(server_url, **_engine_kwargs(database_url))
    safe_database_name = database_name.replace("`", "``")
    with server_engine.connect() as connection:
        connection.execute(
            text(
                f"CREATE DATABASE IF NOT EXISTS `{safe_database_name}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        )
    server_engine.dispose()


_ensure_mysql_database(settings.database_url)
engine = create_engine(settings.database_url, **_engine_kwargs(settings.database_url))
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from app.models import Commentary, HighlightSegment, VideoTask  # noqa: F401

    Base.metadata.create_all(bind=engine)
    ensure_compatible_schema()


def ensure_compatible_schema() -> None:
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    if "video_task" in existing_tables:
        ensure_columns(
            "video_task",
            {
                "duration": "DOUBLE NULL",
                "width": "INT NULL",
                "height": "INT NULL",
                "fps": "DOUBLE NULL",
                "codec": "VARCHAR(64) NULL",
            },
        )
    if "highlight_segment" in existing_tables:
        ensure_columns(
            "highlight_segment",
            {
                "segment_index": "INT NULL",
                "confidence": "DOUBLE NULL",
                "subtitle_text": "TEXT NULL",
            },
        )


def ensure_columns(table_name: str, columns: dict[str, str]) -> None:
    inspector = inspect(engine)
    existing_columns = {column["name"] for column in inspector.get_columns(table_name)}
    missing = {name: ddl for name, ddl in columns.items() if name not in existing_columns}
    if not missing:
        return
    with engine.begin() as connection:
        for name, ddl in missing.items():
            safe_table = table_name.replace("`", "``")
            safe_name = name.replace("`", "``")
            connection.execute(text(f"ALTER TABLE `{safe_table}` ADD COLUMN `{safe_name}` {ddl}"))
