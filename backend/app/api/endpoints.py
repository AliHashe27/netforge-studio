"""
FastAPI REST API Endpoints for Intelligent Cisco Network Platform
"""

import json
import logging
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Response
from fastapi.responses import StreamingResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from backend.app.core.database import get_db, SessionLocal, engine
from backend.app.core.security import verify_password, get_password_hash, create_access_token, decode_token, oauth2_scheme
from backend.app.models.models import (
    Workspace, User, Device, ConfigBackup, GoldenConfig, DriftEvent,
    ComplianceRule, ComplianceResult, TelemetryMetric, AnomalyEvent,
    RiskPrediction, AuditLog, TopologyLink, TopologyZone
)
from backend.app.schemas.schemas import (
    Token, UserOut, DeviceOut, DeviceCreate, ConfigGenerateRequest,
    ConfigDeployRequest, DriftEventOut, ComplianceResultOut, TelemetryOut,
    AnomalyOut, RiskPredictionOut, AuditLogOut
)
from backend.app.services.device_service import test_device_connection, get_device_running_config
from backend.app.services.config_service import (
    render_template, safe_deploy_configuration, perform_backup,
    validate_ios_config_syntax, rollback_device_config
)
from backend.app.services.drift_service import scan_device_drift
from backend.app.services.compliance_service import evaluate_device_compliance
from backend.app.services.predictive_service import analyze_device_telemetry
from backend.app.services.audit_service import log_action
from pydantic import BaseModel
from backend.app.services.export_service import (
    generate_device_config_by_type,
    generate_packet_tracer_pkt,
    generate_client_handoff_bundle,
)
from backend.app.services.gns3_service import (
    get_gns3_status,
    save_gns3_settings,
    list_gns3_projects,
    push_topology_to_gns3,
)
from backend.app.services.topology_service import (
    validate_and_create_link, delete_link, get_canvas_topology,
    update_device_position, simulate_ping_pdu, revalidate_all_links,
    execute_device_cli, normalize_device_type, is_end_device
)
from backend.app.services.gemini_service import (
    get_gemini_status, save_gemini_settings, test_gemini_connection,
    auto_wire_and_configure_with_gemini, diagnose_and_fix_topology_with_gemini,
    clear_workspace_db, execute_gemini_project_stream
)

router = APIRouter()
logger = logging.getLogger(__name__)


def _ensure_workspace_schema() -> None:
    """Ensure workspaces table and nullable workspace_id columns exist on existing SQLite DBs."""
    try:
        from sqlalchemy import inspect, text
        insp = inspect(engine)
        tables = insp.get_table_names()
        if "workspaces" not in tables:
            Workspace.__table__.create(bind=engine, checkfirst=True)
        for tbl in ("devices", "topology_zones"):
            if tbl in tables:
                cols = {c["name"] for c in insp.get_columns(tbl)}
                if "workspace_id" not in cols:
                    with engine.begin() as conn:
                        conn.execute(text(f"ALTER TABLE {tbl} ADD COLUMN workspace_id INTEGER REFERENCES workspaces(id)"))
    except Exception as exc:
        logger.debug("Workspace schema check skipped: %s", exc)


_ensure_workspace_schema()


# -------------------------------------------------------------
# Dependency: Current User & RBAC
# -------------------------------------------------------------
def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    payload = decode_token(token)
    username: str = payload.get("sub")
    if not username:
        raise HTTPException(status_code=401, detail="Invalid token payload")
    user = db.query(User).filter(User.username == username).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user


def require_role(roles: List[str]):
    def role_checker(user: User = Depends(get_current_user)):
        if user.role not in roles and "admin" not in roles:
            raise HTTPException(status_code=403, detail="Forbidden: insufficient permissions")
        return user
    return role_checker


# -------------------------------------------------------------
# 1. Authentication
# -------------------------------------------------------------
@router.post("/auth/login", response_model=Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=400, detail="Incorrect username or password")
    
    access_token = create_access_token(data={"sub": user.username, "role": user.role})
    log_action(db, user.username, "LOGIN", "System", "SUCCESS", "User logged in successfully")
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "username": user.username,
        "role": user.role
    }


@router.get("/auth/me", response_model=UserOut)
def get_me(user: User = Depends(get_current_user)):
    return user


class UserRegisterRequest(BaseModel):
    username: str
    password: str
    role: str = "network_engineer"
    full_name: Optional[str] = None


