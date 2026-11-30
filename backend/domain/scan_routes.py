"""Load isolated scan summaries and retrieve asynchronous model evidence."""
from fastapi import APIRouter, Depends
from core.access import allow
from core.db import transaction
from core.jobs import enqueue
from domain import assessments,reading_metrics,scans

router=APIRouter(tags=["Scanner log analysis"])


@router.post("/healthy-readings",status_code=201)
def add_reference(body:reading_metrics.History,_actor=Depends(allow("admin"))):
    with transaction() as conn:
        return scans.bench(conn,body)


@router.post("/movements/{code}/scans",status_code=201)
def ingest(code:str,body:reading_metrics.Scan,_actor=Depends(allow("operator","admin"))):
    with transaction() as conn:
        return scans.record(conn,code,body)


@router.get("/scans/{code}")
def metrics(code:str,_actor=Depends(allow())):
    with transaction() as conn:
        return scans.get(conn,code)


@router.post("/scans/{code}/screen",status_code=202)
def submit(code:str,_actor=Depends(allow("operator","admin"))):
    with transaction() as conn:
        scans.get(conn,code)
        return enqueue(conn,"classify_scan",{"scan":code})


@router.get("/assessments/{ident}")
def detail(ident:int,_actor=Depends(allow())):
    with transaction() as conn:
        return assessments.get(conn,ident)
