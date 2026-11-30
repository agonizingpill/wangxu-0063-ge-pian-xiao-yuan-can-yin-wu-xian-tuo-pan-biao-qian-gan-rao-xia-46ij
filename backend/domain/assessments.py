"""Record a lane-local anomaly result for a factual scan."""
from psycopg.types.json import Jsonb

from core.errors import DomainError
from domain import anomaly_model,movements,scans


def run(conn,ref):
    raw=scans.get(conn,ref)
    movements.open_item(conn,raw["movement"])
    references=conn.execute("SELECT * FROM healthy_readings WHERE lane=%s ORDER BY code",(raw["lane"],)).fetchall()
    result,digest=anomaly_model.assess(raw,references)
    return conn.execute(
        "INSERT INTO scan_assessments(scan,verdict,history_sha256) VALUES(%s,%s,%s) RETURNING *",
        (ref,Jsonb(result),digest),
    ).fetchone()


def get(conn,ident):
    row=conn.execute("SELECT * FROM scan_assessments WHERE id=%s",(ident,)).fetchone()
    if row is None:
        raise DomainError(404,"Anomaly review not found")
    return row
