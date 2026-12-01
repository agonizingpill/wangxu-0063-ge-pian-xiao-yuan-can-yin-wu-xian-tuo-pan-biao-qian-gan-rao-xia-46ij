"""Record a lane-local anomaly result for a factual scan."""
from psycopg.types.json import Jsonb

from core import db
from core.errors import DomainError
from domain import anomaly_model,movements,scans


def healthy(conn,lane):
    """Only references no quarantine has excluded may seed a fresh verdict."""
    return conn.execute(
        "SELECT * FROM healthy_readings WHERE lane=%s AND quarantined_by IS NULL ORDER BY code",
        (lane,),
    ).fetchall()


def record(conn,ref,supersedes=None):
    raw=scans.get(conn,ref)
    references=healthy(conn,raw["lane"])
    result,digest=anomaly_model.assess(raw,references)
    row=conn.execute(
        "INSERT INTO scan_assessments(scan,verdict,history_sha256,supersedes) VALUES(%s,%s,%s,%s) RETURNING *",
        (ref,Jsonb(result),digest,supersedes),
    ).fetchone()
    for item in references:
        conn.execute(
            "INSERT INTO assessment_references(assessment,reference) VALUES(%s,%s) "
            "ON CONFLICT DO NOTHING",
            (row["id"],item["code"]),
        )
    # A tray held only for a reference shortage clears once a fresh judgement is
    # possible from the remaining clean references.
    conn.execute(
        "UPDATE quarantine_records SET state='reassessed' "
        "WHERE scan=%s AND state='pending_reference'",
        (ref,),
    )
    return row


def _latest(conn,ref):
    return conn.execute(
        "SELECT id FROM scan_assessments WHERE scan=%s ORDER BY id DESC LIMIT 1",(ref,)
    ).fetchone()


def run(conn,ref):
    # A judgement may not be built on evidence this very quarantine excludes.
    db.shared_lock(conn)
    raw=scans.get(conn,ref)
    movements.open_item(conn,raw["movement"])
    if scans.isolated(conn,ref):
        raise DomainError(409,"Scan is isolated pending a clean rescan")
    prior=_latest(conn,ref)
    return record(conn,ref,supersedes=prior["id"] if prior else None)


def recompute(conn,ref,supersedes):
    """Re-judge a clean reading after some of its references were excluded."""
    return record(conn,ref,supersedes)


def get(conn,ident):
    row=conn.execute("SELECT * FROM scan_assessments WHERE id=%s",(ident,)).fetchone()
    if row is None:
        raise DomainError(404,"Anomaly review not found")
    return row


def current(conn,ident):
    """A superseded or quarantined judgement can no longer carry a receipt."""
    row=get(conn,ident)
    if row["invalidated_by"] is not None:
        raise DomainError(409,"Anomaly review was invalidated by a reader quarantine")
    superseding=conn.execute(
        "SELECT 1 FROM scan_assessments WHERE supersedes=%s AND invalidated_by IS NULL",
        (ident,),
    ).fetchone()
    if superseding is not None:
        raise DomainError(409,"Anomaly review was replaced by a later recomputation")
    return row
