"""
Packet Tracer (.pkt) Native Export Tests
Verifies generate_packet_tracer_pkt() round-trip encoding/decoding via pkt_core
(including 1.4x coordinate scaling, auto aggregation switches, port no-shutdown configs,
and 9.0.0.0810 version compatibility) and GET /api/export/pkt REST endpoint delivery.
"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace
from fastapi.testclient import TestClient
from pkt_core import decode_bytes
from pkt_core.models.lab import Lab

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from backend.app.main import app, seed_database
from backend.app.services.export_service import generate_packet_tracer_pkt

seed_database()
client = TestClient(app)


def test_generate_packet_tracer_pkt_roundtrip():
    """Verify 3-device (Router + Switch + PC) topology encodes to .pkt and decodes cleanly."""
    r1 = SimpleNamespace(
        id=1,
        name="R1",
        device_type="router",
        role="Core Router",
        ip="192.168.10.1",
        canvas_x=120.0,
        canvas_y=90.0,
        config_options=json.dumps({
            "subnet_mask": "255.255.255.0",
            "full_cli_config": (
                "hostname R1\n"
                "interface GigabitEthernet0/0\n"
                " ip address 192.168.10.1 255.255.255.0\n"
                " no shutdown\n"
                "end\n"
            ),
        }),
    )
    sw1 = SimpleNamespace(
        id=2,
        name="SW1",
        device_type="switch",
        role="Access Switch",
        ip="192.168.10.2",
        canvas_x=300.0,
        canvas_y=210.0,
        config_options=json.dumps({
            "subnet_mask": "255.255.255.0",
            "full_cli_config": "hostname SW1\nvlan 10\n name USERS\nend\n",
        }),
    )
    pc1 = SimpleNamespace(
        id=3,
        name="PC1",
        device_type="pc",
        role="End Device PC",
        ip="192.168.10.10",
        canvas_x=480.0,
        canvas_y=330.0,
        config_options=json.dumps({
            "subnet_mask": "255.255.255.0",
            "default_gateway": "192.168.10.1",
            "is_dhcp": False,
        }),
    )

    links = [
        SimpleNamespace(
            id=1,
            source_device_id=1,
            source_port="GigabitEthernet0/0",
            target_device_id=2,
            target_port="FastEthernet0/1",
            cable_type="straight_through",
        ),
        SimpleNamespace(
            id=2,
            source_device_id=2,
            source_port="FastEthernet0/2",
            target_device_id=3,
            target_port="FastEthernet0",
            cable_type="straight_through",
        ),
    ]

    zones = [
        SimpleNamespace(label="Branch 1", x=30.0, y=58.0, w=720.0, h=680.0, color="#10b981"),
        SimpleNamespace(label="HR & accounting", x=50.0, y=100.0, w=220.0, h=148.0, color="#3b82f6"),
        SimpleNamespace(label="floor 1", x=975.0, y=100.0, w=690.0, h=150.0, color="#8b5cf6"),
        SimpleNamespace(label="youtube", x=50.0, y=800.0, w=255.0, h=195.0, color="#ef4444"),
    ]

    pkt_bytes = generate_packet_tracer_pkt([r1, sw1, pc1], links, zones=zones)
    assert isinstance(pkt_bytes, bytes)
    assert len(pkt_bytes) > 100

    container = decode_bytes(pkt_bytes, "pkt")
    xml_text = container.xml.decode("utf-8", errors="ignore")
    assert "<VERSION>9.0.0.0810</VERSION>" in xml_text
    assert "9.0.1.0858" not in xml_text
    assert "<RECTANGLES>" in xml_text
    assert "<NOTES>" in xml_text
    for z in zones:
        assert z.label.replace("&", "&amp;") in xml_text

    lab = Lab.from_bytes(container.xml)
    shapes = [s for s in lab.canvas_shapes if s.bounds[2] > 0 and s.bounds[3] > 0]
    assert len(shapes) == 4
    dev_names = {d.name for d in lab.devices}
    assert {"R1", "SW1", "PC1"} <= dev_names
    assert len(lab.links) == 2

    dev_map = {d.name: d for d in lab.devices}
    # Verify 1.4x spacious coordinate scaling (int(90.0 * 1.4) == 125 due to IEEE-754)
    assert dev_map["R1"].position == (float(int(120.0 * 1.4)), float(int(90.0 * 1.4)))
    assert dev_map["SW1"].position == (float(int(300.0 * 1.4)), float(int(210.0 * 1.4)))
    assert dev_map["PC1"].position == (float(int(480.0 * 1.4)), float(int(330.0 * 1.4)))


def test_generate_packet_tracer_pkt_high_fanout_router():
    """Verify high-fanout router (1 router + 5 switches) inserts aggregation switch with 0 dropped links."""
    r1 = SimpleNamespace(
        id=1,
        name="R-B1",
        device_type="router",
        role="Branch Router",
        ip="10.1.0.1",
        canvas_x=200.0,
        canvas_y=100.0,
        config_options=json.dumps({
            "full_cli_config": "hostname R-B1\ninterface GigabitEthernet0/0\n ip address 10.1.0.1 255.255.255.0\n no shutdown\nend\n",
        }),
    )
    switches = [
        SimpleNamespace(
            id=i + 2,
            name=f"SW-D{i+1}",
            device_type="switch",
            role="Access Switch",
            ip=f"10.1.{i+1}.2",
            canvas_x=100.0 + i * 100.0,
            canvas_y=300.0,
            config_options=json.dumps({"full_cli_config": f"hostname SW-D{i+1}\nend\n"}),
        )
        for i in range(5)
    ]
    links = [
        SimpleNamespace(
            id=i + 1,
            source_device_id=1,
            source_port=f"GigabitEthernet0/{i}",
            target_device_id=i + 2,
            target_port="FastEthernet0/1",
            cable_type="straight_through",
        )
        for i in range(5)
    ]

    pkt_bytes = generate_packet_tracer_pkt([r1] + switches, links)
    container = decode_bytes(pkt_bytes, "pkt")
    xml_text = container.xml.decode("utf-8", errors="ignore")
    assert "<VERSION>9.0.0.0810</VERSION>" in xml_text
    assert "9.0.1.0858" not in xml_text
    assert "no shutdown" in xml_text

    lab = Lab.from_bytes(container.xml)
    dev_names = {d.name for d in lab.devices}
    assert any(name.endswith("-AGG") for name in dev_names)
    assert len(lab.devices) == 7
    # 5 fanout links + 1 router-to-aggregation-switch uplink = 6 links (0 dropped)
    assert len(lab.links) == 6


def test_export_pkt_endpoint():
    """Verify GET /api/export/pkt returns 200 OK, attachment filename, and valid .pkt bytes."""
    res = client.get("/api/export/pkt")
    assert res.status_code == 200
    assert "netforge_topology.pkt" in res.headers.get("content-disposition", "")
    assert len(res.content) > 100

    container = decode_bytes(res.content, "pkt")
    xml_text = container.xml.decode("utf-8", errors="ignore")
    assert "<VERSION>9.0.0.0810</VERSION>" in xml_text
    lab = Lab.from_bytes(container.xml)
    assert len(lab.devices) > 0
