"""API v1 router aggregating all endpoints."""

from fastapi import APIRouter
from app.api.v1.endpoints import health, keys, pipeline

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(keys.router)
api_router.include_router(pipeline.router)
