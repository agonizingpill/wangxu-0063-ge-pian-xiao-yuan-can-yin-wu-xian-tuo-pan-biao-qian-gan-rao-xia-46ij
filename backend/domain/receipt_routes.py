"""Recheck a flagged reading and sign the real cafeteria handover."""
from fastapi import APIRouter, Depends
from core.access import allow
from core.db import transaction
from domain import manual,receipts

router=APIRouter(prefix="/movements",tags=["Physical custody"])


@router.post("/{code}/manual",status_code=201)
def check(code:str,body:manual.ManualCheck,actor=Depends(allow("operator","admin"))):
    with transaction() as conn:
        return manual.register(conn,code,body,actor["username"])


@router.post("/{code}/receipt",status_code=201)
def issue(code:str,body:receipts.Receipt,actor=Depends(allow("admin"))):
    with transaction() as conn:
        return receipts.sign(conn,code,body,actor["username"])


@router.get("/{code}/receipt")
def detail(code:str,_actor=Depends(allow())):
    with transaction() as conn:
        return receipts.detail(conn,code)


@router.get("/{code}/receipts")
def receipts_log(code:str,_actor=Depends(allow())):
    with transaction() as conn:
        return receipts.history(conn,code)
