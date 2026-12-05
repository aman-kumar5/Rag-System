"""
API Route: routes_version.py

Implements IPC -> BNS 2023 Legal Version Checker endpoint:
- POST /api/version-checker
"""

import logging
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.ml.ipc_bns_mapper import IPCtoBNSMapper
from app.schemas.common import Disclaimer, DEFAULT_DISCLAIMER

logger = logging.getLogger(__name__)

router = APIRouter()
mapper = IPCtoBNSMapper()

class VersionCheckRequest(BaseModel):
    query_or_section: str

class VersionCheckResult(BaseModel):
    ipc_section: str
    bns_section: str
    title: str
    chapter: str
    status: str
    note: str

class VersionCheckResponse(BaseModel):
    detected_ipc_count: int
    mappings: list[VersionCheckResult]
    disclaimer: Disclaimer

@router.post("/version-checker", response_model=VersionCheckResponse)
async def check_legal_version(req: VersionCheckRequest):
    if not req.query_or_section or len(req.query_or_section.strip()) < 2:
        raise HTTPException(status_code=400, detail="Query or section text cannot be empty.")

    results = mapper.check_version(req.query_or_section.strip())

    # Format output items
    mappings = [
        VersionCheckResult(
            ipc_section=r["ipc_section"],
            bns_section=r["bns_section"],
            title=r["title"],
            chapter=r["chapter"],
            status=r["status"],
            note=r["note"]
        ) for r in results
    ]

    return VersionCheckResponse(
        detected_ipc_count=len(mappings),
        mappings=mappings,
        disclaimer=DEFAULT_DISCLAIMER
    )