@router.post("/auth/register", response_model=UserOut)
def register_user(
    req: UserRegisterRequest,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_role(["admin"])),
):
    """Admin-only user provisioning for team onboarding."""
    uname = req.username.strip()
    if not uname or len(req.password) < 6:
        raise HTTPException(status_code=400, detail="Username required and password must be at least 6 characters.")
    if req.role not in ("admin", "network_engineer", "viewer"):
        raise HTTPException(status_code=400, detail="Invalid role; must be admin, network_engineer, or viewer.")
    if db.query(User).filter(User.username == uname).first():
        raise HTTPException(status_code=409, detail=f"User '{uname}' already exists.")
    new_user = User(
        username=uname,
        hashed_password=get_password_hash(req.password),
        role=req.role,
        full_name=req.full_name,
        is_active=True,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    log_action(db, admin_user.username, "USER_REGISTER", uname, "SUCCESS", f"Role={req.role}")
    return new_user


class ConfigValidateRequest(BaseModel):
    config_text: str


@router.post("/configs/validate")
def validate_config_endpoint(
    req: ConfigValidateRequest,
    user: User = Depends(require_role(["admin", "network_engineer"])),
):
    """Validates Cisco IOS configuration syntax and IP/interface invariants using ciscoconfparse."""
    return validate_ios_config_syntax(req.config_text)


# -------------------------------------------------------------
# 2. Devices Management
# -------------------------------------------------------------
@router.get("/devices", response_model=List[DeviceOut])
def list_devices(db: Session = Depends(get_db)):
    return db.query(Device).all()


@router.get("/devices/{device_id}", response_model=DeviceOut)
def get_device(device_id: int, db: Session = Depends(get_db)):
    dev = db.query(Device).filter(Device.id == device_id).first()
    if not dev:
        raise HTTPException(status_code=404, detail="Device not found")
    return dev


@router.post("/devices/{device_id}/test")
def test_device(device_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    dev = db.query(Device).filter(Device.id == device_id).first()
    if not dev:
        raise HTTPException(status_code=404, detail="Device not found")
    
    ok, latency, msg = test_device_connection(dev)
    dev.status = "online" if ok else "offline"
    dev.last_seen = datetime.now(timezone.utc)
    db.commit()

    log_action(db, user.username, "TEST_CONNECTION", dev.name, "SUCCESS" if ok else "FAILED", msg)
    return {
        "device_name": dev.name,
        "reachable": ok,
        "latency_ms": round(latency, 2),
        "message": msg
    }


@router.get("/devices/{device_id}/config")
def get_config(device_id: int, db: Session = Depends(get_db)):
    dev = db.query(Device).filter(Device.id == device_id).first()
    if not dev:
        raise HTTPException(status_code=404, detail="Device not found")
    opts = {}
    if dev.config_options:
        try:
            opts = json.loads(dev.config_options) or {}
        except Exception:
            opts = {}
    if opts.get("full_cli_config") or dev.config_options or normalize_device_type(dev.device_type, dev.role) in ("pc", "laptop", "server", "router", "l3_switch", "switch"):
        cfg = generate_device_config_by_type(dev)
    else:
        cfg = get_device_running_config(dev)
    return {
        "device_name": dev.name,
        "device_type": normalize_device_type(dev.device_type, dev.role),
        "ip": dev.ip,
        "options": opts,
        "running_config": cfg
    }


@router.post("/devices/custom")
def add_custom_device(
    payload: Dict[str, Any],
    db: Session = Depends(get_db),
    user: User = Depends(require_role(["admin", "network_engineer"]))
):
    name = payload.get("name", "").strip().upper()
    if not name:
        raise HTTPException(status_code=400, detail="Device name required")
    if db.query(Device).filter(Device.name == name).first():
        raise HTTPException(status_code=400, detail=f"Device '{name}' already exists")
    
    device_type = normalize_device_type(payload.get("device_type", "switch"), payload.get("role"))
    ip = str(payload.get("ip", "192.168.100.50")).strip()
    role = payload.get("role") or (
        "Core/Edge Router" if device_type == "router"
        else "Multilayer L3 Switch" if device_type == "l3_switch"
        else "Enterprise Server" if device_type == "server"
        else "End Device Laptop" if device_type == "laptop"
        else "End Device PC" if device_type == "pc"
        else "Access Switch"
    )
    options = payload.get("options") or payload.get("config_options") or {}
    canvas_x = float(payload.get("canvas_x", 150.0))
    canvas_y = float(payload.get("canvas_y", 150.0))
    end_dev = is_end_device(device_type, role)

    dev = Device(
        name=name,
        ip=ip,
        port=0 if end_dev else 22,
        role=role,
        platform="vpcs" if end_dev else "cisco_ios",
        group_name="core" if device_type == "router" else "endpoints" if end_dev else "distribution" if device_type == "l3_switch" else "access",
        status="online",
        device_type=device_type,
        config_options=json.dumps(options),
        canvas_x=canvas_x,
        canvas_y=canvas_y,
        username="admin",
        password_enc="cisco123"
    )
    db.add(dev)
    db.commit()
    db.refresh(dev)

    # Initial golden config, telemetry, and prediction
    init_cfg = generate_device_config_by_type(dev)
    db.add(GoldenConfig(
        device_id=dev.id,
        version=1,
        approved_by=user.username,
        config_text=init_cfg
    ))
    db.add(TelemetryMetric(
        device_id=dev.id,
        cpu_util=1.0 if end_dev else 8.0,
        memory_util=5.0 if end_dev else 22.0,
        interface_errors=0,
        packet_drops=0,
        latency_ms=1.5
    ))
    db.add(RiskPrediction(
        device_id=dev.id,
        risk_score=5,
        risk_level="LOW",
        confidence="CUSTOM_DEVICE_INITIALIZED",
        factors='{"breakdown": {"cpu_trend": 0, "memory_trend": 0, "interface_errors": 0, "packet_drops": 0, "anomalies_drift": 0}, "reasons": ["Device newly initialized."]}',
        recommendation=f"Device {dev.name} configured and operational."
    ))
    db.commit()

    log_action(db, user.username, "ADD_DEVICE", dev.name, "SUCCESS", f"Added custom {device_type.upper()}: {dev.name} (IP: {dev.ip})")
    return {"status": "SUCCESS", "device_id": dev.id, "name": dev.name, "device_type": dev.device_type, "x": dev.canvas_x, "y": dev.canvas_y}


@router.put("/devices/{device_id}")
def update_device_details(
    device_id: int,
    payload: Dict[str, Any],
    db: Session = Depends(get_db),
    user: User = Depends(require_role(["admin", "network_engineer"]))
):
    dev = db.query(Device).filter(Device.id == device_id).first()
    if not dev:
        raise HTTPException(status_code=404, detail="Device not found")

    if payload.get("name"):
        new_name = str(payload["name"]).strip().upper()
        conflict = db.query(Device).filter(Device.name == new_name, Device.id != device_id).first()
        if conflict:
            raise HTTPException(status_code=400, detail=f"Device name '{new_name}' already exists")
        dev.name = new_name
    if payload.get("ip") is not None:
        dev.ip = str(payload["ip"]).strip()
    if payload.get("role") is not None:
        dev.role = str(payload["role"]).strip()

    opts: Dict[str, Any] = {}
    if dev.config_options:
        try:
            opts = json.loads(dev.config_options) or {}
        except Exception:
            opts = {}

    for k in ("subnet_mask", "default_gateway", "gateway", "dns_server", "dns", "is_dhcp", "routing_protocol", "full_cli_config"):
        if k in payload:
            opts[k] = payload[k]
    if "default_gateway" in payload:
        opts["gateway"] = payload["default_gateway"]

    dev.config_options = json.dumps(opts)
    db.commit()

    if payload.get("full_cli_config"):
        latest_g = db.query(GoldenConfig).filter(GoldenConfig.device_id == dev.id).order_by(GoldenConfig.version.desc()).first()
        next_v = (latest_g.version + 1) if latest_g else 1
        db.add(GoldenConfig(device_id=dev.id, version=next_v, approved_by=user.username, config_text=str(payload["full_cli_config"])))
        db.commit()

    revalidate_all_links(db)
    log_action(db, user.username, "UPDATE_DEVICE", dev.name, "SUCCESS", f"Updated config/IP ({dev.ip}) for {dev.name}")
    return {"status": "SUCCESS", "device_id": dev.id, "name": dev.name, "ip": dev.ip}


@router.post("/devices/{device_id}/cli")
def run_device_cli(
    device_id: int,
    payload: Dict[str, Any],
    db: Session = Depends(get_db)
):
    dev = db.query(Device).filter(Device.id == device_id).first()
    if not dev:
        raise HTTPException(status_code=404, detail="Device not found")
    cmd = str(payload.get("command", ""))
    output = execute_device_cli(db, dev, cmd)
    return {"device_name": dev.name, "command": cmd, "output": output}


@router.delete("/devices/clear-all")
def clear_all_devices(
    db: Session = Depends(get_db),
    user: User = Depends(require_role(["admin"]))
):
    count = clear_workspace_db(db)
    log_action(db, user.username, "CLEAR_ALL_DEVICES", "All Devices", "SUCCESS", f"Removed {count} devices & all cables from topology")
    return {"status": "SUCCESS", "message": f"Cleared {count} devices and all links for a blank Packet Tracer workspace."}


@router.delete("/devices/{device_id}")
def delete_device(
    device_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(["admin"]))
):
    dev = db.query(Device).filter(Device.id == device_id).first()
    if not dev:
        raise HTTPException(status_code=404, detail="Device not found")
    name = dev.name
    db.query(TopologyLink).filter(
        (TopologyLink.source_device_id == device_id) | (TopologyLink.target_device_id == device_id)
    ).delete(synchronize_session=False)
    db.query(ComplianceResult).filter(ComplianceResult.device_id == device_id).delete(synchronize_session=False)
    db.delete(dev)
    db.commit()
    log_action(db, user.username, "DELETE_DEVICE", name, "SUCCESS", f"Deleted device {name}")
    return {"status": "SUCCESS", "message": f"Deleted {name}"}


@router.get("/export/pkt")
def export_packet_tracer_pkt(db: Session = Depends(get_db)):
    devices = db.query(Device).all()
    links = db.query(TopologyLink).all()
    zones = db.query(TopologyZone).all()
    pkt_bytes = generate_packet_tracer_pkt(devices, links, zones=zones)
    return Response(
        content=pkt_bytes,
        media_type="application/octet-stream",
        headers={"Content-Disposition": "attachment; filename=netforge_topology.pkt"}
    )


@router.get("/export/handoff-bundle")
def export_client_handoff_bundle(db: Session = Depends(get_db)):
    devices = db.query(Device).all()
    links = db.query(TopologyLink).all()
    zones = db.query(TopologyZone).all()
    zip_bytes = generate_client_handoff_bundle(devices, links, zones=zones)
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=netforge_client_handoff.zip"},
    )


