"""Retain read-only captured evidence for the exact roster and hand-off lane."""
from core.errors import DomainError
from domain import catalog,movements


def record(conn, movement, data):
    handoff=movements.open_item(conn,movement)
    tray=catalog.tray(conn,handoff["tray"])
    if handoff["to_lane"]!=data.lane or tray["tag"]!=data.tag:
        raise DomainError(409,"Readback must match the current tray barcode and destination lane")
    return conn.execute(
        "INSERT INTO scans VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *",
        (data.code,movement,data.lane,data.tag,data.receiver_key,data.polls,
         data.successes,data.elapsed_gap,data.variation),
    ).fetchone()


def get(conn,code):
    row=conn.execute("SELECT * FROM scans WHERE code=%s",(code,)).fetchone()
    if row is None:
        raise DomainError(404,"RFID read summary not found")
    return row


def bench(conn,item):
    return conn.execute(
        "INSERT INTO healthy_readings VALUES(%s,%s,%s,%s,%s,%s) RETURNING *",
        (item.code,item.lane,item.polls,item.successes,item.elapsed_gap,item.variation),
    ).fetchone()
