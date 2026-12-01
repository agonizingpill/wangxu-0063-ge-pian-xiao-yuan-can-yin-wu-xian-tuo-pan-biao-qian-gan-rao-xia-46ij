"""Isolate a cross-reading head and roll back the evidence it poisoned."""
from datetime import datetime, timezone

from pydantic import BaseModel, Field

from core import db
from core.errors import DomainError
from domain import assessments,catalog,movements,receipts


class Report(BaseModel):
    reader_key: str = Field(pattern=catalog.Code)
    window_from: datetime
    window_to: datetime
    note: str = Field(default="", max_length=500)


def _aware(value):
    # A reported window without an offset is taken as UTC so it compares
    # cleanly with the captured timestamptz evidence.
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _record(conn, quarantine, scan, basis, state, note=None):
    conn.execute(
        "INSERT INTO quarantine_records(quarantine,scan,movement,basis,state,note) "
        "VALUES(%s,%s,%s,%s,%s,%s) ON CONFLICT (quarantine,scan) DO NOTHING",
        (quarantine, scan["code"], scan["movement"], basis, state, note),
    )


def _tainted_references(conn, reader, start, end, quarantine):
    """Reference samples this head captured in the window stop seeding models."""
    references=conn.execute(
        "SELECT * FROM healthy_readings WHERE receiver_key=%s "
        "AND recorded_at IS NOT NULL AND recorded_at>=%s AND recorded_at<=%s ORDER BY code",
        (reader,start,end),
    ).fetchall()
    if references:
        conn.execute(
            "UPDATE healthy_readings SET quarantined_by=%s WHERE code=ANY(%s)",
            (quarantine,[row["code"] for row in references]),
        )
    return references


def _disturbed(conn, reader, start, end):
    """Readings the quarantined head captured in the window: whose tray is unknowable."""
    return conn.execute(
        "SELECT * FROM scans WHERE receiver_key=%s "
        "AND recorded_at IS NOT NULL AND recorded_at>=%s AND recorded_at<=%s ORDER BY code",
        (reader,start,end),
    ).fetchall()


def _same_desk_unknown(conn, lanes, exclude):
    """Legacy readings at the affected desks with no captured time to clear them."""
    if not lanes:
        return []
    return conn.execute(
        "SELECT * FROM scans WHERE lane=ANY(%s::text[]) AND recorded_at IS NULL "
        "AND NOT (code=ANY(%s::text[])) ORDER BY code",
        (list(lanes),list(exclude)),
    ).fetchall()


def _invalidated_ids(conn, quarantine, closed, extra_ids):
    rows=conn.execute(
        "SELECT DISTINCT a.id FROM scan_assessments a "
        "LEFT JOIN assessment_references r ON r.assessment=a.id "
        "LEFT JOIN healthy_readings h ON h.code=r.reference "
        "WHERE a.invalidated_by IS NULL "
        "AND (h.quarantined_by=%s OR a.scan=ANY(%s::text[]))",
        (quarantine,list(closed)),
    ).fetchall()
    return sorted({row["id"] for row in rows}|set(extra_ids))


def _reference_only(conn, quarantine, closed):
    """Clean readings whose judgement merely leaned on a poisoned reference."""
    rows=conn.execute(
        "SELECT DISTINCT a.id, a.scan FROM scan_assessments a "
        "JOIN assessment_references r ON r.assessment=a.id "
        "JOIN healthy_readings h ON h.code=r.reference "
        "WHERE h.quarantined_by=%s AND a.invalidated_by IS NULL "
        "AND NOT (a.scan=ANY(%s::text[])) ORDER BY a.scan, a.id",
        (quarantine,list(closed)),
    ).fetchall()
    selected={}
    for row in rows:
        selected[row["scan"]]=row["id"]
    return selected


def declare(conn, body, actor):
    db.exclusive_lock(conn)
    start,end=_aware(body.window_from),_aware(body.window_to)
    if end<=start:
        raise DomainError(422,"Reported window end must follow its start")
    quarantine=conn.execute(
        "INSERT INTO reader_quarantines(reader_key,window_from,window_to,note,declared_by) "
        "VALUES(%s,%s,%s,%s,%s) RETURNING id",
        (body.reader_key,start,end,body.note,actor),
    ).fetchone()["id"]

    references=_tainted_references(conn,body.reader_key,start,end,quarantine)
    disturbed=_disturbed(conn,body.reader_key,start,end)
    disturbed_codes={row["code"] for row in disturbed}
    affected_lanes={row["lane"] for row in references}|{row["lane"] for row in disturbed}
    unknown=_same_desk_unknown(conn,affected_lanes,disturbed_codes)
    unknown_codes={row["code"] for row in unknown}
    closed=disturbed_codes|unknown_codes

    # A judgement that used a poisoned reference, or judged a now-isolated
    # reading, no longer stands.  Clean readings are re-judged afterwards from
    # their original summary; their prior verdict is still superseded.
    reference_only=_reference_only(conn,quarantine,closed)
    invalidated=_invalidated_ids(conn,quarantine,closed,reference_only.values())
    if invalidated:
        conn.execute(
            "UPDATE scan_assessments SET invalidated_by=%s WHERE id=ANY(%s)",
            (quarantine,invalidated),
        )

    for scan,prior in reference_only.items():
        row=conn.execute("SELECT * FROM scans WHERE code=%s",(scan,)).fetchone()
        try:
            assessments.recompute(conn,scan,supersedes=prior)
        except DomainError:
            _record(conn,quarantine,row,"reference_only","pending_reference",
                    "Too few clean reference readings remain to re-judge")
        else:
            _record(conn,quarantine,row,"reference_only","reassessed",
                    "Re-judged from the original reading after poisoned references were excluded")

    for row in disturbed:
        _record(conn,quarantine,row,"reader_disturbed","pending_rescan",
                body.note or "Tray read by the quarantined head")
    for row in unknown:
        _record(conn,quarantine,row,"same_desk_unknown","pending_rescan",
                "Same desk in the reported window; disturbance cannot be ruled out")
    movements.reopen(conn,{row["movement"] for row in disturbed}|{row["movement"] for row in unknown})

    held=receipts.hold(conn,quarantine,invalidated,
                       "Signed before the reader quarantine; evidence is under investigation")

    records=conn.execute(
        "SELECT scan,basis,state FROM quarantine_records WHERE quarantine=%s",(quarantine,),
    ).fetchall()
    return {
        "quarantine":quarantine,
        "reader_key":body.reader_key,
        "window_from":start,
        "window_to":end,
        "excluded_references":[row["code"] for row in references],
        "reader_disturbed":[row["code"] for row in disturbed],
        "same_desk_unknown":[row["code"] for row in unknown],
        "invalidated_assessments":invalidated,
        "reference_only_reassessed":[row["scan"] for row in records if row["state"]=="reassessed"],
        "reference_only_pending":[row["scan"] for row in records if row["state"]=="pending_reference"],
        "receipts_pending_investigation":[row["movement"] for row in held],
    }


def detail(conn, ident):
    row=conn.execute("SELECT * FROM reader_quarantines WHERE id=%s",(ident,)).fetchone()
    if row is None:
        raise DomainError(404,"Reader quarantine not found")
    return {
        "quarantine":row,
        "records":conn.execute(
            "SELECT * FROM quarantine_records WHERE quarantine=%s ORDER BY basis,scan",
            (ident,),
        ).fetchall(),
    }
