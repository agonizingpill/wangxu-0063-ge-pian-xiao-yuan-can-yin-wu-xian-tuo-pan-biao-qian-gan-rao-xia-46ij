"""Schedule an offline hand-off only across lanes in the tray's real class."""
from pydantic import BaseModel, Field

from core.errors import DomainError
from domain import catalog


class Movement(BaseModel):
    code: str = Field(pattern=catalog.Code)
    tray: str = Field(pattern=catalog.Code)
    from_lane: str = Field(pattern=catalog.Code)
    to_lane: str = Field(pattern=catalog.Code)
    roster_cycle: str = Field(pattern=catalog.Code)


def add(conn, data):
    item=catalog.tray(conn,data.tray)
    dest=catalog.lane(conn,data.to_lane)
    start=catalog.lane(conn,data.from_lane)
    if data.to_lane==data.from_lane or {dest["tray_class"],start["tray_class"]}!={item["tray_class"]}:
        raise DomainError(409,"Both hand-off lanes must follow the physical tray class boundary")
    return conn.execute(
        "INSERT INTO movements(code,tray,from_lane,to_lane,roster_cycle) VALUES(%s,%s,%s,%s,%s) RETURNING *",
        (data.code,data.tray,data.from_lane,data.to_lane,data.roster_cycle),
    ).fetchone()


def get(conn,code,*,lock=False):
    row=conn.execute("SELECT * FROM movements WHERE code=%s"+(" FOR UPDATE" if lock else ""), (code,)).fetchone()
    if row is None:
        raise DomainError(404,"Tray roster handoff not found")
    return row


def open_item(conn,code):
    row=get(conn,code,lock=True)
    if row["phase"]!="listed":
        raise DomainError(409,"Received tray handoff is sealed")
    return row


def reopen(conn,codes):
    """Return affected hand-offs to the roster so a tray can be rescanned."""
    if codes:
        conn.execute(
            "UPDATE movements SET phase='listed' WHERE code=ANY(%s) AND phase<>'listed'",
            (list(codes),),
        )
