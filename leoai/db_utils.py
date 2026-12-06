from contextlib import asynccontextmanager
import hashlib
import math
from typing import Any, List
from dotenv import load_dotenv
import os
import psycopg
import asyncpg
import json

load_dotenv(override=True)

DEFAULT_EMBED_DIM = 768
DEFAULT_DATABASE_URL = '"postgresql://postgres:password@localhost:5433/leo360"'
DATABASE_URL = os.getenv("PGSQL_DB_URL", DEFAULT_DATABASE_URL )
DEFAULT_TENANT_ID = os.getenv("LEO_DEFAULT_TENANT_ID", "default")


# --- DB Connection ---

def get_pg_conn(tenant_id: str = DEFAULT_TENANT_ID):
    """Synchronous psycopg3 connection"""
    conn = psycopg.connect(DATABASE_URL)
    try:
        conn.execute(
            "SELECT set_config('app.tenant_id', %s, false)",
            (tenant_id,),
        )
    except Exception:
        conn.close()
        raise
    return conn


@asynccontextmanager
async def get_async_pg_conn(tenant_id: str = DEFAULT_TENANT_ID):
    """Asynchronous asyncpg connection"""
    conn = await asyncpg.connect(DATABASE_URL)
    try:
        await conn.execute(
            "SELECT set_config('app.tenant_id', $1, false)",
            tenant_id,
        )
        yield conn
    finally:
        await conn.close()


# =====================================================================
# Utility functions
# =====================================================================

def sha256_hash(text: str) -> str:
    """Generate a SHA256 hash of text to detect duplicate messages."""
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()


def validate_embedding(
    embedding: Any,
    dim: int = DEFAULT_EMBED_DIM,
) -> list[float]:
    """Return a finite, non-zero embedding with the database's required shape."""
    if hasattr(embedding, "tolist"):
        embedding = embedding.tolist()
    if not isinstance(embedding, (list, tuple)):
        raise ValueError("Embedding must be a list of numeric values.")
    if len(embedding) != dim:
        raise ValueError(
            f"Embedding must contain {dim} dimensions; got {len(embedding)}."
        )
    values: list[float] = []
    for value in embedding:
        try:
            numeric = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError("Embedding values must be numeric.") from exc
        if not math.isfinite(numeric):
            raise ValueError("Embedding values must be finite.")
        values.append(numeric)
    if not any(value != 0.0 for value in values):
        raise ValueError("Embedding must not be a zero vector.")
    return values


def to_pgvector(embedding: Any) -> str:
    values = validate_embedding(embedding)
    return f"[{', '.join(map(str, values))}]"



def parse_embedding(raw_embedding: Any, dim: int = DEFAULT_EMBED_DIM) -> List[float]:
    """Convert raw DB embedding to List[float], replacing invalid values with 0.0."""
    if not raw_embedding:
        return [0.0] * dim
    cleaned = []
    for val in raw_embedding:
        try:
            cleaned.append(float(val))
        except (ValueError, TypeError):
            cleaned.append(0.0)
    # ensure correct length
    if len(cleaned) < dim:
        cleaned.extend([0.0] * (dim - len(cleaned)))
    elif len(cleaned) > dim:
        cleaned = cleaned[:dim]
    return cleaned

def parse_metadata(raw_metadata: Any) -> dict:
    """Convert raw DB metadata to dict, fallback to empty dict."""
    if not raw_metadata:
        return {}
    if isinstance(raw_metadata, dict):
        return raw_metadata
    try:
        return json.loads(raw_metadata)
    except (ValueError, TypeError):
        return {}

