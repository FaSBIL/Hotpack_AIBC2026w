"""Check a vector round trip without changing application tables."""

from sqlalchemy import text

from app.db.connection import make_engine


def main():
    engine = make_engine()
    with engine.begin() as conn:
        version = conn.scalar(text("SELECT extversion FROM pg_extension WHERE extname='vector'"))
        if not version:
            raise RuntimeError("pgvector extension is missing")
        conn.execute(text("CREATE TEMP TABLE check_vectors (id int PRIMARY KEY, embedding vector(3)) ON COMMIT DROP"))
        conn.execute(text("INSERT INTO check_vectors VALUES (1, CAST(:v AS vector))"), {"v": "[1,2,3]"})
        saved = conn.scalar(text("SELECT embedding::text FROM check_vectors WHERE id = 1"))
        if saved != "[1,2,3]":
            raise RuntimeError(f"Unexpected vector: {saved}")
    print(f"PostgreSQL OK | pgvector {version} | vector round trip OK")


if __name__ == "__main__":
    main()
