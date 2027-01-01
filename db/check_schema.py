"""Run from the repository root with python -m db.check_schema. Always rollback."""
import csv
from pathlib import Path
from uuid import uuid4

from psycopg import IntegrityError, sql

from api.db import engine

ROOT = Path(__file__).resolve().parents[1]


def load(conn, name):
    with (ROOT / "data" / f"{name}.csv").open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        columns = reader.fieldnames
        statement = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
            sql.Identifier(name), sql.SQL(",").join(map(sql.Identifier, columns)),
            sql.SQL(",").join(sql.Placeholder() for _ in columns),
        )
        for row in reader:
            for key in ("materials", "travel_regions"):
                if key in row:
                    row[key] = row[key].split(";") if row[key] else None
            conn.execute(statement, list(row.values()))
    print(name, conn.execute(f"SELECT count(*) FROM {name}").fetchone()[0])


def check(conn):
    query = conn.execute
    schema = sql.Identifier("test_" + uuid4().hex)
    query(sql.SQL("CREATE SCHEMA {}").format(schema))
    query(sql.SQL("SET LOCAL search_path TO {}, public").format(schema))
    query((ROOT / "db/schema.sql").read_text(encoding="utf-8"))
    load(conn, "experts")
    load(conn, "cases")
    query("INSERT INTO embedding_models VALUES ('test',3), ('other',2)")
    query("INSERT INTO embedding_jobs(case_id,model_key) VALUES ('C0001','test')")
    query("""INSERT INTO case_embeddings(case_id,model_key,embedding)
             VALUES ('C0001','test','[1,2,3]'), ('C0001','other','[1,2]')""")
    query("""INSERT INTO requests(masked_text,decision,question,analysis,status)
             VALUES ('test','ask','material?', '{}','waiting_answer'),
                    ('test','search',null,'{}','processing')""")
    answer = """UPDATE requests SET decision='search', masked_answer='PP', status='processing'
                WHERE request_id=1 AND decision='ask' AND masked_answer IS NULL"""
    assert query(answer).rowcount == 1
    assert query(answer).rowcount == 0
    query("""INSERT INTO match_runs(request_id,method,ranker,candidate_count,outcome)
             VALUES (1,'keyword','test',5,'matched'),(2,'keyword','test',0,'no_candidates'),
                    (2,'vector','test',3,'no_match'),(2,'hybrid','test',null,'failed')""")
    query("INSERT INTO recommendations VALUES (1,'V001',1,0.8,'test')")
    query("INSERT INTO recommendation_cases VALUES (1,'V001','C0001'), (1,'V001','C0002')")
    query("INSERT INTO selections VALUES (1,1,'V001')")
    query("UPDATE requests SET status='selected' WHERE request_id=1")
    query("UPDATE requests SET status='notified', notified_at=now() WHERE request_id=1")
    invalid = [
        "UPDATE requests SET notified_at=NULL WHERE request_id=1",
        "UPDATE requests SET status='waiting_answer' WHERE request_id=2",
        "UPDATE match_runs SET candidate_count=0 WHERE run_id=1",
        "UPDATE match_runs SET candidate_count=1 WHERE run_id=2",
        "UPDATE match_runs SET candidate_count=NULL WHERE run_id=3",
        "UPDATE match_runs SET candidate_count=-1 WHERE run_id=4",
        "INSERT INTO recommendation_cases VALUES (1,'V001','C0003')",
        "INSERT INTO recommendations VALUES (1,'V002',11,1,null)",
        "INSERT INTO recommendations VALUES (1,'V002',1,1,null)",
        "INSERT INTO recommendations VALUES (1,'V002',4,1,'test')",
        "INSERT INTO selections VALUES (2,1,'V001')",
        "INSERT INTO selections VALUES (2,2,'V001')",
        "INSERT INTO embedding_jobs(case_id,model_key) VALUES ('C0001','test')",
        "UPDATE case_embeddings SET embedding='[1,2]' WHERE model_key='test'",
        "UPDATE case_embeddings SET embedding='[0,0,0]' WHERE model_key='test'",
        "UPDATE requests SET decision='ask' WHERE request_id=1",
    ]
    for statement in invalid:
        try:
            with conn.transaction():
                query(statement)
        except IntegrityError:
            continue
        raise AssertionError(statement)
    query("UPDATE embedding_jobs SET status='running', locked_at=now(), attempts=1")
    query("UPDATE cases SET symptom=symptom WHERE case_id='C0001'")
    assert query("SELECT count(*) FROM case_embeddings").fetchone()[0] == 2
    query("UPDATE cases SET symptom='changed' WHERE case_id='C0001'")
    assert query("SELECT count(*) FROM case_embeddings").fetchone()[0] == 0
    assert query("""SELECT count(*) FROM embedding_jobs
                    WHERE status='queued' AND locked_at IS NULL""").fetchone()[0] == 2
    assert query("SELECT updated_at > now() FROM cases WHERE case_id='C0001'").fetchone()[0]
    assert query("SELECT updated_at > created_at FROM requests WHERE request_id=1").fetchone()[0]
    print("OK: single answer, notification, outcomes, timestamps, vector refresh")
    print(f"OK: {len(invalid)} invalid writes rejected")


if __name__ == "__main__":
    with engine.connect() as connection:
        with connection.connection.driver_connection.transaction(force_rollback=True):
            check(connection.connection.driver_connection)
