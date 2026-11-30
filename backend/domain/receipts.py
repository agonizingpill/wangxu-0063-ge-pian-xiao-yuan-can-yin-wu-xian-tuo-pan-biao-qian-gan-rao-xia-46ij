"""Confirm receipt only from an in-scope scan or its physical recheck."""
from pydantic import BaseModel, Field

from core.errors import DomainError
from domain import assessments,catalog,manual,movements,scans


class Receipt(BaseModel):
    assessment: int = Field(gt=0)
    document: str = Field(pattern=catalog.Code)


def sign(conn,code,body,actor):
    movement=movements.open_item(conn,code)
    model=assessments.get(conn,body.assessment)
    observation=scans.get(conn,model["scan"])
    if observation["movement"]!=code or observation["lane"]!=movement["to_lane"]:
        raise DomainError(409,"Scanner decision references another roster or destination")
    state="auto_fit"
    if model["verdict"]["anomalous"]:
        manual.require(conn,code,observation["code"],actor)
        state="manual_check"
    conn.execute("UPDATE movements SET phase='received' WHERE code=%s",(code,))
    return conn.execute(
        "INSERT INTO route_receipts(movement,assessment,confirmed_by,document,verification) VALUES(%s,%s,%s,%s,%s) RETURNING *",
        (code,body.assessment,actor,body.document,state),
    ).fetchone()


def detail(conn,code):
    row=conn.execute("SELECT * FROM route_receipts WHERE movement=%s",(code,)).fetchone()
    if row is None:
        raise DomainError(404,"Confirmed tray receipt not found")
    return row
