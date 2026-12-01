"""Confirm receipt only from an in-scope scan or its physical recheck."""
from pydantic import BaseModel, Field

from core import db
from core.errors import DomainError
from domain import assessments,catalog,manual,movements,scans


class Receipt(BaseModel):
    assessment: int = Field(gt=0)
    document: str = Field(pattern=catalog.Code)


def sign(conn,code,body,actor):
    # Holding the shared reader lock lets a concurrent quarantine finish first,
    # so a judgement invalidated by isolation can never be signed as current.
    db.shared_lock(conn)
    movement=movements.open_item(conn,code)
    model=assessments.current(conn,body.assessment)
    observation=scans.get(conn,model["scan"])
    if observation["movement"]!=code or observation["lane"]!=movement["to_lane"]:
        raise DomainError(409,"Scanner decision references another roster or destination")
    if scans.isolated(conn,observation["code"]):
        raise DomainError(409,"Scan is isolated pending a clean rescan")
    if scans.movement_held(conn,code):
        raise DomainError(409,"Tray is held until it is rescanned or enough clean references remain")
    state="auto_fit"
    if model["verdict"]["anomalous"]:
        manual.require(conn,code,observation["code"],actor)
        state="manual_check"
    conn.execute("UPDATE movements SET phase='received' WHERE code=%s",(code,))
    # An implicated receipt keeps its investigation flag as history; only a
    # clean receipt is retired to 'superseded' when a newer one takes over.
    conn.execute(
        "UPDATE route_receipts SET status='superseded' "
        "WHERE movement=%s AND status IN ('active','superseded')",
        (code,),
    )
    return conn.execute(
        "INSERT INTO route_receipts(movement,assessment,confirmed_by,document,verification,status) "
        "VALUES(%s,%s,%s,%s,%s,'active') RETURNING *",
        (code,body.assessment,actor,body.document,state),
    ).fetchone()


def detail(conn,code):
    row=conn.execute(
        "SELECT * FROM route_receipts WHERE movement=%s ORDER BY id DESC LIMIT 1",(code,)
    ).fetchone()
    if row is None:
        raise DomainError(404,"Confirmed tray receipt not found")
    return row


def history(conn,code):
    current=detail(conn,code)
    return {
        "current":current,
        "receipts":conn.execute(
            "SELECT * FROM route_receipts WHERE movement=%s ORDER BY id DESC",(code,)
        ).fetchall(),
    }


def hold(conn,quarantine,invalidated_ids,reason):
    """Flag receipts built on invalidated evidence; their signed basis stays readable."""
    if not invalidated_ids:
        return []
    rows=conn.execute(
        "SELECT * FROM route_receipts WHERE assessment=ANY(%s) AND status='active' "
        "ORDER BY movement,id",(invalidated_ids,),
    ).fetchall()
    for row in rows:
        conn.execute(
            "UPDATE route_receipts SET status='pending_investigation',quarantine=%s,status_reason=%s "
            "WHERE id=%s",(quarantine,reason,row["id"]),
        )
        # The tray returns to the roster so its rescan and re-sign are allowed.
        conn.execute("UPDATE movements SET phase='listed' WHERE code=%s",(row["movement"],))
    return rows
