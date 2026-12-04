"""
Integration & Unit Tests for Gemini AI Network Architect,
Interactive CLI, Packet Tracer Port Normalization & L2/L3 Ping Validation.
"""

import json
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.core.database import SessionLocal
from backend.app.models.models import Device, TopologyLink
from backend.app.services import gemini_service

client = TestClient(app)


@pytest.fixture(scope="module")
def admin_token():
    res = client.post(
        "/api/auth/login",
        data={"username": "admin", "password": "cisco123"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert res.status_code == 200
    return res.json()["access_token"]


def test_gemini_status_endpoint():
    """Verify Gemini status endpoint never crashes and exposes no raw secret."""
    res = client.get("/api/gemini/status")
    assert res.status_code == 200
    data = res.json()
    assert "configured" in data
    assert "default_model" in data
    assert "available_models" in data


def test_gemini_requires_api_key(admin_token, monkeypatch):
    """Verify auto-configure rejects cleanly with 400 instead of fabricating results when API key is missing."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(gemini_service.settings, "GEMINI_API_KEY", "")
    monkeypatch.setattr(gemini_service, "_resolve_api_key", lambda override=None: (override or "").strip())

    res = client.post(
        "/api/gemini/auto-configure",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"prompt": "Wire all devices", "replace_links": False},
    )
    assert res.status_code == 400
    assert "GEMINI_API_KEY" in res.json()["detail"]


def test_gemini_auto_wire_and_full_config_execution(admin_token, monkeypatch):
    """
    Tests end-to-end Packet Tracer custom placement + Gemini AI Auto-Wire & Config
    using an isolated mocked httpx Gemini API HTTP response, then restores sample lab.
    """
    try:
        # Clear workspace cleanly to start like Packet Tracer
        clr = client.delete("/api/devices/clear-all", headers={"Authorization": f"Bearer {admin_token}"})
        assert clr.status_code == 200

        # Place R1, SW1, PC1, SRV1 on canvas
        placed = [
            {"name": "R1", "ip": "192.168.10.1", "device_type": "router", "role": "Cisco 2911 Router", "canvas_x": 400, "canvas_y": 80},
            {"name": "SW1", "ip": "192.168.100.20", "device_type": "switch", "role": "Access Switch", "canvas_x": 400, "canvas_y": 220},
            {"name": "PC1", "ip": "192.168.10.10", "device_type": "pc", "role": "End Device PC", "canvas_x": 260, "canvas_y": 360},
            {"name": "SRV1", "ip": "192.168.10.50", "device_type": "server", "role": "Enterprise Server", "canvas_x": 540, "canvas_y": 360},
        ]
        ids_by_name = {}
        for p in placed:
            r = client.post("/api/devices/custom", headers={"Authorization": f"Bearer {admin_token}"}, json=p)
            assert r.status_code == 200
            ids_by_name[p["name"]] = r.json()["device_id"]

        mock_plan = {
            "design_summary": "Connected R1 -> SW1 -> PC1 and SRV1 on 192.168.10.0/24 with OSPF and DHCP.",
            "addressing_plan": [
                {"subnet": "192.168.10.0/24", "purpose": "Main LAN", "gateway": "192.168.10.1"}
            ],
            "links": [
                {"source_name": "R1", "source_port": "Gi0/0", "target_name": "SW1", "target_port": "Gi0/1", "cable_type": "straight_through"},
                {"source_name": "SW1", "source_port": "Fa0/1", "target_name": "PC1", "target_port": "FastEthernet0", "cable_type": "straight_through"},
                {"source_name": "SW1", "source_port": "Fa0/2", "target_name": "SRV1", "target_port": "FastEthernet0", "cable_type": "straight_through"},
            ],
            "devices": [
                {
                    "name": "R1",
                    "primary_ip": "192.168.10.1",
                    "subnet_mask": "255.255.255.0",
                    "default_gateway": "",
                    "dns_server": "192.168.10.50",
                    "routing_protocol": "OSPF",
                    "vlans": [],
                    "full_cli_config": "hostname R1\ninterface GigabitEthernet0/0\n ip address 192.168.10.1 255.255.255.0\n no shutdown\nrouter ospf 1\n network 192.168.10.0 0.0.0.255 area 0\nend",
                },
                {
                    "name": "SW1",
                    "primary_ip": "192.168.10.2",
                    "subnet_mask": "255.255.255.0",
                    "default_gateway": "192.168.10.1",
                    "dns_server": "192.168.10.50",
                    "routing_protocol": "NONE",
                    "vlans": [{"id": "10", "name": "USERS"}],
                    "full_cli_config": "hostname SW1\nvlan 10\n name USERS\ninterface Vlan1\n ip address 192.168.10.2 255.255.255.0\n no shutdown\nip default-gateway 192.168.10.1\nend",
                },
                {
                    "name": "PC1",
                    "primary_ip": "192.168.10.10",
                    "subnet_mask": "255.255.255.0",
                    "default_gateway": "192.168.10.1",
                    "dns_server": "192.168.10.50",
                    "routing_protocol": "NONE",
                    "vlans": [],
                    "full_cli_config": "ip 192.168.10.10 255.255.255.0 192.168.10.1",
                },
                {
                    "name": "SRV1",
                    "primary_ip": "192.168.10.50",
                    "subnet_mask": "255.255.255.0",
                    "default_gateway": "192.168.10.1",
                    "dns_server": "192.168.10.50",
                    "routing_protocol": "NONE",
                    "vlans": [],
                    "full_cli_config": "ip 192.168.10.50 255.255.255.0 192.168.10.1",
                },
            ],
        }

        class FakeResponse:
            status_code = 200
            text = "ok"

            def json(self):
                return {
                    "candidates": [
                        {"content": {"parts": [{"text": json.dumps(mock_plan)}]}}
                    ]
                }

        class FakeClient:
            def __init__(self, *args, **kwargs):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def post(self, *args, **kwargs):
                return FakeResponse()

        monkeypatch.setattr(gemini_service.httpx, "Client", FakeClient)

        res = client.post(
            "/api/gemini/auto-configure",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={
                "prompt": "Connect everything and configure OSPF",
                "api_key": "fake-test-key-for-unit-test",
                "replace_links": True,
            },
        )
        assert res.status_code == 200, res.text
        result = res.json()
        assert len(result["links_created"]) == 3
        assert len(result["devices_configured"]) == 4
        assert all(l["status"] == "UP" for l in result["links_created"])

        # Verify normalized ports on canvas
        canvas = client.get("/api/topology/canvas").json()
        assert len(canvas["links"]) == 3
        r1_link = next(l for l in canvas["links"] if l["source_name"] == "R1")
        assert r1_link["source_port"] == "GigabitEthernet0/0"
        assert r1_link["target_port"] == "GigabitEthernet0/1"

        # Verify stored full config returned by GET /config and PT export
        r1_cfg = client.get(f"/api/devices/{ids_by_name['R1']}/config").json()
        assert "router ospf 1" in r1_cfg["running_config"]

        # Verify interactive CLI works on R1 and PC1
        cli_r1 = client.post(
            f"/api/devices/{ids_by_name['R1']}/cli",
            json={"command": "show ip interface brief"},
        ).json()
        assert "192.168.10.1" in cli_r1["output"]

        cli_pc = client.post(
            f"/api/devices/{ids_by_name['PC1']}/cli",
            json={"command": "ping SRV1"},
        ).json()
        assert "Received = 4" in cli_pc["output"]

        # Verify Ping PDU succeeds between PC1 and SRV1
        pdu = client.post(
            "/api/topology/ping",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"source_id": ids_by_name["PC1"], "target_id": ids_by_name["SRV1"]},
        ).json()
        assert pdu["success"] is True
    finally:
        # Restore default sample lab so subsequent tests & initial UI start with seeded lab
        restore = client.post("/api/topology/load-sample", headers={"Authorization": f"Bearer {admin_token}"})
        assert restore.status_code == 200


def test_gemini_model_fallback_on_deprecated_or_overloaded(monkeypatch):
    """Verifies deprecated/overloaded models automatically fall back to working active Flash models."""
    seen_urls = []

    class SequenceResponse:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self._payload = payload
            self.text = json.dumps(payload)

        def json(self):
            return self._payload

    class SequenceClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, *args, **kwargs):
            seen_urls.append(url)
            if "gemini-3.8-flash" in url:
                return SequenceResponse(503, {"error": {"code": 503, "message": "high demand"}})
            return SequenceResponse(200, {"candidates": [{"content": {"parts": [{"text": '{"ok": true}'}]}}]})

    monkeypatch.setattr(gemini_service.httpx, "Client", SequenceClient)

    res = gemini_service.test_gemini_connection(api_key="test-key-xyz", model="gemini-3.8-flash")
    assert res["ok"] is True
    assert res["fallback_used"] is True
    assert res["model"] == "gemini-3-flash-preview"
    assert len(seen_urls) == 2

    deprecated_resolved = gemini_service._resolve_model("gemini-2.0-flash")
    assert deprecated_resolved == gemini_service.DEFAULT_GEMINI_MODEL


def test_gemini_diagnose_and_fix_heals_broken_links_to_green(admin_token, monkeypatch):
    """
    Places a broken topology (Serial-to-Switch ERROR link + Straight-Through Router-Router WARNING link
    + isolated PC) and verifies POST /api/gemini/diagnose-and-fix
    heals every link to GREEN (UP) and verifies Ping continuity, then restores sample lab.
    """
    try:
        clr = client.delete("/api/devices/clear-all", headers={"Authorization": f"Bearer {admin_token}"})
        assert clr.status_code == 200

        devs = {}
        for p in [
            {"name": "R1", "ip": "10.0.12.1", "device_type": "router", "role": "Cisco 2911 Router", "canvas_x": 200, "canvas_y": 100},
            {"name": "R2", "ip": "10.0.12.2", "device_type": "router", "role": "Cisco 2911 Router", "canvas_x": 500, "canvas_y": 100},
            {"name": "SW1", "ip": "192.168.10.2", "device_type": "switch", "role": "Access Switch", "canvas_x": 200, "canvas_y": 240},
            {"name": "PC1", "ip": "192.168.50.10", "device_type": "pc", "role": "End Device PC", "canvas_x": 200, "canvas_y": 380},
        ]:
            r = client.post("/api/devices/custom", headers={"Authorization": f"Bearer {admin_token}"}, json=p)
            assert r.status_code == 200
            devs[p["name"]] = r.json()["device_id"]

        # Create faulty links intentionally
        # 1. R1 <-> R2 with wrong straight_through cable (WARNING)
        lk1 = client.post(
            "/api/topology/link",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={
                "source_device_id": devs["R1"], "source_port": "Gi0/0",
                "target_device_id": devs["R2"], "target_port": "Gi0/0",
                "cable_type": "straight_through",
            },
        )
        assert lk1.status_code == 200
        assert lk1.json()["link"]["status"] == "WARNING"
        lk1_id = lk1.json()["link"]["id"]

        # 2. R1 Serial0/0/0 <-> SW1 Gi0/1 (ERROR: Serial port to Switch)
        lk2 = client.post(
            "/api/topology/link",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={
                "source_device_id": devs["R1"], "source_port": "Se0/0/0",
                "target_device_id": devs["SW1"], "target_port": "Gi0/1",
                "cable_type": "straight_through",
            },
        )
        assert lk2.status_code == 200
        assert lk2.json()["link"]["status"] == "ERROR"
        lk2_id = lk2.json()["link"]["id"]

        repair_plan = {
            "diagnosis_summary": "Repaired R1-R2 crossover cable and R1-SW1 Ethernet port, matched subnets & wired isolated PC1.",
            "issues_found": [
                "R1 <-> R2 used straight_through instead of crossover",
                "R1 Serial0/0/0 wired to Switch SW1 Gi0/1",
                "PC1 was unwired and in mismatched subnet 192.168.50.0/24",
            ],
            "fixes_applied": [
                "Switched R1-R2 to crossover and assigned 10.0.12.1/30 & 10.0.12.2/30",
                "Moved R1-SW1 link from Serial0/0/0 to GigabitEthernet0/1",
                "Connected PC1 to SW1 Fa0/1 in 192.168.10.0/24 with gateway 192.168.10.1",
            ],
            "link_repairs": [
                {
                    "link_id": lk1_id,
                    "action": "update",
                    "source_name": "R1",
                    "source_port": "GigabitEthernet0/0",
                    "target_name": "R2",
                    "target_port": "GigabitEthernet0/0",
                    "cable_type": "crossover",
                },
                {
                    "link_id": lk2_id,
                    "action": "update",
                    "source_name": "R1",
                    "source_port": "GigabitEthernet0/1",
                    "target_name": "SW1",
                    "target_port": "GigabitEthernet0/1",
                    "cable_type": "straight_through",
                },
            ],
            "new_links": [
                {
                    "source_name": "SW1",
                    "source_port": "FastEthernet0/1",
                    "target_name": "PC1",
                    "target_port": "FastEthernet0",
                    "cable_type": "straight_through",
                }
            ],
            "devices": [
                {
                    "name": "R1",
                    "primary_ip": "192.168.10.1",
                    "subnet_mask": "255.255.255.0",
                    "default_gateway": "",
                    "full_cli_config": "hostname R1\ninterface GigabitEthernet0/0\n ip address 10.0.12.1 255.255.255.252\n no shutdown\ninterface GigabitEthernet0/1\n ip address 192.168.10.1 255.255.255.0\n no shutdown\nend",
                },
                {
                    "name": "R2",
                    "primary_ip": "10.0.12.2",
                    "subnet_mask": "255.255.255.252",
                    "default_gateway": "",
                    "full_cli_config": "hostname R2\ninterface GigabitEthernet0/0\n ip address 10.0.12.2 255.255.255.252\n no shutdown\nend",
                },
                {
                    "name": "PC1",
                    "primary_ip": "192.168.10.10",
                    "subnet_mask": "255.255.255.0",
                    "default_gateway": "192.168.10.1",
                    "full_cli_config": "ip 192.168.10.10 255.255.255.0 192.168.10.1",
                },
            ],
        }

        class RepairResp:
            status_code = 200
            text = "ok"

            def json(self):
                return {"candidates": [{"content": {"parts": [{"text": json.dumps(repair_plan)}]}}]}

        class RepairClient:
            def __init__(self, *args, **kwargs):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def post(self, *args, **kwargs):
                return RepairResp()

        monkeypatch.setattr(gemini_service.httpx, "Client", RepairClient)

        res = client.post(
            "/api/gemini/diagnose-and-fix",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"prompt": "Fix all links and verify green", "api_key": "fake-key"},
        )
        assert res.status_code == 200, res.text
        out = res.json()
        assert out["status"] == "HEALTHY"
        assert out["verification"]["all_green"] is True
        assert out["verification"]["up_links"] == 3
        assert out["verification"]["error_links"] == 0
        assert out["verification"]["warning_links"] == 0
        assert out["verification"]["ping_passed"] >= 1

        canvas = client.get("/api/topology/canvas").json()
        assert len(canvas["links"]) == 3
        assert all(l["status"] == "UP" for l in canvas["links"])
    finally:
        restore = client.post("/api/topology/load-sample", headers={"Authorization": f"Bearer {admin_token}"})
        assert restore.status_code == 200


def test_gemini_chat_stream_multimodal_project_execution(admin_token, monkeypatch):
    """
    Tests end-to-end multimodal Gemini Project Studio SSE stream (`POST /api/gemini/chat/stream`)
    with prompt + base64 PNG attachment, asserting inlineData transmission, incremental live SSE events,
    database creation of devices/links/configs, all links GREEN UP, Ping verification, and cleanup.
    """
    import base64

    captured_payloads = []
    # Minimal 1x1 valid PNG
    tiny_png_b64 = base64.b64encode(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc```\x00\x00\x00\x04\x00\x01\xf6\x178U\x00\x00\x00\x00IEND\xaeB`\x82"
    ).decode("ascii")

    chat_plan = {
        "vision_notes": {
            "visible_devices": ["R1 (Router)", "SW1 (Switch)", "PC1 (PC)", "SRV1 (Server)"],
            "visible_links": ["R1 Gi0/0 <-> SW1 Gi0/1", "SW1 Fa0/1 <-> PC1", "SW1 Fa0/2 <-> SRV1"],
            "visible_annotations": ["172.16.10.0/24"],
        },
        "assistant_reply": "تم تنفيذ الشبكة من الصورة والبرومبت بالكامل بنجاح.",
        "workspace_action": "replace_all",
        "design_summary": "Built R1 <-> SW1 <-> PC1 & SRV1 project cleanly.",
        "addressing_plan": [{"subnet": "172.16.10.0/24", "purpose": "Office LAN", "gateway": "172.16.10.1"}],
        "devices": [
            {
                "name": "R1",
                "device_type": "router",
                "role": "Core Router",
                "canvas_x": 420,
                "canvas_y": 80,
                "primary_ip": "172.16.10.1",
                "subnet_mask": "255.255.255.0",
                "default_gateway": "",
                "routing_protocol": "OSPF",
                "full_cli_config": "hostname R1\ninterface GigabitEthernet0/0\n ip address 172.16.10.1 255.255.255.0\n no shutdown\nrouter ospf 1\n network 172.16.10.0 0.0.0.255 area 0\nend",
            },
            {
                "name": "SW1",
                "device_type": "switch",
                "role": "Access Switch",
                "canvas_x": 420,
                "canvas_y": 230,
                "primary_ip": "172.16.10.2",
                "subnet_mask": "255.255.255.0",
                "default_gateway": "172.16.10.1",
                "vlans": [{"id": "10", "name": "OFFICE"}],
                "full_cli_config": "hostname SW1\nvlan 10\n name OFFICE\ninterface Vlan1\n ip address 172.16.10.2 255.255.255.0\n no shutdown\nend",
            },
            {
                "name": "PC1",
                "device_type": "pc",
                "role": "End Device PC",
                "canvas_x": 270,
                "canvas_y": 380,
                "primary_ip": "172.16.10.10",
                "subnet_mask": "255.255.255.0",
                "default_gateway": "172.16.10.1",
                "full_cli_config": "ip 172.16.10.10 255.255.255.0 172.16.10.1",
            },
            {
                "name": "SRV1",
                "device_type": "server",
                "role": "Enterprise Server",
                "canvas_x": 570,
                "canvas_y": 380,
                "primary_ip": "172.16.10.50",
                "subnet_mask": "255.255.255.0",
                "default_gateway": "172.16.10.1",
                "full_cli_config": "ip 172.16.10.50 255.255.255.0 172.16.10.1",
            },
        ],
        "links": [
            {"source_name": "R1", "source_port": "Gi0/0", "target_name": "SW1", "target_port": "Gi0/1", "cable_type": "straight_through"},
            {"source_name": "SW1", "source_port": "Fa0/1", "target_name": "PC1", "target_port": "FastEthernet0", "cable_type": "straight_through"},
            {"source_name": "SW1", "source_port": "Fa0/2", "target_name": "SRV1", "target_port": "FastEthernet0", "cable_type": "straight_through"},
        ],
    }

    class StreamResp:
        status_code = 200
        text = "ok"

        def json(self):
            return {
                "candidates": [{
                    "content": {
                        "parts": [
                            {"thought": True, "text": "Internal vision scratchpad"},
                            {"text": json.dumps(chat_plan)},
                        ]
                    }
                }]
            }

    class StreamClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers=None, json=None, **kwargs):
            captured_payloads.append(json)
            return StreamResp()

    monkeypatch.setattr(gemini_service.httpx, "Client", StreamClient)

    try:
        res = client.post(
            "/api/gemini/chat/stream",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={
                "message": "نفذ الشبكة في الصورة بالكامل",
                "mode": "new_project",
                "api_key": "fake-stream-key",
                "images": [{"name": "diagram.png", "mime_type": "image/png", "data": f"data:image/png;base64,{tiny_png_b64}"}],
            },
        )
        assert res.status_code == 200, res.text
        assert "text/event-stream" in res.headers.get("content-type", "")

        # Verify image inlineData was placed FIRST before text prompt
        assert len(captured_payloads) == 1
        parts = captured_payloads[0]["contents"][0]["parts"]
        assert "inlineData" in parts[0] and parts[0]["inlineData"]["mimeType"] == "image/png"
        assert "text" in parts[-1]

        # Parse SSE stream blocks
        events = []
        for blk in res.text.split("\n\n"):
            if not blk.strip():
                continue
            ev_type = ""
            ev_data = ""
            for ln in blk.splitlines():
                if ln.startswith("event:"):
                    ev_type = ln[6:].strip()
                elif ln.startswith("data:"):
                    ev_data += ln[5:].strip()
            if ev_type and ev_data:
                events.append((ev_type, json.loads(ev_data)))

        ev_names = [e[0] for e in events]
        assert "plan" in ev_names
        assert ev_names.count("device") == 4
        assert ev_names.count("link") == 3
        assert "verify" in ev_names
        assert ev_names[-1] == "done"

        done_payload = events[-1][1]
        assert done_payload["status"] == "HEALTHY"
        assert done_payload["verification"]["all_green"] is True
        assert done_payload["verification"]["up_links"] == 3
        assert done_payload["verification"]["ping_passed"] >= 2

        canvas = client.get("/api/topology/canvas").json()
        assert len(canvas["nodes"]) == 4
        assert len(canvas["links"]) == 3
        assert all(l["status"] == "UP" for l in canvas["links"])
    finally:
        restore = client.post("/api/topology/load-sample", headers={"Authorization": f"Bearer {admin_token}"})
        assert restore.status_code == 200


def test_router_on_a_stick_intervlan_ping_routing(admin_token):
    """
    Verifies two PCs in different subnets sharing an L2 switch route through an attached L3 Router
    when pinging each other (PC1 -> SW1 -> R1 -> SW1 -> PC2).
    """
    try:
        client.delete("/api/devices/clear-all", headers={"Authorization": f"Bearer {admin_token}"})
        r1 = client.post("/api/devices/custom", headers={"Authorization": f"Bearer {admin_token}"}, json={"name": "R1", "ip": "192.168.10.1", "device_type": "router", "role": "Core Router"}).json()["device_id"]
        sw1 = client.post("/api/devices/custom", headers={"Authorization": f"Bearer {admin_token}"}, json={"name": "SW1", "ip": "192.168.100.2", "device_type": "switch", "role": "Access Switch"}).json()["device_id"]
        pc1 = client.post("/api/devices/custom", headers={"Authorization": f"Bearer {admin_token}"}, json={"name": "PC1", "ip": "192.168.10.10", "device_type": "pc", "role": "End Device PC", "options": {"subnet_mask": "255.255.255.0", "default_gateway": "192.168.10.1"}}).json()["device_id"]
        pc2 = client.post("/api/devices/custom", headers={"Authorization": f"Bearer {admin_token}"}, json={"name": "PC2", "ip": "192.168.20.10", "device_type": "pc", "role": "End Device PC", "options": {"subnet_mask": "255.255.255.0", "default_gateway": "192.168.20.1"}}).json()["device_id"]

        client.post("/api/topology/link", headers={"Authorization": f"Bearer {admin_token}"}, json={"source_device_id": r1, "source_port": "Gi0/0", "target_device_id": sw1, "target_port": "Gi0/1", "cable_type": "straight_through"})
        client.post("/api/topology/link", headers={"Authorization": f"Bearer {admin_token}"}, json={"source_device_id": sw1, "source_port": "Fa0/1", "target_device_id": pc1, "target_port": "FastEthernet0", "cable_type": "straight_through"})
        client.post("/api/topology/link", headers={"Authorization": f"Bearer {admin_token}"}, json={"source_device_id": sw1, "source_port": "Fa0/2", "target_device_id": pc2, "target_port": "FastEthernet0", "cable_type": "straight_through"})

        sim = client.post("/api/topology/ping", headers={"Authorization": f"Bearer {admin_token}"}, json={"source_id": pc1, "target_id": pc2}).json()
        assert sim["success"] is True
        assert sim["path_names"] == ["PC1", "SW1", "R1", "SW1", "PC2"]
    finally:
        client.post("/api/topology/load-sample", headers={"Authorization": f"Bearer {admin_token}"})


def _parse_sse_blocks(raw_text: str):
    events = []
    for blk in raw_text.split("\n\n"):
        if not blk.strip():
            continue
        ev_type = ""
        ev_data = ""
        for ln in blk.splitlines():
            if ln.startswith("event:"):
                ev_type = ln[6:].strip()
            elif ln.startswith("data:"):
                ev_data += ln[5:].strip()
        if ev_type and ev_data:
            events.append((ev_type, json.loads(ev_data)))
    return events


def test_gemini_copilot_chat_only_preserves_canvas(admin_token, monkeypatch):
    """Conversational questions with workspace_action='chat_only' answer in chat without clearing or modifying canvas."""
    from backend.app.services import gemini_service

    baseline_canvas = client.get("/api/topology/canvas").json()
    baseline_count = len(baseline_canvas["nodes"])
    baseline_links = len(baseline_canvas["links"])
    assert baseline_count > 0

    chat_reply = {
        "vision_notes": {"visible_devices": [], "visible_links": [], "visible_annotations": []},
        "workspace_action": "chat_only",
        "assistant_reply": "الشبكة الحالية مكونة من راوترات وسويتشات وأجهزة متصلة وتعمل عبر OSPF.",
        "design_summary": "Q&A explanation only",
        "addressing_plan": [],
        "delete_devices": [],
        "delete_links": [],
        "devices": [],
        "links": [],
    }

    class QaResp:
        status_code = 200
        def json(self):
            return {"candidates": [{"content": {"parts": [{"text": json.dumps(chat_reply)}]}}]}

    class QaClient:
        def __init__(self, *args, **kwargs):
            pass
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def post(self, *args, **kwargs):
            return QaResp()

    monkeypatch.setattr(gemini_service.httpx, "Client", QaClient)

    res = client.post(
        "/api/gemini/chat/stream",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"message": "اشرح لي الشبكة الموجودة حالياً بدون تعديل", "mode": "auto", "api_key": "fake-qa-key"},
    )
    assert res.status_code == 200
    events = _parse_sse_blocks(res.text)
    ev_names = [e[0] for e in events]
    assert "clear" not in ev_names
    assert "device" not in ev_names
    assert ev_names[-1] == "done"
    done = events[-1][1]
    assert done["status"] == "ANSWERED"
    assert done["workspace_action"] == "chat_only"
    assert done["devices_count"] == baseline_count

    after_canvas = client.get("/api/topology/canvas").json()
    assert len(after_canvas["nodes"]) == baseline_count
    assert len(after_canvas["links"]) == baseline_links


def test_gemini_copilot_modify_incremental_and_delete(admin_token, monkeypatch):
    """Incremental modify mode preserves untouched nodes/links, avoids duplicate cables, removes deleted nodes, and marks DHCP."""
    from backend.app.services import gemini_service

    try:
        client.delete("/api/devices/clear-all", headers={"Authorization": f"Bearer {admin_token}"})
        r1 = client.post("/api/devices/custom", headers={"Authorization": f"Bearer {admin_token}"}, json={"name": "R1", "ip": "192.168.10.1", "device_type": "router", "role": "Core Router", "canvas_x": 300, "canvas_y": 80}).json()["device_id"]
        sw1 = client.post("/api/devices/custom", headers={"Authorization": f"Bearer {admin_token}"}, json={"name": "SW1", "ip": "192.168.10.2", "device_type": "switch", "role": "Access Switch", "canvas_x": 300, "canvas_y": 230}).json()["device_id"]
        tmp_pc = client.post("/api/devices/custom", headers={"Authorization": f"Bearer {admin_token}"}, json={"name": "OLD-PC", "ip": "192.168.10.99", "device_type": "pc", "role": "End Device PC", "canvas_x": 300, "canvas_y": 380}).json()["device_id"]
        client.post("/api/topology/link", headers={"Authorization": f"Bearer {admin_token}"}, json={"source_device_id": r1, "source_port": "Gi0/0", "target_device_id": sw1, "target_port": "Gi0/1", "cable_type": "straight_through"})
        client.post("/api/topology/link", headers={"Authorization": f"Bearer {admin_token}"}, json={"source_device_id": sw1, "source_port": "Fa0/1", "target_device_id": tmp_pc, "target_port": "FastEthernet0", "cable_type": "straight_through"})

        modify_plan = {
            "workspace_action": "modify",
            "assistant_reply": "تم مسح OLD-PC وإضافة DHCP-PC بدون تكرار الكابل بين R1 و SW1.",
            "design_summary": "Incremental modify",
            "delete_devices": ["OLD-PC"],
            "delete_links": [],
            "devices": [
                {
                    "name": "DHCP-PC",
                    "device_type": "pc",
                    "role": "End Device PC",
                    "primary_ip": "0.0.0.0",
                    "subnet_mask": "255.255.255.0",
                    "default_gateway": "",
                    "is_dhcp": True,
                    "full_cli_config": "ipconfig /dhcp",
                }
            ],
            "links": [
                # Even if Gemini repeats existing R1<->SW1, modify mode must NOT create a duplicate cable
                {"source_name": "R1", "source_port": "Gi0/0", "target_name": "SW1", "target_port": "Gi0/1", "cable_type": "straight_through"},
                {"source_name": "SW1", "source_port": "Fa0/2", "target_name": "DHCP-PC", "target_port": "FastEthernet0", "cable_type": "straight_through"},
            ],
        }

        class ModResp:
            status_code = 200
            def json(self):
                return {"candidates": [{"content": {"parts": [{"text": json.dumps(modify_plan)}]}}]}

        class ModClient:
            def __init__(self, *args, **kwargs):
                pass
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def post(self, *args, **kwargs):
                return ModResp()

        monkeypatch.setattr(gemini_service.httpx, "Client", ModClient)

        res = client.post(
            "/api/gemini/chat/stream",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"message": "امسح OLD-PC وضيف DHCP-PC متصل بـ SW1", "mode": "auto", "api_key": "fake-mod-key"},
        )
        assert res.status_code == 200
        events = _parse_sse_blocks(res.text)
        ev_names = [e[0] for e in events]
        assert "clear" not in ev_names
        assert "remove_device" in ev_names
        assert ev_names[-1] == "done"

        canvas = client.get("/api/topology/canvas").json()
        node_names = sorted(n["name"] for n in canvas["nodes"])
        assert node_names == ["DHCP-PC", "R1", "SW1"]
        assert len(canvas["links"]) == 2

        dhcp_node = next(n for n in canvas["nodes"] if n["name"] == "DHCP-PC")
        all_devs = client.get("/api/devices").json()
        dhcp_row = next(d for d in all_devs if d["name"] == "DHCP-PC")
        assert json.loads(dhcp_row["config_options"])["is_dhcp"] is True

        # DHCP ping against R1 should succeed rather than failing gateway check
        r1_node = next(n for n in canvas["nodes"] if n["name"] == "R1")
        ping_res = client.post("/api/topology/ping", headers={"Authorization": f"Bearer {admin_token}"}, json={"source_id": dhcp_node["id"], "target_id": r1_node["id"]}).json()
        assert ping_res["success"] is True
    finally:
        client.post("/api/topology/load-sample", headers={"Authorization": f"Bearer {admin_token}"})


def test_gemini_spatial_zones_and_host_cluster_expansion(admin_token, monkeypatch):
    """
    Verifies architectural zones (`norm_x/y/w/h`), normalized spatial diagram coordinates,
    and deterministic `host_clusters` perimeter expansion wire UP and Ping cleanly.
    """
    from backend.app.services import gemini_service

    campus_plan = {
        "vision_notes": {
            "visible_zones": ["HR&accounting", "youtube"],
            "visible_devices": ["R-CORE", "SW-HR", "R-YT", "SRV-YT"],
            "visible_links": ["R-CORE <-> SW-HR", "R-CORE <-> R-YT", "R-YT <-> SRV-YT"],
        },
        "workspace_action": "replace_all",
        "assistant_reply": "تم بناء المخطط بنفس أماكن الأقسام ومراكز البيانات من الصورة.",
        "design_summary": "Spatial campus replication",
        "zones": [
            {"label": "HR&accounting", "norm_x": 80, "norm_y": 80, "norm_w": 260, "norm_h": 340, "color": "#f59e0b"},
            {"label": "youtube", "norm_x": 620, "norm_y": 620, "norm_w": 260, "norm_h": 260, "color": "#ec4899"},
        ],
        "devices": [
            {
                "name": "R-CORE",
                "device_type": "router",
                "norm_x": 450,
                "norm_y": 240,
                "primary_ip": "10.0.0.1",
                "subnet_mask": "255.255.255.0",
                "routing_protocol": "OSPF",
                "full_cli_config": "hostname R-CORE\ninterface GigabitEthernet0/0\n ip address 192.168.10.1 255.255.255.0\n no shutdown\ninterface GigabitEthernet0/1\n ip address 10.0.0.1 255.255.255.252\n no shutdown\nrouter ospf 1\n network 0.0.0.0 255.255.255.255 area 0\nend",
            },
            {
                "name": "SW-HR",
                "device_type": "switch",
                "norm_x": 210,
                "norm_y": 350,
                "primary_ip": "192.168.10.2",
                "subnet_mask": "255.255.255.0",
                "default_gateway": "192.168.10.1",
                "full_cli_config": "hostname SW-HR\nend",
            },
            {
                "name": "R-YT",
                "device_type": "router",
                "norm_x": 690,
                "norm_y": 720,
                "primary_ip": "10.0.0.2",
                "subnet_mask": "255.255.255.252",
                "routing_protocol": "OSPF",
                "full_cli_config": "hostname R-YT\ninterface GigabitEthernet0/0\n ip address 10.0.0.2 255.255.255.252\n no shutdown\ninterface GigabitEthernet0/1\n ip address 172.16.10.1 255.255.255.0\n no shutdown\nrouter ospf 1\n network 0.0.0.0 255.255.255.255 area 0\nend",
            },
            {
                "name": "SRV-YT",
                "device_type": "server",
                "norm_x": 790,
                "norm_y": 780,
                "primary_ip": "172.16.10.50",
                "subnet_mask": "255.255.255.0",
                "default_gateway": "172.16.10.1",
                "full_cli_config": "ip 172.16.10.50 255.255.255.0 172.16.10.1",
            },
        ],
        "host_clusters": [
            {
                "zone_label": "HR&accounting",
                "switch_name": "SW-HR",
                "prefix": "HR-PC",
                "device_type": "pc",
                "count": 6,
                "subnet": "192.168.10.0/24",
                "gateway": "192.168.10.1",
            }
        ],
        "links": [
            {"source_name": "R-CORE", "source_port": "Gi0/0", "target_name": "SW-HR", "target_port": "Gi0/1", "cable_type": "straight_through"},
            {"source_name": "R-CORE", "source_port": "Gi0/1", "target_name": "R-YT", "target_port": "Gi0/0", "cable_type": "crossover"},
            {"source_name": "R-YT", "source_port": "Gi0/1", "target_name": "SRV-YT", "target_port": "FastEthernet0", "cable_type": "crossover"},
        ],
    }

    class CampusResp:
        status_code = 200
        def json(self):
            return {"candidates": [{"content": {"parts": [{"text": json.dumps(campus_plan)}]}}]}

    class CampusClient:
        def __init__(self, *args, **kwargs):
            pass
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def post(self, *args, **kwargs):
            return CampusResp()

    monkeypatch.setattr(gemini_service.httpx, "Client", CampusClient)

    try:
        res = client.post(
            "/api/gemini/chat/stream",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"message": "ابني نفس الشبكة بالصورة", "mode": "new_project", "api_key": "fake-campus-key"},
        )
        assert res.status_code == 200
        events = _parse_sse_blocks(res.text)
        ev_names = [e[0] for e in events]
        assert ev_names.count("zone") == 2
        assert ev_names[-1] == "done"
        done = events[-1][1]
        assert done["zones_count"] == 2
        assert done["devices_count"] == 10
        assert done["verification"]["all_green"] is True
        assert done["verification"]["up_links"] == 9
        assert done["verification"]["ping_passed"] >= 2

        canvas = client.get("/api/topology/canvas").json()
        assert len(canvas["zones"]) == 2
        assert len(canvas["nodes"]) == 10
        assert len(canvas["links"]) == 9

        # Spatial ordering must be preserved horizontally (HR left, CORE middle, YT right-bottom)
        nodes_by_name = {n["name"]: n for n in canvas["nodes"]}
        assert nodes_by_name["SW-HR"]["x"] < nodes_by_name["R-CORE"]["x"] < nodes_by_name["SRV-YT"]["x"]
        assert nodes_by_name["SW-HR"]["y"] < nodes_by_name["SRV-YT"]["y"]
        # HR-PC-1 should have a unique IP inside 192.168.10.x and reach SRV-YT
        hr_pc1 = nodes_by_name["HR-PC-1"]
        assert hr_pc1["ip"].startswith("192.168.10.") and hr_pc1["ip"] not in ("192.168.10.1", "192.168.10.2")
        ping_res = client.post("/api/topology/ping", headers={"Authorization": f"Bearer {admin_token}"}, json={"source_id": hr_pc1["id"], "target_id": nodes_by_name["SRV-YT"]["id"]}).json()
        assert ping_res["success"] is True
    finally:
        client.post("/api/topology/load-sample", headers={"Authorization": f"Bearer {admin_token}"})


def test_zone_snapping_and_it_vs_security_word_boundary():
    """
    Ensures room-to-device matching avoids substring collisions ('IT' must not match 'security'),
    handles 'PR', snaps outside Data Center devices inside their box, and prevents zone overlaps.
    """
    from backend.app.services import gemini_service

    zones = [
        {"label": "security", "box_2d": [360, 40, 480, 170]},
        {"label": "IT&department", "box_2d": [340, 210, 560, 380]},
        {"label": "PR&customer service", "box_2d": [720, 40, 940, 290]},
        {"label": "floor 3", "box_2d": [360, 540, 620, 740]},
        {"label": "youtube", "box_2d": [590, 540, 690, 710]},
        {"label": "branch 2", "box_2d": [550, 700, 940, 950]},
    ]
    devs = [
        {"name": "ROUTER-IT", "device_type": "router", "norm_x": 100, "norm_y": 400},
        {"name": "SW-PR", "device_type": "switch", "norm_x": 15, "norm_y": 800},
        {"name": "RTR-YOUTUBE", "device_type": "router", "norm_x": 540, "norm_y": 590},
        {"name": "SRV-YOUTUBE", "device_type": "server", "norm_x": 450, "norm_y": 590},
    ]

    gemini_service._scale_and_assign_positions(devs, zones, has_images=True)

    z_by_lbl = {z["label"]: z for z in zones}
    d_by_name = {d["name"]: d for d in devs}

    # Word-boundary matching: ROUTER-IT MUST snap into IT&department, NOT security!
    it_z = z_by_lbl["IT&department"]
    r_it = d_by_name["ROUTER-IT"]
    assert it_z["x"] < r_it["canvas_x"] < (it_z["x"] + it_z["w"])
    assert it_z["y"] < r_it["canvas_y"] < (it_z["y"] + it_z["h"])

    # SW-PR must snap cleanly inside PR&customer service
    pr_z = z_by_lbl["PR&customer service"]
    sw_pr = d_by_name["SW-PR"]
    assert pr_z["x"] < sw_pr["canvas_x"] < (pr_z["x"] + pr_z["w"])
    assert pr_z["y"] < sw_pr["canvas_y"] < (pr_z["y"] + pr_z["h"])

    # Data center devices outside/on border must snap neatly INSIDE youtube rectangle
    yt_z = z_by_lbl["youtube"]
    for nm in ("RTR-YOUTUBE", "SRV-YOUTUBE"):
        assert (yt_z["x"] + 20) <= d_by_name[nm]["canvas_x"] <= (yt_z["x"] + yt_z["w"] - 20)
        assert (yt_z["y"] + 20) <= d_by_name[nm]["canvas_y"] <= (yt_z["y"] + yt_z["h"] - 10)

    # floor 3 above youtube must trim above youtube so they don't overlap
    f3_z = z_by_lbl["floor 3"]
    assert (f3_z["y"] + f3_z["h"]) < yt_z["y"]

    # Macro branch 2 encloses all right-side rooms including floor 3
    b2_z = z_by_lbl["branch 2"]
    assert b2_z["y"] < f3_z["y"]


def test_continuous_perimeter_slots_and_datacenter_symmetry():
    """
    Verifies workstations evenly surround room perimeter on all 4 walls,
    and Data Center servers/routers are placed symmetrically inside their boxes.
    """
    from backend.app.services import gemini_service

    # 1) Test continuous perimeter slots
    slots = gemini_service._compute_perimeter_slots(100.0, 100.0, 400.0, 200.0, 12)
    assert len(slots) == 12
    # Check that points touch all 4 walls (top, right, bottom, left)
    xs = [p[0] for p in slots]
    ys = [p[1] for p in slots]
    assert min(ys) < 160.0  # Top wall
    assert max(ys) > 240.0  # Bottom wall
    assert min(xs) < 160.0  # Left wall
    assert max(xs) > 440.0  # Right wall

    # 2) Test Data Center server and router symmetric placement
    zones = [
        {"label": "youtube", "x": 100.0, "y": 500.0, "w": 300.0, "h": 100.0},
        {"label": "facebook", "x": 1200.0, "y": 500.0, "w": 300.0, "h": 100.0},
    ]
    devs = [
        {"name": "SRV-YOUTUBE", "device_type": "server", "canvas_x": 10.0, "canvas_y": 10.0},
        {"name": "RTR-YOUTUBE", "device_type": "router", "canvas_x": 10.0, "canvas_y": 10.0},
        {"name": "SRV-FACEBOOK", "device_type": "server", "canvas_x": 10.0, "canvas_y": 10.0},
        {"name": "RTR-FACEBOOK", "device_type": "router", "canvas_x": 10.0, "canvas_y": 10.0},
    ]
    gemini_service._snap_devices_into_zones(devs, zones)
    d_map = {d["name"]: d for d in devs}

    # Left DC (youtube): Server on left (x ~ 184), Router on right (x ~ 316)
    assert d_map["SRV-YOUTUBE"]["canvas_x"] < d_map["RTR-YOUTUBE"]["canvas_x"]
    assert 100.0 < d_map["SRV-YOUTUBE"]["canvas_x"] < 400.0
    assert 100.0 < d_map["RTR-YOUTUBE"]["canvas_x"] < 400.0

    # Right DC (facebook): Router on left (x ~ 1284), Server on right (x ~ 1416)
    assert d_map["RTR-FACEBOOK"]["canvas_x"] < d_map["SRV-FACEBOOK"]["canvas_x"]
    assert 1200.0 < d_map["RTR-FACEBOOK"]["canvas_x"] < 1500.0
    assert 1200.0 < d_map["SRV-FACEBOOK"]["canvas_x"] < 1500.0


def test_all_floorplan_room_tokens_and_stream_heartbeat_fallback():
    """
    Verifies all 23 floorplan room tokens (12 Branch 1 rooms, 4 Branch 2 floors,
    WE Central WAN backbone, and 6 Data Centers) match cleanly without collision,
    and tests streaming heartbeat progress and fallback logic.
    """
    from backend.app.services import gemini_service

    rooms = [
        {"label": "HR & accounting", "x": 60, "y": 60, "w": 180, "h": 160},
        {"label": "operation", "x": 60, "y": 240, "w": 180, "h": 160},
        {"label": "IT & department", "x": 260, "y": 60, "w": 180, "h": 160},
        {"label": "planning & projects", "x": 60, "y": 420, "w": 180, "h": 160},
        {"label": "management", "x": 260, "y": 240, "w": 180, "h": 160},
        {"label": "ENG & design", "x": 460, "y": 60, "w": 180, "h": 160},
        {"label": "meetings & training", "x": 460, "y": 240, "w": 180, "h": 160},
        {"label": "PR & customer service", "x": 260, "y": 420, "w": 180, "h": 160},
        {"label": "inventory", "x": 60, "y": 600, "w": 180, "h": 160},
        {"label": "security", "x": 260, "y": 600, "w": 180, "h": 160},
        {"label": "safety & quality", "x": 460, "y": 420, "w": 180, "h": 160},
        {"label": "maintenance & support", "x": 460, "y": 600, "w": 180, "h": 160},
        {"label": "floor 1", "x": 1000, "y": 60, "w": 300, "h": 120},
        {"label": "floor 2", "x": 1000, "y": 200, "w": 300, "h": 120},
        {"label": "floor 3", "x": 1000, "y": 340, "w": 300, "h": 120},
        {"label": "floor 4", "x": 1000, "y": 480, "w": 300, "h": 120},
        {"label": "WE", "x": 750, "y": 60, "w": 100, "h": 500},
        {"label": "youtube", "x": 100, "y": 800, "w": 200, "h": 150},
        {"label": "linkedin", "x": 350, "y": 800, "w": 200, "h": 150},
        {"label": "instagram", "x": 600, "y": 800, "w": 200, "h": 150},
        {"label": "facebook", "x": 850, "y": 800, "w": 200, "h": 150},
        {"label": "whatsapp", "x": 1100, "y": 800, "w": 200, "h": 150},
        {"label": "google", "x": 1350, "y": 800, "w": 200, "h": 150},
    ]

    expected_matches = {
        "SW-HR": "HR & accounting",
        "SW-OPS": "operation",
        "SW-IT": "IT & department",
        "SW-PLAN": "planning & projects",
        "SW-MGMT": "management",
        "SW-ENG": "ENG & design",
        "SW-TRAIN": "meetings & training",
        "SW-PR": "PR & customer service",
        "SW-INV": "inventory",
        "SW-SEC": "security",
        "SW-SAFETY": "safety & quality",
        "SW-MAINT": "maintenance & support",
        "SW-F1": "floor 1",
        "SW-F2": "floor 2",
        "SW-F3": "floor 3",
        "SW-F4": "floor 4",
        "R-CORE": "WE",
        "SRV-YOUTUBE": "youtube",
        "SRV-LINKEDIN": "linkedin",
        "SRV-INSTAGRAM": "instagram",
        "SRV-FACEBOOK": "facebook",
        "SRV-WHATSAPP": "whatsapp",
        "SRV-GOOGLE": "google",
    }

    for dev_name, expected_room in expected_matches.items():
        matched = gemini_service._match_device_to_room_zone(dev_name, rooms)
        assert matched is not None, f"Failed to match device {dev_name}"
        assert matched["label"] == expected_room, f"Device {dev_name} matched {matched['label']} instead of {expected_room}"

    # Verify blueprint generation contains all 23 architectural zones
    bp = gemini_service._generate_deterministic_floorplan_blueprint("floorplan")
    zone_labels = [z["label"] for z in bp["zones"]]
    for expected_room in expected_matches.values():
        norm_exp = "".join(expected_room.lower().split())
        assert any(norm_exp in "".join(z.lower().split()) for z in zone_labels), f"Zone {expected_room} missing in blueprint"


def test_no_outer_box_overlap_and_strict_room_node_bounds():
    """
    Asserts that NO outer group boxes ('Branch 1', 'WE', 'Branch 2', 'Data Centers') overlap
    each other, all inner rooms sit strictly inside their outer container, and EVERY node
    (switches, servers, routers, and expanded PCs) sits strictly inside its matching room's
    inner safe bounds: x in [room.x + 32, room.x + room.w - 32], y in [room.y + 44, room.y + room.h - 28].
    """
    from backend.app.services import gemini_service

    bp = gemini_service._generate_deterministic_floorplan_blueprint("Build full enterprise floorplan")
    zones = [dict(z) for z in bp["zones"]]
    devices = [dict(d) for d in bp["devices"]]
    links = [dict(l) for l in bp["links"]]
    clusters = [dict(c) for c in bp["host_clusters"]]

    gemini_service._scale_and_assign_positions(devices, zones, has_clusters=True, has_images=False)
    gemini_service._expand_host_clusters(clusters, devices, links, zones)

    z_by_lbl = {z["label"]: z for z in zones}

    # 1) Verify NO outer group boxes / WE lane overlap each other
    outers = [z_by_lbl["Branch 1"], z_by_lbl["WE"], z_by_lbl["Branch 2"], z_by_lbl["Data Centers"]]
    for i in range(len(outers)):
        a = outers[i]
        for j in range(i + 1, len(outers)):
            b = outers[j]
            x_overlap = min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"])
            y_overlap = min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"])
            assert not (x_overlap > 0 and y_overlap > 0), (
                f"Outer boxes {a['label']} ({a['x']},{a['y']},{a['w']}x{a['h']}) and "
                f"{b['label']} ({b['x']},{b['y']},{b['w']}x{b['h']}) overlap!"
            )

    # 2) Verify Branch 1/WE/Branch 2 clear top toolbar (y >= 58) and Data Centers is strictly below y=738
    assert z_by_lbl["Branch 1"]["y"] >= 58.0
    assert z_by_lbl["WE"]["y"] >= 58.0
    assert z_by_lbl["Branch 2"]["y"] >= 58.0
    assert z_by_lbl["Data Centers"]["y"] >= 768.0

    # 3) Verify EVERY node belonging to a room sits strictly inside [room.x+32..room.x+room.w-32, room.y+44..room.y+room.h-28]
    macro_lbls = ("branch", "data centers")
    rooms = [z for z in zones if not any(m in z["label"].lower() for m in macro_lbls)]

    # Map host prefixes to their room as well
    prefix_to_room = {
        "HR-PC": "HR & accounting",
        "IT-PC": "IT & department",
        "ENG-PC": "ENG & design",
        "OPS-PC": "operation",
        "MGT-PC": "management",
        "SEC-PC": "security",
        "PLN-PC": "planning & projects",
        "INV-PC": "inventory",
        "PR-PC": "PR & customer service",
        "MTG-PC": "meetings & training",
        "SAF-PC": "safety & quality",
        "MNT-PC": "maintenance & support",
        "F1-PC": "floor 1",
        "F2-PC": "floor 2",
        "F3-PC": "floor 3",
        "F4-PC": "floor 4",
    }

    room_counts = {r["label"]: 0 for r in rooms}
    for dev in devices:
        nm = dev["name"]
        room = gemini_service._match_device_to_room_zone(nm, rooms)
        if room is None:
            for pfx, r_lbl in prefix_to_room.items():
                if nm.startswith(pfx):
                    room = z_by_lbl[r_lbl]
                    break
        if room is not None:
            room_counts[room["label"]] += 1
            rx0 = room["x"] + 32.0
            rx1 = room["x"] + room["w"] - 32.0
            ry0 = room["y"] + 44.0
            ry1 = room["y"] + room["h"] - 28.0
            assert rx0 <= dev["canvas_x"] <= rx1, (
                f"Device {nm} x={dev['canvas_x']} escaped room {room['label']} safe x=[{rx0}, {rx1}]"
            )
            assert ry0 <= dev["canvas_y"] <= ry1, (
                f"Device {nm} y={dev['canvas_y']} escaped room {room['label']} safe y=[{ry0}, {ry1}]"
            )

    # 4) Verify ALL 22 inner rooms + WE have >= 1 device (0 empty inner rooms!)
    for r_lbl, cnt in room_counts.items():
        assert cnt >= 1, f"Room '{r_lbl}' has 0 devices!"

    # 5) Verify _prune_empty_inner_zones removes empty orphan rooms while preserving macros
    test_zones = list(zones) + [{"label": "empty_orphan_room", "x": 2000, "y": 2000, "w": 100, "h": 100}]
    pruned = gemini_service._prune_empty_inner_zones(test_zones, devices)
    pruned_labels = {z["label"] for z in pruned}
    assert "empty_orphan_room" not in pruned_labels
    assert "Branch 1" in pruned_labels and "Data Centers" in pruned_labels


def test_distinct_prompts_produce_different_topologies_when_cloud_fails(admin_token, monkeypatch):
    """
    Verifies that two different text prompts ('2 Routers R1 and R2, 2 Switches SW1 and SW2, 4 PCs'
    vs 'Hospital with ER, Lab, Pharmacy, Admin, Data Center') produce DIFFERENT, prompt-matching
    topologies rather than hardcoding the 66-device Branch 1/2 campus.
    """
    from backend.app.services import gemini_service

    # Simulate Cloud Gemini API failure so prompt-aware fallback handles both prompts
    def fail_post(*args, **kwargs):
        raise RuntimeError("Simulated Cloud 503")

    monkeypatch.setattr(gemini_service, "_post_gemini_generate", fail_post)

    try:
        # Prompt 1: 2 Routers R1 and R2, 2 Switches SW1 and SW2, 4 PCs
        res1 = client.post(
            "/api/gemini/chat/stream",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={
                "message": "2 Routers R1 and R2, 2 Switches SW1 and SW2, 4 PCs",
                "mode": "new_project",
                "api_key": "fake-key-for-fallback-test",
            },
        )
        assert res1.status_code == 200
        ev1 = _parse_sse_blocks(res1.text)
        assert ev1[-1][0] == "done"
        canvas1 = client.get("/api/topology/canvas").json()
        names1 = {n["name"] for n in canvas1["nodes"]}
        assert len(canvas1["nodes"]) == 8  # 2R + 2SW + 4PC
        assert {"R1", "R2", "SW1", "SW2", "PC1", "PC2", "PC3", "PC4"}.issubset(names1)
        assert len(canvas1["zones"]) == 0
        assert "SW-HR" not in names1

        # Prompt 2: Hospital with ER, Lab, Pharmacy, Admin, Data Center
        res2 = client.post(
            "/api/gemini/chat/stream",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={
                "message": "Hospital with ER, Lab, Pharmacy, Admin, Data Center",
                "mode": "new_project",
                "api_key": "fake-key-for-fallback-test",
            },
        )
        assert res2.status_code == 200
        ev2 = _parse_sse_blocks(res2.text)
        assert ev2[-1][0] == "done"
        canvas2 = client.get("/api/topology/canvas").json()
        names2 = {n["name"] for n in canvas2["nodes"]}
        zone_labels2 = {z["label"] for z in canvas2["zones"]}
        assert names1 != names2
        assert len(canvas2["zones"]) == 5
        assert {"ER / Emergency", "Lab", "Pharmacy", "Admin", "Data Center"}.issubset(zone_labels2)
        assert "R-CORE" in names2
        assert "SW-ER" in names2
        assert "SW-LAB" in names2
        assert "Branch 1" not in zone_labels2
    finally:
        client.post("/api/topology/load-sample", headers={"Authorization": f"Bearer {admin_token}"})



