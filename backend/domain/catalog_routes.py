"""Read lane scopes, list trays, and record a transfer roster."""
from fastapi import APIRouter, Depends
from core.access import allow
from core.db import transaction
from domain import catalog,movements

router=APIRouter(tags=["Cafeteria transfer"])


@router.get("/lanes")
def lanes(_actor=Depends(allow())):
    with transaction() as conn:
        return conn.execute("SELECT * FROM lanes ORDER BY code").fetchall()


@router.post("/trays",status_code=201)
def tray(body:catalog.Tray,_actor=Depends(allow("admin"))):
    with transaction() as conn:
        return catalog.register(conn,body)


@router.post("/movements",status_code=201)
def register(body:movements.Movement,_actor=Depends(allow("operator","admin"))):
    with transaction() as conn:
        return movements.add(conn,body)


@router.get("/movements/{code}")
def detail(code:str,_actor=Depends(allow())):
    with transaction() as conn:
        return movements.get(conn,code)
