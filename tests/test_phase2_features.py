"""
Phase 2 Automated Test Suite:
- GET/POST /api/workspaces
- safe_deploy_configuration(dry_run=True) + POST /api/configs/{id}/rollback
- mikrotik_routeros & fortinet_fortigate multi-vendor config generation
- _push_console_configs_to_gns3 with a local TCP mock server
"""

import json
import shutil
import socket
import threading
import uuid
from pathlib import Path
from typing import List

from fastapi.testclient import TestClient

from backend.app.core.database import SessionLocal
from backend.app.main import app
from backend.app.models.models import AuditLog, ConfigBackup, Device, Workspace
from backend.app.services.config_service import CONFIGS_DIR, safe_deploy_configuration
from backend.app.services.export_service import generate_device_config_by_type
from backend.app.services.gns3_service import _push_console_configs_to_gns3

client = TestClient(app)


def test_workspaces_get_and_post():
    ws_name = f"phase2-ws-{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        list_before = client.get("/api/workspaces")
        assert list_before.status_code == 200
        assert isinstance(list_before.json(), list)

        create_res = client.post(
            "/api/workspaces",
            json={
                "name": ws_name,
                "description": "Phase 2 verification workspace",
                "owner_username": "verifier",
            },
        )
        assert create_res.status_code == 200
        created = create_res.json()
        assert created["name"] == ws_name
        assert created["owner_username"] == "verifier"
        assert created["description"] == "Phase 2 verification workspace"
        assert created["id"] is not None

        dup_res = client.post("/api/workspaces", json={"name": ws_name})
        assert dup_res.status_code == 409

        bad_res = client.post("/api/workspaces", json={"name": "   "})
        assert bad_res.status_code == 400

        list_after = client.get("/api/workspaces")
        assert list_after.status_code == 200
        names = [w["name"] for w in list_after.json()]
        assert ws_name in names
    finally:
        db.query(Workspace).filter(Workspace.name == ws_name).delete()
        db.commit()
        db.close()


def test_safe_deploy_dry_run_and_rollback():
    dev_name = f"P2-RTR-{uuid.uuid4().hex[:6]}"
    db = SessionLocal()
    dev_id = None
    try:
        dev = Device(
            name=dev_name,
            ip="10.99.99.1",
            role="router",
            device_type="router",
            platform="cisco_ios",
        )
        db.add(dev)
        db.commit()
        db.refresh(dev)
        dev_id = dev.id

        baseline_cfg = (
            f"hostname {dev_name}\n"
            "interface Loopback0\n"
            " ip address 1.1.1.1 255.255.255.255\n"
            " no shutdown\n"
            "end\n"
        )
        backup = ConfigBackup(
            device_id=dev.id,
            filename="baseline.cfg",
            commit_hash=f"base-{uuid.uuid4().hex[:12]}",
            config_text=baseline_cfg,
        )
        db.add(backup)
        db.commit()
        db.refresh(backup)

        count_before = db.query(ConfigBackup).filter(ConfigBackup.device_id == dev.id).count()

        dry_result = safe_deploy_configuration(
            db,
            dev,
            "interface Loopback1\n ip address 2.2.2.2 255.255.255.255",
            operator_name="verifier",
            dry_run=True,
        )
        assert dry_result["status"] == "DRY_RUN"
        assert dry_result["dry_run"] is True
        assert "+interface Loopback1" in dry_result["diff"]
        assert dry_result["validation"]["valid"] is True

        count_after_dry = db.query(ConfigBackup).filter(ConfigBackup.device_id == dev.id).count()
        assert count_after_dry == count_before

        rb_res = client.post(
            f"/api/configs/{dev.id}/rollback",
            json={"backup_id": backup.id},
        )
        assert rb_res.status_code == 200
        rb_data = rb_res.json()
        assert rb_data["status"] == "SUCCESS"
        assert rb_data["device_id"] == dev.id
        assert rb_data["restored_backup_id"] == backup.id
        assert rb_data["config_text"] == baseline_cfg
    finally:
        if dev_id is not None:
            db.query(ConfigBackup).filter(ConfigBackup.device_id == dev_id).delete()
            db.query(Device).filter(Device.id == dev_id).delete()
        db.query(AuditLog).filter(AuditLog.target == dev_name).delete()
        db.commit()
        db.close()
        dev_cfg_dir = Path(CONFIGS_DIR) / dev_name
        if dev_cfg_dir.exists():
            shutil.rmtree(dev_cfg_dir, ignore_errors=True)


