"""
Unit and Integration Tests for Interactive Packet Tracer Simulation Engine
Tests link validation, media type checking, subnet mismatch detection, and ICMP Ping PDU simulation.
"""

import pytest
from fastapi.testclient import TestClient
from backend.app.main import app, seed_database

seed_database(include_sample_topology=True)
client = TestClient(app)


@pytest.fixture(scope="module")
def admin_token():
    res = client.post(
        "/api/auth/login",
        data={"username": "admin", "password": "cisco123"},
        headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    return res.json()["access_token"]


def test_get_topology_canvas():
    """Verify topology canvas returns nodes and active links."""
    res = client.get("/api/topology/canvas")
    assert res.status_code == 200
    data = res.json()
    assert "nodes" in data
    assert "links" in data
    assert len(data["nodes"]) >= 10
    assert len(data["links"]) >= 7


def test_link_validation_duplicate_port(admin_token):
    """Verify connecting to an already occupied port is rejected."""
    # R1 Gi0/0 is already connected to R2 Gi0/0
    res = client.get("/api/topology/canvas")
    canvas = res.json()
    r1 = next(n for n in canvas["nodes"] if n["name"] == "R1")
    sw3 = next(n for n in canvas["nodes"] if n["name"] == "SW3")

    link_res = client.post(
        "/api/topology/link",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "source_device_id": r1["id"],
            "source_port": "GigabitEthernet0/0",  # already used
            "target_device_id": sw3["id"],
            "target_port": "FastEthernet0/24",
            "cable_type": "straight_through"
        }
    )
    assert link_res.status_code == 400
    assert "already connected" in link_res.json()["detail"]


def test_link_validation_media_mismatch(admin_token):
    """Verify connecting Ethernet port with Serial cable is flagged as error."""
    res = client.get("/api/topology/canvas")
    canvas = res.json()
    sw3 = next(n for n in canvas["nodes"] if n["name"] == "SW3")
    sw4 = next(n for n in canvas["nodes"] if n["name"] == "SW4")

    # Pick ports not currently connected
    used_ports = set()
    for l in canvas["links"]:
        if l["source_id"] == sw3["id"]:
            used_ports.add(l["source_port"])
        if l["target_id"] == sw3["id"]:
            used_ports.add(l["target_port"])

    port_to_use = next(p for p in sw3["ports"] if p not in used_ports and "FastEthernet" in p)

    link_res = client.post(
        "/api/topology/link",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "source_device_id": sw3["id"],
            "source_port": port_to_use,
            "target_device_id": sw4["id"],
            "target_port": "FastEthernet0/22",
            "cable_type": "serial"  # Serial cable on FastEthernet!
        }
    )
    assert link_res.status_code == 200
    data = link_res.json()
    assert data["link"]["status"] == "ERROR"
    assert "Serial" in data["link"]["error_reason"]

    # Cleanup link
    link_id = data["link"]["id"]
    client.delete(f"/api/topology/link/{link_id}", headers={"Authorization": f"Bearer {admin_token}"})


def test_ping_simulation_successful(admin_token):
    """Verify ICMP ping simulation traverses connected path successfully."""
    res = client.get("/api/topology/canvas")
    canvas = res.json()
    r1 = next(n for n in canvas["nodes"] if n["name"] == "R1")
    r2 = next(n for n in canvas["nodes"] if n["name"] == "R2")

    ping_res = client.post(
        "/api/topology/ping",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"source_id": r1["id"], "target_id": r2["id"]}
    )
    assert ping_res.status_code == 200
    data = ping_res.json()
    assert data["success"] is True
    assert data["status"] == "SUCCESS"
    assert len(data["path"]) >= 2
    assert len(data["packets"]) > 0


def test_ping_simulation_unreachable(admin_token):
    """Verify ping fails when no physical path exists."""
    import time
    unique_name = f"ISO_{int(time.time() * 1000) % 100000}"
    # Create an isolated PC
    create_res = client.post(
        "/api/devices/custom",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "name": unique_name,
            "ip": "10.99.99.10",
            "device_type": "pc",
            "role": "End Device PC",
            "port": 22,
            "group_name": "access",
            "config_options": {}
        }
    )
    assert create_res.status_code == 200
    isolated_id = create_res.json()["device_id"]

    res = client.get("/api/topology/canvas")
    canvas = res.json()
    r1 = next(n for n in canvas["nodes"] if n["name"] == "R1")

    ping_res = client.post(
        "/api/topology/ping",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"source_id": isolated_id, "target_id": r1["id"]}
    )
    assert ping_res.status_code == 200
    data = ping_res.json()
    assert data["success"] is False
    assert data["status"] == "FAILED"
    assert "No cable connection path exists" in data["message"]

    # Cleanup isolated device
    client.delete(f"/api/devices/{isolated_id}", headers={"Authorization": f"Bearer {admin_token}"})
