"""
Main Application Entrypoint
Initializes Database, Seeds Default Devices & Rules, Mounts Static UI, and Starts Background Services.
"""

import os
import sys
import threading
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

# Add project root to path
BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR))

from backend.app.core.config import settings
from backend.app.core.database import engine, Base, SessionLocal
from backend.app.core.security import get_password_hash
from backend.app.models.models import (
    User, Device, GoldenConfig, ComplianceRule, TelemetryMetric, RiskPrediction, TopologyLink
)
from backend.app.api.endpoints import router as api_router
from scripts.cisco_lab_simulator import MockLabCluster, LAB_DEVICES

simulator_cluster = None


def seed_database(include_sample_topology: bool = True):
    """Initializes tables and populates default users, rules, and optionally the 10-device sample topology."""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    # 1. Seed Users
    if not db.query(User).filter(User.username == "admin").first():
        db.add(User(
            username="admin",
            hashed_password=get_password_hash("cisco123"),
            role="admin",
            full_name="Lead Network Administrator"
        ))
        db.add(User(
            username="engineer",
            hashed_password=get_password_hash("cisco123"),
            role="network_engineer",
            full_name="Automation Engineer"
        ))
        db.add(User(
            username="viewer",
            hashed_password=get_password_hash("cisco123"),
            role="viewer",
            full_name="Network Operations Viewer"
        ))
        db.commit()

    # 2. Seed Compliance Rules
    if db.query(ComplianceRule).count() == 0:
        db.add_all([
            ComplianceRule(
                name="SSH_V2_ENFORCEMENT",
                category="SECURITY",
                expected_pattern="ip ssh version 2",
                severity="HIGH",
                description="Enforce SSH Version 2 and disable insecure Telnet access."
            ),
            ComplianceRule(
                name="NTP_CENTRAL_SYNC",
                category="NTP",
                expected_pattern="ntp server",
                severity="MEDIUM",
                description="Ensure all devices synchronize clock with enterprise NTP master."
            ),
            ComplianceRule(
                name="NO_DEFAULT_SNMP_PUBLIC",
                category="SNMP",
                expected_pattern="no snmp-server community public",
                severity="HIGH",
                description="Prevent unauthorized read/write access via default SNMP community strings."
            ),
            ComplianceRule(
                name="MANAGEMENT_VLAN_100",
                category="VLAN",
                expected_pattern="vlan 100",
                severity="MEDIUM",
                description="Out-of-band management VLAN 100 must exist on all switches."
            )
        ])
        db.commit()

    if not include_sample_topology:
        db.close()
        return

    # 3. Seed 10 Sample Cisco Devices (only when requested via Sample Lab or integration tests)
    if db.query(Device).count() == 0:
        for name, info in LAB_DEVICES.items():
            is_r = "Router" in info["role"]
            dev = Device(
                name=name,
                ip=info["ip"] if settings.LAB_MODE == "simulated" else info["mgmt_ip"],
                port=info["port"] if settings.LAB_MODE == "simulated" else 22,
                role=info["role"],
                device_type="router" if is_r else "switch",
                platform="cisco_ios",
                group_name="core" if is_r else "distribution" if "Dist" in info["role"] else "access",
                status="online",
                username="admin",
                password_enc="cisco123"
            )
            db.add(dev)
        db.commit()
    else:
        for d in db.query(Device).all():
            if "router" in (d.role or "").lower() and d.device_type != "router":
                d.device_type = "router"
        db.commit()

    # 4. Seed Golden Configs & Initial Telemetry
    devices = db.query(Device).all()
    for d in devices:
        if not db.query(GoldenConfig).filter(GoldenConfig.device_id == d.id).first():
            cfg_file = BASE_DIR / "labs" / "bootstrap_configs" / f"{d.name}.cfg"
            cfg_text = cfg_file.read_text(encoding="utf-8") if cfg_file.exists() else f"hostname {d.name}\nend"
            db.add(GoldenConfig(
                device_id=d.id,
                version=1,
                approved_by="admin",
                config_text=cfg_text
            ))

        if not db.query(TelemetryMetric).filter(TelemetryMetric.device_id == d.id).first():
            db.add(TelemetryMetric(
                device_id=d.id,
                cpu_util=8.5,
                memory_util=24.0,
                interface_errors=0,
                packet_drops=0,
                latency_ms=12.0
            ))
            db.add(RiskPrediction(
                device_id=d.id,
                risk_score=10,
                risk_level="LOW",
                confidence="BASELINE_ESTABLISHED",
                factors='{"breakdown": {"cpu_trend": 0, "memory_trend": 0, "interface_errors": 0, "packet_drops": 0, "anomalies_drift": 0}, "reasons": ["Telemetry within baseline thresholds."]}',
                recommendation=f"Device {d.name} operational parameters normal."
            ))

    # 5. Position seeded devices on Topology Canvas
    coords = {
        "R1": (280.0, 90.0),
        "R2": (560.0, 90.0),
        "SW1": (220.0, 230.0),
        "SW2": (620.0, 230.0),
        "SW3": (120.0, 380.0),
        "SW4": (260.0, 380.0),
        "SW5": (420.0, 380.0),
        "SW6": (560.0, 380.0),
        "SW7": (700.0, 380.0),
        "SW8": (840.0, 380.0),
    }
    for dev_name, (cx, cy) in coords.items():
        d = db.query(Device).filter(Device.name == dev_name).first()
        if d and (d.canvas_x == 150.0 or d.canvas_x is None):
            d.canvas_x = cx
            d.canvas_y = cy
    db.commit()

    # 6. Seed Default Topology Links if empty
    if db.query(TopologyLink).count() == 0:
        dev_map = {d.name: d.id for d in db.query(Device).all()}
        default_links = [
            ("R1", "GigabitEthernet0/0", "R2", "GigabitEthernet0/0", "crossover", "UP", None, "1 Gbps"),
            ("R1", "GigabitEthernet0/1", "SW1", "GigabitEthernet0/1", "straight_through", "UP", None, "1 Gbps"),
            ("R2", "GigabitEthernet0/1", "SW2", "GigabitEthernet0/1", "straight_through", "UP", None, "1 Gbps"),
            ("SW1", "FastEthernet0/1", "SW3", "FastEthernet0/1", "straight_through", "UP", None, "100 Mbps"),
            ("SW1", "FastEthernet0/2", "SW4", "FastEthernet0/1", "straight_through", "UP", None, "100 Mbps"),
            ("SW2", "FastEthernet0/1", "SW5", "FastEthernet0/1", "straight_through", "UP", None, "100 Mbps"),
            ("SW2", "FastEthernet0/2", "SW6", "FastEthernet0/1", "straight_through", "UP", None, "100 Mbps"),
        ]
        for s_name, s_p, t_name, t_p, c_type, st, err, spd in default_links:
            if s_name in dev_map and t_name in dev_map:
                db.add(TopologyLink(
                    source_device_id=dev_map[s_name],
                    source_port=s_p,
                    target_device_id=dev_map[t_name],
                    target_port=t_p,
                    cable_type=c_type,
                    status=st,
                    error_reason=err,
                    link_speed=spd
                ))
        db.commit()

    db.commit()
    db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    global simulator_cluster
    # Startup: initialize tables/users/rules only — start with a blank Packet Tracer canvas unless user places devices or loads Sample Lab
    seed_database(include_sample_topology=False)
    if settings.LAB_MODE == "simulated":
        simulator_cluster = MockLabCluster()
        simulator_cluster.start()
        print(" [*] Cisco Lab Simulator background cluster launched.")
    yield
    # Shutdown
    if simulator_cluster:
        simulator_cluster.stop()
        print(" [*] Cisco Lab Simulator stopped.")


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    lifespan=lifespan
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API Router
app.include_router(api_router, prefix=settings.API_PREFIX)

# Static files & SPA
static_path = Path(__file__).parent / "static"
if static_path.exists():
    app.mount("/static", StaticFiles(directory=str(static_path)), name="static")

    @app.get("/")
    def serve_dashboard():
        return FileResponse(static_path / "index.html")

    @app.get("/landing", include_in_schema=False)
    def serve_landing():
        return FileResponse(static_path / "landing.html")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.app.main:app", host="0.0.0.0", port=8000, reload=False)
