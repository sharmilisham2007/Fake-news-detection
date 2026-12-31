"""Aggregate /api/v1 routers."""

from fastapi import APIRouter

from app.api.v1 import admin, analyses, auth, dashboard, health, reports

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(analyses.router)
api_router.include_router(reports.router)
api_router.include_router(dashboard.router)
api_router.include_router(admin.router)
