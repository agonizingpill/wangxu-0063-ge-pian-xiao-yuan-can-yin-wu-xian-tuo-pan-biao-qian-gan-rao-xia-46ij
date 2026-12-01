"""Retain read-only captured evidence for the exact roster and hand-off lane."""
from datetime import datetime, timezone

from core.errors import DomainError
from domain import catalog,movements


def _moment(value):
    return value if value is not None else datetime.now(timezone.utc)


def record(conn, movement, data):
    handoff=movements.open_item(conn,movement)
    tray=catalog.tray(conn,handoff["tray"])
    if handoff["to_lane"]!=data.lane or tray["tag"]!=data.tag:
        raise DomainError(409,"Readback must match the current tray barcode and destination lane")
    if reader_quarantined(conn,data.receiver_key):
        raise DomainError(409,"Reading head is quarantined; use a clean head to rescan")
    if data.replaces:
        prior=get(conn,data.replaces)
        if prior["movement"]!=movement or prior["tag"]!=data.tag:
            raise DomainError(409,"Replacement scan must re-read the same tray and hand-off")
        if prior["receiver_key"]==data.receiver_key:
            raise DomainError(409,"Replacement scan must use a different, clean reading head")
    row=conn.execute(
        "INSERT INTO scans VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *",
        (data.code,movement,data.lane,data.tag,data.receiver_key,data.polls,
         data.successes,data.elapsed_gap,data.variation,_moment(data.recorded_at)),
    ).fetchone()
    rescans(conn,movement,row)
    return row


def get(conn,code):
    row=conn.execute("SELECT * FROM scans WHERE code=%s",(code,)).fetchone()
    if row is None:
        raise DomainError(404,"RFID read summary not found")
    return row


def _records(conn,code):
    return conn.execute("SELECT * FROM quarantine_records WHERE scan=%s",(code,)).fetchall()


def isolated(conn,code):
    """A reading captured by a disturbed or unidentifiable head never signs."""
    return any(
        row["basis"] in ("reader_disturbed","same_desk_unknown")
        and row["state"] in ("pending_rescan","rescanned")
        for row in _records(conn,code)
    )


def movement_held(conn,code):
    """A tray waits while any open quarantine record for it is unresolved."""
    return conn.execute(
        "SELECT 1 FROM quarantine_records qr JOIN reader_quarantines q ON q.id=qr.quarantine "
        "WHERE qr.movement=%s AND q.status='open' "
        "AND qr.state IN ('pending_rescan','pending_reference')",
        (code,),
    ).fetchone() is not None


def reader_quarantined(conn,reader):
    return conn.execute(
        "SELECT 1 FROM reader_quarantines WHERE reader_key=%s AND status='open'",
        (reader,),
    ).fetchone() is not None


def rescans(conn,movement,replacement):
    """A clean new reading from another head clears the isolated scans it replaces."""
    pending=conn.execute(
        "SELECT qr.scan, s.receiver_key FROM quarantine_records qr "
        "JOIN scans s ON s.code=qr.scan "
        "WHERE qr.movement=%s AND qr.state='pending_rescan'",
        (movement,),
    ).fetchall()
    for row in pending:
        if row["receiver_key"]!=replacement["receiver_key"]:
            conn.execute(
                "UPDATE quarantine_records SET state='rescanned',replacement_scan=%s "
                "WHERE scan=%s AND state='pending_rescan'",
                (replacement["code"],row["scan"]),
            )


def bench(conn,item):
    return conn.execute(
        "INSERT INTO healthy_readings(code,lane,polls,successes,elapsed_gap,variation,receiver_key,recorded_at) "
        "VALUES(%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *",
        (item.code,item.lane,item.polls,item.successes,item.elapsed_gap,item.variation,
         item.receiver_key,item.recorded_at),
    ).fetchone()
