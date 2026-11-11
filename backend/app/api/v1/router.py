"""Aggregate v1 router."""

from fastapi import APIRouter

from app.api.v1 import albaranes, auth

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(albaranes.router)
