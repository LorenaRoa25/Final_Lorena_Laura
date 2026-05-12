import os
from pathlib import Path
from typing import Iterable

import psycopg2
from psycopg2.extras import RealDictCursor


def get_postgres_connection():
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        database=os.getenv("POSTGRES_DB", "biblioteca_legacy"),
        user=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD", "postgres"),
    )


def get_mongo_client():
    from pymongo import MongoClient

    mongo_uri = os.getenv("MONGO_URI", "mongodb://localhost:27017")
    return MongoClient(mongo_uri)


def execute_sql_file(connection, sql_path: str | Path) -> None:
    script = Path(sql_path).read_text(encoding="utf-8")
    with connection.cursor() as cursor:
        cursor.execute(script)
    connection.commit()


def fetch_all(connection, query: str, params: Iterable | None = None) -> list[dict]:
    with connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(query, params)
        return [dict(row) for row in cursor.fetchall()]
