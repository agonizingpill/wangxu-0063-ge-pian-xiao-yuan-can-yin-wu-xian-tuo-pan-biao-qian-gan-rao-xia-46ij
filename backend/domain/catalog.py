"""Record physical cafeteria lanes and named tray marks."""
from pydantic import BaseModel, Field

from core.errors import DomainError

Code = r"^[A-Z0-9-]{3,30}$"


class Tray(BaseModel):
    code: str = Field(pattern=Code)
    tag: str = Field(pattern=Code)
    tray_class: str = Field(pattern=r"^[a-z]{3,15}$")


def tray(conn, code):
    record=conn.execute("SELECT * FROM trays WHERE code=%s",(code,)).fetchone()
    if record is None:
        raise DomainError(404,"Tray barcode is not registered")
    return record


def lane(conn, code):
    record=conn.execute("SELECT * FROM lanes WHERE code=%s",(code,)).fetchone()
    if record is None:
        raise DomainError(404,"Cafeteria lane is unknown")
    return record


def register(conn, body):
    return conn.execute("INSERT INTO trays VALUES(%s,%s,%s) RETURNING *", (body.code,body.tag,body.tray_class)).fetchone()
