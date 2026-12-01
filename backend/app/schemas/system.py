"""Pydantic schemas for system health and architecture status endpoints."""

from datetime import datetime
from typing import List

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Live backend and database connectivity status."""

    status: str
    app_name: str
    version: str
    environment: str
    database_backend: str
    database_connected: bool
    timestamp_utc: datetime


class PhaseStatus(BaseModel):
    """Development phase status summary."""

    phase: int
    name: str
    status: str


class SystemInfoResponse(BaseModel):
    """Architecture and phase readiness metadata (no synthetic market data)."""

    app_name: str
    current_phase: int
    data_integrity_policy: str
    supported_markets: List[str]
    planned_models: List[str]
    phases: List[PhaseStatus]