# -------------------------------------------------------------
# 2b. Live GNS3 Server Integration
# -------------------------------------------------------------
class GNS3SettingsRequest(BaseModel):
    server_url: str = "http://127.0.0.1:3080"
    username: str = ""
    password: str = ""


class GNS3SyncRequest(BaseModel):
    project_name: str = "NetForge_Topology"
    server_url: Optional[str] = None
    auto_start: bool = True
    push_configs: bool = False


@router.get("/gns3/status")
def gns3_status(server_url: Optional[str] = None):
    return get_gns3_status(server_url=server_url)


@router.post("/gns3/settings")
def gns3_save_settings(req: GNS3SettingsRequest):
    return save_gns3_settings(req.server_url, req.username, req.password)


@router.get("/gns3/projects")
def gns3_projects(server_url: Optional[str] = None):
    return list_gns3_projects(server_url=server_url)


@router.post("/gns3/sync")
def gns3_sync_topology(req: GNS3SyncRequest, db: Session = Depends(get_db)):
    try:
        return push_topology_to_gns3(
            db,
            project_name=req.project_name,
            server_url=req.server_url,
            auto_start=req.auto_start,
            push_configs=req.push_configs,
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"GNS3 sync failed: {e}")


# -------------------------------------------------------------
# 3. Configurations & Safe Deployment
# -------------------------------------------------------------
@router.post("/configurations/generate")
def generate_configuration(req: ConfigGenerateRequest):
    try:
        rendered = render_template(req.template_name, req.variables)
        return {"template_name": req.template_name, "generated_config": rendered}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


