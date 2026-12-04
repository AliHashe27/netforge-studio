"""
Full Platform Integration Test Suite
Validates Auth, Device Management, Config Templates, Safe Deployment,
Drift Detection, Compliance Policies, and the Predictive Health Engine.
"""

import sys
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

# Add project root to path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from backend.app.main import app, seed_database

# Initialize database
seed_database()
client = TestClient(app)


@pytest.fixture(scope="module")
def admin_token():
    """Authenticates as default admin and returns bearer token."""
    res = client.post(
        "/api/auth/login",
        data={"username": "admin", "password": "cisco123"}
    )
    assert res.status_code == 200, f"Login failed: {res.text}"
    data = res.json()
    assert "access_token" in data
    return data["access_token"]


def test_auth_login_invalid():
    """Verify that bad credentials are rejected."""
    res = client.post(
        "/api/auth/login",
        data={"username": "admin", "password": "wrongpassword"}
    )
    assert res.status_code == 400


def test_list_10_cisco_devices():
    """Verify that Cisco devices are seeded and listed."""
    res = client.get("/api/devices")
    assert res.status_code == 200
    devices = res.json()
    assert len(devices) >= 10
    names = [d["name"] for d in devices]
    for dev in ["R1", "R2", "SW1", "SW2", "SW3", "SW4", "SW5", "SW6", "SW7", "SW8"]:
        assert dev in names


def test_device_test_connection(admin_token):
    """Test device connectivity via REST endpoint."""
    res = client.post(
        "/api/devices/1/test",
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert res.status_code == 200
    data = res.json()
    assert data["device_name"] == "R1"
    assert "latency_ms" in data


def test_generate_vlan_configuration():
    """Verify Jinja2 template rendering."""
    res = client.post(
        "/api/configurations/generate",
        json={
            "template_name": "vlan_config.j2",
            "variables": {
                "vlans": [
                    {"id": 10, "name": "HR"},
                    {"id": 20, "name": "IT"},
                    {"id": 30, "name": "SALES"}
                ]
            }
        }
    )
    assert res.status_code == 200
    data = res.json()
    cfg = data["generated_config"]
    assert "vlan 10" in cfg
    assert "name HR" in cfg
    assert "vlan 20" in cfg
    assert "name IT" in cfg
    assert "vlan 30" in cfg
    assert "name SALES" in cfg


def test_safe_deploy_requires_confirmation(admin_token):
    """Verify that safe deployment rejects unconfirmed submissions."""
    res = client.post(
        "/api/configurations/deploy",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "device_id": 4,
            "config_commands": "vlan 99\n name DEMO\n",
            "confirm": False
        }
    )
    assert res.status_code == 400
    assert "confirmation required" in res.json()["detail"].lower()


def test_safe_deploy_execution(admin_token):
    """Verify confirmed deployment creates pre/post backups."""
    res = client.post(
        "/api/configurations/deploy",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "device_id": 4,
            "config_commands": "vlan 99\n name DEMO_VLAN\n",
            "confirm": True
        }
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "SUCCESS"
    assert "pre_backup_commit" in data
    assert "post_backup_commit" in data


def test_drift_scan(admin_token):
    """Verify drift scan across devices."""
    res = client.post(
        "/api/drift/scan",
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert res.status_code == 200
    data = res.json()
    assert data["total_devices_scanned"] >= 10


def test_compliance_scan(admin_token):
    """Verify compliance policy evaluation."""
    res = client.post(
        "/api/compliance/scan",
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert res.status_code == 200
    
    # Check results list
    res_list = client.get("/api/compliance")
    assert res_list.status_code == 200
    items = res_list.json()
    assert len(items) > 0
    statuses = [item["status"] for item in items]
    assert "PASS" in statuses


def test_demo_predictive_incident(admin_token):
    """
    Test the graduation demo predictive scenario:
    Simulates telemetry degradation on SW04 and verifies explainable High Risk prediction.
    """
    res = client.post(
        "/api/demo/trigger-incident",
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "INCIDENT_TRIGGERED"
    assert data["device"] == "SW4"
    assert data["risk_score"] >= 60, f"Expected High Risk score (>=60), got: {data['risk_score']}"
    assert data["risk_level"] in ("HIGH", "CRITICAL")
    assert len(data["reasons"]) > 0
    assert "SW4" in data["recommendation"]


def test_live_monitoring_endpoint():
    """Verify live monitoring telemetry view."""
    res = client.get("/api/monitoring/live")
    assert res.status_code == 200
    data = res.json()
    assert len(data) >= 10
    sw4 = next(d for d in data if d["name"] == "SW4")
    assert sw4["risk_score"] >= 60


def test_audit_logs():
    """Verify audit logs are recorded."""
    res = client.get("/api/audit-logs")
    assert res.status_code == 200
    logs = res.json()
    assert len(logs) > 0
    actions = [log["action"] for log in logs]
    assert "LOGIN" in actions