def test_multivendor_mikrotik_and_fortinet_config_generation():
    mt_dev = Device(
        id=991,
        name="MT-CORE-1",
        ip="10.10.10.1",
        role="router",
        device_type="router",
        platform="mikrotik_routeros",
        config_options=json.dumps(
            {
                "subnet_mask": "255.255.255.0",
                "default_gateway": "10.10.10.254",
                "enable_ospf": True,
            }
        ),
    )
    mt_cfg = generate_device_config_by_type(mt_dev)
    assert "/system identity" in mt_cfg
    assert 'set name="MT-CORE-1"' in mt_cfg
    assert "/ip address" in mt_cfg
    assert "10.10.10.1/24" in mt_cfg
    assert "/ip route" in mt_cfg
    assert "/routing ospf" in mt_cfg

    fg_dev = Device(
        id=992,
        name="FG-EDGE-1",
        ip="10.20.20.1",
        role="router",
        device_type="router",
        platform="fortinet_fortigate",
        config_options=json.dumps(
            {
                "subnet_mask": "255.255.255.0",
                "default_gateway": "10.20.20.254",
                "enable_ospf": True,
            }
        ),
    )
    fg_cfg = generate_device_config_by_type(fg_dev)
    assert "config system global" in fg_cfg
    assert 'set hostname "FG-EDGE-1"' in fg_cfg
    assert "config system interface" in fg_cfg
    assert "config router static" in fg_cfg
    assert "config router ospf" in fg_cfg


def _unused_tcp_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_push_console_configs_to_gns3_with_tcp_mock_server():
    received: List[str] = []
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1", 0))
    server.listen(4)
    server.settimeout(3.0)
    port = server.getsockname()[1]
    closed_port = _unused_tcp_port()

    def _serve():
        for _ in range(2):
            try:
                conn, _ = server.accept()
            except OSError:
                break
            with conn:
                conn.settimeout(1.0)
                chunks = []
                while True:
                    try:
                        data = conn.recv(4096)
                        if not data:
                            break
                        chunks.append(data.decode("utf-8", errors="ignore"))
                    except socket.timeout:
                        break
                received.append("".join(chunks))

    thread = threading.Thread(target=_serve, daemon=True)
    thread.start()

    try:
        vpcs_dev = Device(
            id=1,
            name="PC-MOCK",
            ip="192.168.50.10",
            role="pc",
            device_type="pc",
            config_options=json.dumps(
                {
                    "subnet_mask": "255.255.255.0",
                    "default_gateway": "192.168.50.1",
                }
            ),
        )
        ios_dev = Device(
            id=2,
            name="R-MOCK",
            ip="10.0.0.1",
            role="router",
            device_type="router",
            config_options=json.dumps(
                {
                    "full_cli_config": "hostname R-MOCK\ninterface Loopback0\n ip address 1.1.1.1 255.255.255.255\n",
                }
            ),
        )
        unreachable_dev = Device(
            id=3,
            name="PC-DOWN",
            ip="192.168.50.20",
            role="pc",
            device_type="pc",
            config_options=json.dumps({"subnet_mask": "255.255.255.0"}),
        )

        node_map = {
            1: {"node_id": "n1", "node_type": "vpcs"},
            2: {"node_id": "n2", "node_type": "dynamips"},
            3: {"node_id": "n3", "node_type": "vpcs"},
        }
        console_ports = [
            {"node_id": "n1", "name": "PC-MOCK", "console_host": "127.0.0.1", "console": port, "console_type": "telnet"},
            {"node_id": "n2", "name": "R-MOCK", "console_host": "127.0.0.1", "console": port, "console_type": "telnet"},
            {"node_id": "n3", "name": "PC-DOWN", "console_host": "127.0.0.1", "console": closed_port, "console_type": "telnet"},
        ]

        pushed = _push_console_configs_to_gns3(
            [vpcs_dev, ios_dev, unreachable_dev],
            node_map,
            console_ports,
            timeout=1.0,
        )
        thread.join(timeout=3.0)
    finally:
        server.close()

    assert pushed == 2
    combined = "\n".join(received)
    assert "ip 192.168.50.10 255.255.255.0 192.168.50.1" in combined
    assert "save" in combined
    assert "hostname R-MOCK" in combined
    assert "interface Loopback0" in combined
