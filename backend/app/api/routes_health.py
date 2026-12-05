from fastapi import APIRouter
from app.db.session import engine
from sqlalchemy import text
from app.retrieval.chroma_store import ChromaStore

router = APIRouter()

@router.get("/health")
async def health_check():
    db_status = "ok"
    chroma_status = "ok"
    
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"
        
    try:
        cs = ChromaStore()
        if cs.bns_collection is None:
            chroma_status = "degraded"
    except Exception:
        chroma_status = "error"
        
    overall = "healthy" if db_status == "ok" and chroma_status in ("ok", "degraded") else "unhealthy"
    return {
        "status": overall,
        "version": "0.1.0",
        "components": {
            "database": db_status,
            "chroma": chroma_status
        }
    }
