"""
Test suite for IPC -> BNS Version Checker endpoint.
"""

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_version_checker_ipc_302():
    response = client.post("/api/version-checker", json={"query_or_section": "IPC Section 302 and IPC 304A"})
    assert response.status_code == 200
    data = response.json()
    assert data["detected_ipc_count"] >= 2
    
    sections = [m["ipc_section"] for m in data["mappings"]]
    assert "IPC Section 302" in sections
    assert "IPC Section 304A" in sections

def test_version_checker_no_ipc():
    response = client.post("/api/version-checker", json={"query_or_section": "Section 106 BNS 2023"})
    assert response.status_code == 200
    data = response.json()
    assert data["detected_ipc_count"] == 0
