"""Collect a physical mark read at the registered destination desk."""
from pydantic import BaseModel, Field

from core.errors import DomainError
from domain import catalog,movements,scans


class ManualCheck(BaseModel):
    scan: str = Field(pattern=catalog.Code)
    physical_stamp: str = Field(pattern=catalog.Code)
    verified_tag: str = Field(pattern=catalog.Code)
    lane: str = Field(pattern=catalog.Code)


def register(conn,code,body,actor):
    movement=movements.open_item(conn,code)
    actual=scans.get(conn,body.scan)
    tray=catalog.tray(conn,movement["tray"])
    if actual["movement"]!=code or actual["tag"]!=body.verified_tag or tray["tag"]!=body.verified_tag or body.lane!=movement["to_lane"]:
        raise DomainError(409,"Physical recheck did not match this movement, tag and desk")
    return conn.execute(
        "INSERT INTO manual_reads VALUES(%s,%s,%s,%s,%s,%s) RETURNING *",
        (code,body.scan,body.physical_stamp,body.verified_tag,body.lane,actor),
    ).fetchone()


def require(conn,move,actual,reviewer):
    record=conn.execute("SELECT * FROM manual_reads WHERE movement=%s AND scan=%s",(move,actual)).fetchone()
    if not record or record["recorded_by"]==reviewer:
        raise DomainError(409,"Flagged scan needs a separate physical desk recheck before receipt")