class RollbackConfigRequest(BaseModel):
    backup_id: Optional[int] = None


class WorkspaceCreateRequest(BaseModel):
    name: str
    description: Optional[str] = None
    owner_username: Optional[str] = None


@router.get("/workspaces")
def list_workspaces(db: Session = Depends(get_db)):
    workspaces = db.query(Workspace).order_by(Workspace.id.asc()).all()
    return [
        {
            "id": w.id,
            "name": w.name,
            "owner_username": w.owner_username,
            "description": w.description,
            "created_at": w.created_at.isoformat() if w.created_at else None,
        }
        for w in workspaces
    ]


@router.post("/workspaces")
def create_workspace(req: WorkspaceCreateRequest, db: Session = Depends(get_db)):
    clean_name = (req.name or "").strip()
    if not clean_name:
        raise HTTPException(status_code=400, detail="Workspace name is required.")
    existing = db.query(Workspace).filter(Workspace.name == clean_name).first()
    if existing:
        raise HTTPException(status_code=409, detail=f"Workspace '{clean_name}' already exists.")

    ws = Workspace(
        name=clean_name,
        owner_username=(req.owner_username or "admin").strip() or "admin",
        description=req.description,
    )
    db.add(ws)
    db.commit()
    db.refresh(ws)
    return {
        "id": ws.id,
        "name": ws.name,
        "owner_username": ws.owner_username,
        "description": ws.description,
        "created_at": ws.created_at.isoformat() if ws.created_at else None,
    }


