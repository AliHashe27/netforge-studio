"""
GNS3 Live Integration & Legacy Export Removal Tests
Verifies:
1. Legacy /api/export/gns3 and /api/export/packet-tracer return 404 (removed).
2. /api/export/pkt returns 200 OK with valid .pkt bytes.
3. /api/gns3/status handles offline GNS3 gracefully.
4. /api/gns3/settings and /api/gns3/sync work cleanly against a mocked GNS3 v2 server.
"""

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch
import httpx
from fastapi.testclient import TestClient
from pkt_core import decode_bytes

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from backend.app.main import app, seed_database

seed_database()
client = TestClient(app)


def _get_admin_headers():
    res = client.post("/api/auth/login", data={"username": "admin", "password": "cisco123"})
    assert res.status_code == 200
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_removed_exports_return_404():
    """Verify legacy .gns3 and PT Kit .zip export endpoints are removed."""
    assert client.get("/api/export/gns3").status_code == 404
    assert client.get("/api/export/packet-tracer").status_code == 404


def test_pkt_export_still_returns_200():
    """Verify native .pkt export endpoint remains active and valid."""
    res = client.get("/api/export/pkt")
    assert res.status_code == 200
    assert "netforge_topology.pkt" in res.headers.get("content-disposition", "")
    container = decode_bytes(res.content, "pkt")
    assert b"<VERSION>9.0.0.0810</VERSION>" in container.xml


def test_gns3_status_offline_graceful():
    """Verify /api/gns3/status returns connected=False gracefully when GNS3 is unreachable."""
    with patch("backend.app.services.gns3_service.httpx.Client") as mock_client_cls:
        mock_client = MagicMock()
        mock_client.__enter__.return_value = mock_client
        mock_client.get.side_effect = httpx.ConnectError("Connection refused")
        mock_client_cls.return_value = mock_client

        res = client.get("/api/gns3/status")
        assert res.status_code == 200
        data = res.json()
        assert data["connected"] is False
        assert "unreachable" in data["message"].lower()


def test_gns3_settings_and_sync_mocked(tmp_path):
    """Verify /api/gns3/settings and /api/gns3/sync against a mocked GNS3 REST API v2 server."""
    headers = _get_admin_headers()

    created_nodes = []
    created_links = []
    started_projects = []

    def fake_get(path, **kwargs):
        resp = MagicMock()
        resp.status_code = 200
        resp.raise_for_status.return_value = None
        if path == "/v2/version":
            resp.json.return_value = {"version": "2.2.49", "local": True}
        elif path == "/v2/templates":
            resp.json.return_value = [
                {"template_id": "tpl-c7200", "name": "c7200", "template_type": "dynamips", "category": "router", "platform": "c7200"}
            ]
        elif path == "/v2/projects":
            resp.json.return_value = [{"project_id": "proj-1", "name": "NetForge_Test"}]
        else:
            resp.json.return_value = {}
        return resp

    def fake_post(path, json=None, **kwargs):
        resp = MagicMock()
        resp.status_code = 201
        resp.raise_for_status.return_value = None
        if path == "/v2/projects":
            resp.json.return_value = {"project_id": "proj-123", "name": (json or {}).get("name", "NetForge")}
        elif path == "/v2/projects/proj-123/nodes":
            idx = len(created_nodes) + 1
            created_nodes.append(json)
            resp.json.return_value = {
                "node_id": f"node-{idx}",
                "console_host": "127.0.0.1",
                "console": 5000 + idx,
                "console_type": "telnet",
            }
        elif path == "/v2/projects/proj-123/links":
            created_links.append(json)
            resp.json.return_value = {"link_id": f"link-{len(created_links)}"}
        elif path == "/v2/projects/proj-123/nodes/start":
            resp.status_code = 204
            started_projects.append("proj-123")
            resp.json.return_value = {}
        else:
            resp.json.return_value = {}
        return resp

    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.get.side_effect = fake_get
    mock_client.post.side_effect = fake_post

    temp_env = tmp_path / ".env"
    with patch("backend.app.services.gns3_service.ENV_FILE", temp_env), \
         patch("backend.app.services.gns3_service.httpx.Client", return_value=mock_client):

        s_res = client.post(
            "/api/gns3/settings",
            headers=headers,
            json={"server_url": "http://127.0.0.1:3080", "username": "", "password": ""},
        )
        assert s_res.status_code == 200
        s_data = s_res.json()
        assert s_data["connected"] is True
        assert s_data["version"] == "2.2.49"

        sync_res = client.post(
            "/api/gns3/sync",
            headers=headers,
            json={"project_name": "NetForge_Mock_Lab", "auto_start": True},
        )
        assert sync_res.status_code == 200
        sync_data = sync_res.json()
        assert sync_data["status"] == "SUCCESS"
        assert sync_data["project_id"] == "proj-123"
        assert sync_data["nodes_created"] == len(created_nodes) and len(created_nodes) >= 10
        assert sync_data["links_created"] == len(created_links) and len(created_links) >= 7
        assert sync_data["started"] is True
        assert "proj-123" in started_projects
