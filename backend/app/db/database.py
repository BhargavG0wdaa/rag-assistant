"""
MySQL database connection pool using aiomysql.
"""

import aiomysql
from app.config import (
    MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD, MYSQL_DATABASE
)

# Global connection pool
_pool: aiomysql.Pool | None = None


async def create_pool():
    """Create the global MySQL connection pool."""
    global _pool
    _pool = await aiomysql.create_pool(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        db=MYSQL_DATABASE,
        autocommit=True,
        minsize=2,
        maxsize=10,
    )
    print(f"✅ MySQL pool created — {MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DATABASE}")


async def close_pool():
    """Close the connection pool on shutdown."""
    global _pool
    if _pool:
        _pool.close()
        await _pool.wait_closed()
        _pool = None
        print("🛑 MySQL pool closed")


def get_db_pool() -> aiomysql.Pool:
    """Return the active pool (used inside routes)."""
    if _pool is None:
        raise RuntimeError("Database pool not initialised. Call create_pool() first.")
    return _pool


async def get_db():
    """FastAPI dependency — yields a single connection from the pool."""
    pool = get_db_pool()
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            yield cur