@router.post("/configs/{device_id}/rollback")
def rollback_configuration(
    device_id: int,
    req: Optional[RollbackConfigRequest] = None,
    backup_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    dev = db.query(Device).filter(Device.id == device_id).first()
    if not dev:
        raise HTTPException(status_code=404, detail="Device not found")

    target_backup_id = backup_id if backup_id is not None else (req.backup_id if req else None)
    try:
        result = rollback_device_config(db, device_id, backup_id=target_backup_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    log_action(db, "system", "ROLLBACK_CONFIG", dev.name, result["status"], result["message"])
    return result


@router.post("/configurations/deploy")
def deploy_configuration(
    req: ConfigDeployRequest,
    dry_run: bool = False,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(["admin", "network_engineer"]))
):
    if not dry_run and not req.confirm:
        raise HTTPException(status_code=400, detail="Explicit confirmation required to deploy configuration.")

    dev = db.query(Device).filter(Device.id == req.device_id).first()
    if not dev:
        raise HTTPException(status_code=404, detail="Device not found")

    result = safe_deploy_configuration(db, dev, req.config_commands, user.username, dry_run=dry_run)
    if not dry_run:
        log_action(db, user.username, "DEPLOY_CONFIG", dev.name, result["status"], result["message"])
    return result


@router.get("/backups")
def list_backups(device_name: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(ConfigBackup).join(Device)
    if device_name:
        query = query.filter(Device.name == device_name)
    backups = query.order_by(ConfigBackup.timestamp.desc()).limit(50).all()
    return [
        {
            "id": b.id,
            "device_name": b.device.name,
            "filename": b.filename,
            "commit_hash": b.commit_hash[:8] if b.commit_hash else "initial",
            "timestamp": b.timestamp
        }
        for b in backups
    ]


@router.post("/backups/{device_id}")
def trigger_backup(device_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    dev = db.query(Device).filter(Device.id == device_id).first()
    if not dev:
        raise HTTPException(status_code=404, detail="Device not found")
    b = perform_backup(db, dev, commit_message=f"Manual backup by {user.username}")
    log_action(db, user.username, "BACKUP", dev.name, "SUCCESS", f"Backup created {b.filename}")
    return {"message": "Backup created", "filename": b.filename, "commit_hash": b.commit_hash[:8]}


# -------------------------------------------------------------
# 4. Golden Config & Drift
# -------------------------------------------------------------
@router.get("/drift")
def get_drift_events(db: Session = Depends(get_db)):
    events = db.query(DriftEvent).join(Device).order_by(DriftEvent.detected_at.desc()).all()
    return [
        {
            "id": e.id,
            "device_id": e.device_id,
            "device_name": e.device.name,
            "detected_at": e.detected_at,
            "severity": e.severity,
            "added_lines": e.added_lines,
            "removed_lines": e.removed_lines,
            "diff_text": e.diff_text,
            "status": e.status
        }
        for e in events
    ]


@router.post("/drift/scan")
def scan_drift_all(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    devices = db.query(Device).all()
    drifted = []
    for d in devices:
        ev = scan_device_drift(db, d)
        if ev:
            drifted.append(d.name)
    
    log_action(db, user.username, "DRIFT_SCAN", "All Devices", "SUCCESS", f"Drift found on {len(drifted)} devices")
    return {"total_devices_scanned": len(devices), "drift_detected_devices": drifted}


# -------------------------------------------------------------
# 5. Compliance
# -------------------------------------------------------------
@router.get("/compliance")
def get_compliance_results(db: Session = Depends(get_db)):
    results = db.query(ComplianceResult).join(Device).join(ComplianceRule).all()
    return [
        {
            "id": r.id,
            "device_name": r.device.name,
            "rule_name": r.rule.name,
            "category": r.rule.category,
            "status": r.status,
            "details": r.details,
            "checked_at": r.checked_at
        }
        for r in results
    ]


@router.post("/compliance/scan")
def scan_compliance_all(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    devices = db.query(Device).all()
    for d in devices:
        evaluate_device_compliance(db, d)
    
    log_action(db, user.username, "COMPLIANCE_SCAN", "All Devices", "SUCCESS", "Audited all compliance rules")
    return {"message": "Compliance audit completed for all 10 Cisco devices"}


# -------------------------------------------------------------
# 6. Monitoring & Predictive Health
# -------------------------------------------------------------
@router.get("/monitoring/live")
def get_live_monitoring(db: Session = Depends(get_db)):
    devices = db.query(Device).all()
    overview = []
    for d in devices:
        latest_tel = db.query(TelemetryMetric).filter(
            TelemetryMetric.device_id == d.id
        ).order_by(TelemetryMetric.timestamp.desc()).first()

        latest_pred = db.query(RiskPrediction).filter(
            RiskPrediction.device_id == d.id
        ).order_by(RiskPrediction.timestamp.desc()).first()

        overview.append({
            "device_id": d.id,
            "name": d.name,
            "role": d.role,
            "ip": d.ip,
            "status": d.status,
            "cpu_util": latest_tel.cpu_util if latest_tel else 8.5,
            "memory_util": latest_tel.memory_util if latest_tel else 24.0,
            "interface_errors": latest_tel.interface_errors if latest_tel else 0,
            "packet_drops": latest_tel.packet_drops if latest_tel else 0,
            "latency_ms": latest_tel.latency_ms if latest_tel else 12.0,
            "risk_score": latest_pred.risk_score if latest_pred else 10,
            "risk_level": latest_pred.risk_level if latest_pred else "LOW",
        })
    return overview


@router.get("/predictions/overview")
def get_predictions_overview(db: Session = Depends(get_db)):
    predictions = db.query(RiskPrediction).join(Device).order_by(RiskPrediction.timestamp.desc()).limit(10).all()
    output = []
    for p in predictions:
        factors_data = json.loads(p.factors) if p.factors else {}
        output.append({
            "id": p.id,
            "device_id": p.device_id,
            "device_name": p.device.name,
            "timestamp": p.timestamp,
            "risk_score": p.risk_score,
            "risk_level": p.risk_level,
            "confidence": p.confidence,
            "factors": factors_data.get("breakdown", {}),
            "reasons": factors_data.get("reasons", []),
            "recommendation": p.recommendation
        })
    return output


@router.get("/anomalies")
def get_anomalies(db: Session = Depends(get_db)):
    anomalies = db.query(AnomalyEvent).join(Device).order_by(AnomalyEvent.timestamp.desc()).limit(20).all()
    return [
        {
            "id": a.id,
            "device_name": a.device.name,
            "metric_name": a.metric_name,
            "value": a.value,
            "baseline_mean": a.baseline_mean,
            "z_score": round(a.z_score, 2),
            "severity": a.severity,
            "message": a.message,
            "timestamp": a.timestamp
        }
        for a in anomalies
    ]


@router.post("/demo/trigger-incident")
def trigger_demo_incident(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """
    Simulates the Graduation Project Demo Scenario on SW04:
    Escalates CPU utilization (35% -> 42% -> 51% -> 63% -> 72% -> 81%)
    and interface error count (10 -> 18 -> 31 -> 45 -> 62),
    triggering the Multi-Level Predictive Engine into HIGH/CRITICAL Early Warning!
    """
    sw4 = db.query(Device).filter(Device.name == "SW4").first()
    if not sw4:
        raise HTTPException(status_code=404, detail="SW4 not found")

    # Add historical baseline metrics leading up to the spike
    cpu_steps = [35.0, 42.0, 51.0, 63.0, 72.0, 81.5]
    err_steps = [10, 18, 31, 45, 62]

    latest_metric = None
    for idx, (cpu, err) in enumerate(zip(cpu_steps, [0, 5, 10, 18, 31, 62])):
        metric = TelemetryMetric(
            device_id=sw4.id,
            cpu_util=cpu,
            memory_util=55.0 + idx * 3,
            interface_errors=err,
            packet_drops=idx * 4,
            latency_ms=15.0 + idx * 5,
            timestamp=datetime.now(timezone.utc)
        )
        db.add(metric)
        db.commit()
        db.refresh(metric)
        latest_metric = metric

    # Execute Predictive Engine
    prediction = analyze_device_telemetry(db, sw4, latest_metric)

    log_action(db, user.username, "TRIGGER_DEMO_INCIDENT", "SW4", "SUCCESS",
               f"Simulated degrading telemetry on SW4. Prediction Risk Score: {prediction.risk_score}")

    factors_dict = json.loads(prediction.factors) if prediction.factors else {}
    return {
        "status": "INCIDENT_TRIGGERED",
        "device": "SW4",
        "risk_score": prediction.risk_score,
        "risk_level": prediction.risk_level,
        "reasons": factors_dict.get("reasons", []),
        "recommendation": prediction.recommendation
    }


# -------------------------------------------------------------
# 7. Audit Logs
# -------------------------------------------------------------
@router.get("/audit-logs", response_model=List[AuditLogOut])
def get_audit_logs(db: Session = Depends(get_db)):
    return db.query(AuditLog).order_by(AuditLog.timestamp.desc()).limit(50).all()


# -------------------------------------------------------------
# 8. Interactive Cisco Packet Tracer Style Simulation & Topology
# -------------------------------------------------------------
class LinkCreateRequest(BaseModel):
    source_device_id: int
    source_port: str
    target_device_id: int
    target_port: str
    cable_type: str = "straight_through"


class PositionUpdateRequest(BaseModel):
    device_id: int
    x: float
    y: float


class PingSimulationRequest(BaseModel):
    source_id: int
    target_id: int


@router.get("/topology")
@router.get("/topology/canvas")
def get_canvas(db: Session = Depends(get_db)):
    """Retrieve full canvas nodes, ports, links and validation statuses."""
    return get_canvas_topology(db)


@router.post("/topology/link")
def create_link(
    req: LinkCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    """Connect two devices with link validation (media, roles, subnets)."""
    res = validate_and_create_link(
        db,
        source_device_id=req.source_device_id,
        source_port=req.source_port,
        target_device_id=req.target_device_id,
        target_port=req.target_port,
        cable_type=req.cable_type
    )
    if not res.get("success"):
        raise HTTPException(status_code=400, detail=res.get("error", "Link validation failed"))
    
    log_action(db, user.username, "CREATE_TOPOLOGY_LINK", f"{req.source_port} <-> {req.target_port}", "SUCCESS",
               f"Status: {res['link']['status']}, Cable: {req.cable_type}")
    return res


@router.delete("/topology/link/{link_id}")
def remove_link(
    link_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    """Disconnect / delete a link."""
    ok = delete_link(db, link_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Link not found")
    log_action(db, user.username, "DELETE_TOPOLOGY_LINK", f"Link ID {link_id}", "SUCCESS")
    return {"status": "SUCCESS", "message": f"Link {link_id} disconnected."}


@router.put("/topology/device-position")
def save_position(
    req: PositionUpdateRequest,
    db: Session = Depends(get_db)
):
    """Update device node (x, y) coordinates on canvas."""
    ok = update_device_position(db, req.device_id, req.x, req.y)
    if not ok:
        raise HTTPException(status_code=404, detail="Device not found")
    return {"status": "SUCCESS"}


@router.post("/topology/arrange-zones")
def arrange_topology_zones(db: Session = Depends(get_db)):
    """Cleanly snaps and aligns all topology nodes and rooms according to architectural spatial rules."""
    from backend.app.models.models import TopologyZone, Device
    from backend.app.services.gemini_service import (
        _deoverlap_and_align_zones,
        _snap_devices_into_zones,
        _compute_perimeter_slots,
    )
    zones = db.query(TopologyZone).all()
    devices = db.query(Device).all()
    if not zones or not devices:
        return {"status": "SUCCESS", "message": "No zones or devices to arrange."}

    zones_specs = [{"id": z.id, "label": z.label, "x": z.x, "y": z.y, "w": z.w, "h": z.h} for z in zones]
    devs_specs = [{"id": d.id, "name": d.name, "canvas_x": d.canvas_x, "canvas_y": d.canvas_y, "device_type": d.device_type, "role": d.role} for d in devices]

    _deoverlap_and_align_zones(zones_specs)
    for zs in zones_specs:
        z_obj = next((z for z in zones if z.id == zs["id"]), None)
        if z_obj:
            z_obj.x, z_obj.y, z_obj.w, z_obj.h = zs["x"], zs["y"], zs["w"], zs["h"]

    _snap_devices_into_zones(devs_specs, zones_specs)

    # Perimeter distribution for workstations in each room
    rooms_by_label = {zs["label"].lower(): zs for zs in zones_specs}
    for f_num in [1, 2, 3, 4]:
        f_lbl = f"floor {f_num}"
        z = rooms_by_label.get(f_lbl)
        if not z:
            continue
        zx, zy, zw, zh = z["x"], z["y"], z["w"], z["h"]
        f_pcs = [d for d in devs_specs if f"F{f_num}-PC" in d["name"].upper()]
        f_sw = next((d for d in devs_specs if f"SW-F{f_num}" in d["name"].upper()), None)
        sw_pt = (f_sw["canvas_x"], f_sw["canvas_y"]) if f_sw else None
        slots = _compute_perimeter_slots(zx, zy, zw, zh, len(f_pcs), switch_pt=sw_pt)
        for idx, pc in enumerate(f_pcs):
            if idx < len(slots):
                pc["canvas_x"], pc["canvas_y"] = slots[idx]

    for ds in devs_specs:
        d_obj = next((d for d in devices if d.id == ds["id"]), None)
        if d_obj:
            d_obj.canvas_x, d_obj.canvas_y = ds["canvas_x"], ds["canvas_y"]

    db.commit()
    return {"status": "SUCCESS", "message": f"Cleanly arranged {len(devs_specs)} nodes across {len(zones_specs)} zones."}


@router.post("/topology/ping")
def run_ping_simulation(
    req: PingSimulationRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    """Simulate ICMP Ping PDU packet across topology paths with validation."""
    res = simulate_ping_pdu(db, req.source_id, req.target_id)
    log_action(db, user.username, "PING_SIMULATION", f"Node {req.source_id} -> Node {req.target_id}", res.get("status", "SUCCESS"),
               res.get("message"))
    return res


@router.post("/topology/load-sample")
def load_sample_lab(
    db: Session = Depends(get_db),
    user: User = Depends(require_role(["admin", "network_engineer"]))
):
    """Restores the 10-device enterprise Cisco lab onto the canvas."""
    clear_workspace_db(db)

    from backend.app.main import seed_database
    seed_database(include_sample_topology=True)
    log_action(db, user.username, "LOAD_SAMPLE_LAB", "10 Devices", "SUCCESS", "Loaded default enterprise sample topology.")
    return {"status": "SUCCESS", "message": "Enterprise sample topology loaded."}


# -------------------------------------------------------------
# 9. Gemini AI Network Architect (Auto-Wire & Full Configuration)
# -------------------------------------------------------------
class GeminiSettingsRequest(BaseModel):
    api_key: Optional[str] = None
    default_model: Optional[str] = "gemini-3-flash-preview"


class GeminiTestRequest(BaseModel):
    api_key: Optional[str] = None
    model: Optional[str] = None


class GeminiAutoConfigureRequest(BaseModel):
    prompt: str = ""
    model: Optional[str] = None
    replace_links: bool = True
    api_key: Optional[str] = None


class GeminiDiagnoseRequest(BaseModel):
    prompt: str = ""
    model: Optional[str] = None
    api_key: Optional[str] = None


class GeminiImageAttachment(BaseModel):
    data: str
    mime_type: Optional[str] = "image/png"
    name: Optional[str] = None


class GeminiChatMessage(BaseModel):
    role: str = "user"
    text: str = ""


class GeminiChatRequest(BaseModel):
    message: str = ""
    images: List[GeminiImageAttachment] = []
    history: List[GeminiChatMessage] = []
    mode: str = "auto"
    model: Optional[str] = None
    api_key: Optional[str] = None


@router.get("/gemini/status")
def gemini_status():
    """Returns whether GEMINI_API_KEY is configured and active model settings."""
    return get_gemini_status()


@router.post("/gemini/settings")
def update_gemini_settings(
    req: GeminiSettingsRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(["admin", "network_engineer"]))
):
    """Saves Gemini API Key & default model to local .env."""
    res = save_gemini_settings(api_key=req.api_key, default_model=req.default_model)
    log_action(db, user.username, "GEMINI_SETTINGS_UPDATE", "Gemini API", "SUCCESS", f"Model={res['default_model']}, Configured={res['configured']}")
    return res


@router.post("/gemini/test")
def check_gemini_connection(req: GeminiTestRequest):
    """Tests connectivity and authentication with Google Gemini API."""
    return test_gemini_connection(api_key=req.api_key, model=req.model)


@router.post("/gemini/auto-configure")
def gemini_auto_configure(
    req: GeminiAutoConfigureRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(["admin", "network_engineer"]))
):
    """Uses Gemini AI to wire all placed devices and generate complete Cisco IOS & PC configs."""
    try:
        return auto_wire_and_configure_with_gemini(
            db=db,
            user_instructions=req.prompt,
            model=req.model,
            replace_links=req.replace_links,
            api_key_override=req.api_key,
            operator_name=user.username,
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except RuntimeError as re_err:
        raise HTTPException(status_code=502, detail=str(re_err))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Gemini Architect error: {exc}")


@router.post("/gemini/diagnose-and-fix")
def gemini_diagnose_and_fix(
    req: GeminiDiagnoseRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(["admin", "network_engineer"]))
):
    """Uses Gemini AI to troubleshoot links, repair faults/configs, and verify all lights are UP (Green)."""
    try:
        return diagnose_and_fix_topology_with_gemini(
            db=db,
            user_instructions=req.prompt,
            model=req.model,
            api_key_override=req.api_key,
            operator_name=user.username,
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except RuntimeError as re_err:
        raise HTTPException(status_code=502, detail=str(re_err))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Gemini Troubleshooter error: {exc}")


@router.post("/gemini/chat/stream")
def gemini_chat_project_stream(
    req: GeminiChatRequest,
    user: User = Depends(require_role(["admin", "network_engineer"]))
):
    """
    Streams real-time Server-Sent Events (SSE) while Gemini designs and executes
    an entire multimodal network project (text + images) step-by-step on the canvas.
    """
    images_list = [img.model_dump() for img in req.images]
    history_list = [h.model_dump() for h in req.history]

    def event_generator():
        db = SessionLocal()
        try:
            for ev_name, payload in execute_gemini_project_stream(
                db=db,
                message=req.message,
                images=images_list,
                history=history_list,
                mode=req.mode,
                model=req.model,
                api_key_override=req.api_key,
                operator_name=user.username,
            ):
                yield f"event: {ev_name}\ndata: {json.dumps(payload)}\n\n"
        except Exception as exc:
            logger.exception("Error in gemini project stream: %s", exc)
            yield f"event: error\ndata: {json.dumps({'detail': str(exc), 'message': str(exc)})}\n\n"
        finally:
            db.close()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


