"""Compose cafeteria roster, captured evidence, and physical handoff."""
from fastapi import APIRouter
from domain import catalog_routes,receipt_routes,scan_routes

router=APIRouter()
for group in (catalog_routes,scan_routes,receipt_routes):
    router.include_router(group.router)
