"""Declare and inspect reader-head quarantines."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import quarantine

router=APIRouter(prefix="/quarantines",tags=["Reader quarantine"])


@router.post("",status_code=201)
def declare(body:quarantine.Report,actor=Depends(allow("admin"))):
    with transaction() as conn:
        return quarantine.declare(conn,body,actor["username"])


@router.get("/{ident}")
def detail(ident:int,_actor=Depends(allow())):
    with transaction() as conn:
        return quarantine.detail(conn,ident)
